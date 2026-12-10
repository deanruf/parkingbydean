"""Automatischer Test: startet die App lokal und klickt die wichtigsten Abläufe durch.
ENGINE=chromium (Standard) oder ENGINE=webkit (die Engine von Safari auf dem iPhone)."""
import asyncio,threading,http.server,functools,sys,os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE=os.environ.get('ENGINE','chromium')
IOS='Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1'
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8799),functools.partial(Quiet,directory=ROOT))
threading.Thread(target=srv.serve_forever,daemon=True).start()
BASE='http://127.0.0.1:8799/'
import re
NET=re.compile(r'access control checks|Failed to fetch|Load failed|NetworkError|cannot load',re.I)   # eine fremde Quelle ist gerade nicht erreichbar: kein Fehler der App
fails=[]
def check(ok,msg):
    print(('OK   ' if ok else 'FEHLER ')+msg)
    if not ok:fails.append(msg)
async def main():
    async with async_playwright() as p:
        if ENGINE=='webkit':b=await p.webkit.launch()
        else:b=await p.chromium.launch(executable_path=os.environ.get('CHROME') or None,args=['--no-sandbox'])
        print('Engine:',ENGINE,b.version)
        errs=[]
        async def page(ua=None,init="localStorage.setItem('pz.intro','1');localStorage.setItem('pz.a2hs','1')",w=390):
            c=await b.new_context(viewport={'width':w,'height':844},locale='de-CH',service_workers='block',**({'user_agent':ua,'has_touch':True} if ua else {}))
            pg=await c.new_page();pg.on('pageerror',lambda e:NET.search(str(e)) or errs.append(str(e)))
            if init:await pg.add_init_script(init)
            return pg
        ev=lambda pg,js:pg.evaluate(js)
        body=lambda pg:pg.evaluate("document.querySelector('#body').innerText")
        async def ready(pg,js,ms=25000):
            try:await pg.wait_for_function(js,timeout=ms);return True
            except Exception:return False
        fits="document.querySelector('#body').scrollWidth<=document.querySelector('#body').clientWidth+1"

        # --- Liste, Karte, Parkhaus
        pg=await page()
        await pg.goto(BASE+'?ziel=47.3712,8.5423&name=Paradeplatz')
        check(await ready(pg,"document.querySelectorAll('.gm').length>=10&&!!document.querySelector('[data-g]')"),'Parkhäuser auf der Karte und in der Liste')
        check('Empfehlung' in await body(pg),'Liste mit Empfehlung')
        check(await ev(pg,fits),'Liste passt in die Breite')

        # --- Muster: Raster, Zeit antippen, Karte zeigt Erwartung
        has=await ready(pg,"document.querySelectorAll('.patc rect').length===168",8000)
        check(has,'«Wann hat es hier Platz?» mit Wochenraster')
        if has:
            await pg.click('.patd summary');await pg.wait_for_timeout(300)
            check(await ev(pg,"document.querySelector('.patd').open&&document.querySelector('.patc svg').getBoundingClientRect().height>60"),'Wochenraster klappt auf')
            await ev(pg,"document.querySelector('.patc rect[data-pat=\"5,14\"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))");await pg.wait_for_timeout(1000)
            check(await ev(pg,"!document.querySelector('#fcpill').hidden&&/14:00/.test(document.querySelector('#fcpill').textContent)"),'Zeit antippen setzt die Ankunft')
            check(await ev(pg,"document.querySelectorAll('.gm.est').length")>0,'Karte zeigt die erwartete Belegung')
            await pg.click('#fcpill');await pg.wait_for_timeout(700)
            check(await ev(pg,"document.querySelector('#fcpill').hidden&&document.querySelectorAll('.gm.est').length===0"),'zurück zu jetzt')

        # --- Fester Termin: Formular
        if await ev(pg,"!!document.querySelector('[data-tmnew]')"):
            await ev(pg,"document.querySelector('[data-tmnew]').click()");await pg.wait_for_timeout(600)
            check(await ev(pg,"!!document.querySelector('#tmt')&&document.querySelectorAll('[data-tmday]').length===7"),'Fester Termin: Formular')
            await ev(pg,"document.querySelector('[data-back]').click()");await pg.wait_for_timeout(500)
        else:check(False,'Fester Termin: Einstieg fehlt')

        # --- Parkhaus-Ansicht, Auto merken, «Wo ist mein Auto?»
        await ev(pg,"document.querySelector('[data-g]').click()");await pg.wait_for_timeout(900)
        t=await body(pg);check('Was kostet es' in t or 'Tarif' in t,'Parkhaus-Ansicht')
        check('Wochenmuster' in t,'Wochenmuster im Parkhaus')
        check(await ev(pg,"!!document.querySelector('[data-park]')"),'Knopf «Hier parkiert»')
        await ev(pg,"document.querySelector('[data-park]').click()");await pg.wait_for_timeout(900)
        check(await ev(pg,"!!JSON.parse(localStorage.getItem('pz.car')||'null')&&!document.querySelector('#carpill').hidden"),'Auto gemerkt, Knopf «Wo ist mein Auto?» erscheint')
        await pg.click('#carpill');await pg.wait_for_timeout(900)
        check('Wo ist mein Auto?' in await body(pg) and await ev(pg,"!!document.querySelector('#cdist')"),'Ansicht «Wo ist mein Auto?»')
        await pg.fill('#carnote','Etage 3, B12');await pg.wait_for_timeout(600)
        check(await ev(pg,"JSON.parse(localStorage.getItem('pz.car')).note")=='Etage 3, B12','Etage und Platz gespeichert')
        if await ev(pg,"!!document.querySelector('[data-ext=\"30\"]')"):
            e0=await ev(pg,"JSON.parse(localStorage.getItem('pz.car')).end");await ev(pg,"document.querySelector('[data-ext=\"30\"]').click()");await pg.wait_for_timeout(500)
            e1=await ev(pg,"JSON.parse(localStorage.getItem('pz.car')).end");check(abs(e1-e0-18e5)<5000,'+30 Min. verschiebt die Parkzeit')
        check(await ev(pg,fits),'Auto-Ansicht passt in die Breite')
        await ev(pg,"document.querySelector('[data-back]').click()");await pg.wait_for_timeout(700)
        check(await ev(pg,"!!document.querySelector('#carcard')&&"+fits),'Auto-Karte in der Liste passt in die Breite')
        await ev(pg,"__pz.S.car.start-=6e5")      # unter 2 Minuten wird nichts in den Verlauf geschrieben
        await ev(pg,"document.querySelector('[data-carclear]').click()");await pg.wait_for_timeout(700)
        check(await ev(pg,"localStorage.getItem('pz.car')==='null'&&document.querySelector('#carpill').hidden"),'Weggefahren')
        await ev(pg,"document.querySelector('[data-log]').click()");await pg.wait_for_timeout(600)
        check(await ev(pg,"(JSON.parse(localStorage.getItem('pz.log')||'[]')).length")==1 and 'Parkverlauf' in await body(pg),'Parkverlauf hat den Eintrag')
        await ev(pg,"document.querySelector('[data-back]').click()");await pg.wait_for_timeout(500)

        # --- Sprachen
        for lang,word in [('en','Recommendation'),('fr','Recommandation'),('it','Consiglio')]:
            await pg.select_option('#langsel',lang);await pg.wait_for_timeout(700)
            check(word in await body(pg),'Sprache '+lang)
        await pg.select_option('#langsel','de')

        # --- Bern: Parkhäuser und Strassenparkplätze
        await pg.goto(BASE+'?ziel=46.9479,7.4446&name=Bern')
        await ready(pg,"/Empfehlung/.test(document.querySelector('#body').innerText)&&/Parkhäuser/.test(document.querySelector('#body').innerText)")
        t=await body(pg);check('Empfehlung' in t and 'Parkhäuser' in t,'Bern: Parkhäuser')
        check(await ready(pg,"/Blaue Zone|gebührenpflichtig/.test(document.querySelector('#body').innerText)",15000),'Bern: Strassenparkplätze')

        # --- iPhone im Browser: Anleitung für den Home-Bildschirm
        ph=await page(ua=IOS,init=None,w=375)
        await ph.goto(BASE)
        check(await ready(ph,"document.querySelectorAll('#intro .hs li').length===3",8000),'iPhone: Anleitung für den Home-Bildschirm')
        check(not errs,'keine Skriptfehler '+'; '.join(errs[:3]))
        await b.close()
asyncio.run(main());srv.shutdown()
sys.exit(1 if fails else 0)
