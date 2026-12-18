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

        # --- Kartenansicht: Luftbild als Standard, eigene Wahl bleibt
        check(await ev(pg,"document.body.dataset.ms==='photo'&&JSON.parse(localStorage.getItem('pz.ms'))==='photo'"),'Luftbild ist die Standardansicht')
        await pg.click('#msbtn');await pg.wait_for_timeout(300);await pg.click('#msmenu [data-ms="dark"]');await pg.wait_for_timeout(500)
        await pg.reload();await ready(pg,"document.querySelectorAll('.gm').length>=10&&!!document.querySelector('[data-g]')")
        check(await ev(pg,"document.body.dataset.ms==='dark'"),'selbst gewählte Kartenansicht bleibt nach dem Neuladen')
        await pg.click('#msbtn');await pg.wait_for_timeout(300);await pg.click('#msmenu [data-ms="photo"]');await pg.wait_for_timeout(500)

        # --- Muster: Raster, Zeit antippen, Karte zeigt Erwartung
        has=await ready(pg,"document.querySelectorAll('.patc rect').length===168",8000)
        check(has,'«Wann hat es hier Platz?» mit Wochenraster')
        if has:
            await ev(pg,"document.querySelector('details[data-sec=pat]').open=true");await pg.wait_for_timeout(200)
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
        await ev(pg,"document.querySelector('[data-more]').click()");await pg.wait_for_timeout(500)
        check(await ev(pg,"['data-log','data-tm','data-ds','data-intro','data-siri'].every(a=>document.querySelector('.menu ['+a+']'))&&!!document.querySelector('#navsel')&&!!document.querySelector('#vh')&&!!document.querySelector('#langsel')"),'Seite «Mehr» mit Verlauf, Terminen, Einstellungen und Hilfe')
        check(await ev(pg,fits),'Seite «Mehr» passt in die Breite')
        await pg.select_option('#navsel','a');await pg.wait_for_timeout(200)
        check(await ev(pg,"__pz.navUrl('47.1,8.2').startsWith('https://maps.apple.com/')&&__pz.navUrl('47.1,8.2','w').includes('dirflg=w')"),'Karten-App einmal wählen: Apple Karten')
        await pg.select_option('#navsel','g');await pg.wait_for_timeout(200)
        check(await ev(pg,"__pz.navUrl('47.1,8.2').startsWith('https://www.google.com/maps/dir/')"),'Karten-App: zurück auf Google Maps')
        await ev(pg,"document.querySelector('[data-log]').click()");await pg.wait_for_timeout(600)
        check(await ev(pg,"(JSON.parse(localStorage.getItem('pz.log')||'[]')).length")==1 and 'Parkverlauf' in await body(pg),'Parkverlauf hat den Eintrag')
        await ev(pg,"document.querySelector('[data-back]').click()");await pg.wait_for_timeout(500)

        # --- Sprachen
        for lang,word in [('en','Recommendation'),('fr','Recommandation'),('it','Consiglio')]:
            await ev(pg,"__pz.setLang('"+lang+"')");await pg.wait_for_timeout(700)
            check(word in await body(pg),'Sprache '+lang)
        await ev(pg,"__pz.setLang('de')")

        # --- Bern: Parkhäuser und Strassenparkplätze
        await pg.goto(BASE+'?ziel=46.9479,7.4446&name=Bern')
        await ready(pg,"/Empfehlung/.test(document.querySelector('#body').innerText)&&/Parkhäuser/.test(document.querySelector('#body').innerText)")
        t=await body(pg);check('Empfehlung' in t and 'Parkhäuser' in t,'Bern: Parkhäuser')
        check(await ready(pg,"/Blaue Zone|gebührenpflichtig/.test(document.querySelector('#body details[data-sec=street]').textContent)",15000),'Bern: Strassenparkplätze (Abschnitt «Auf der Strasse»)')
        await ev(pg,"document.querySelector('details[data-sec=street] summary').click()");await pg.wait_for_timeout(300)
        check(await ev(pg,"document.querySelector('details[data-sec=street]').open&&JSON.parse(localStorage.getItem('pz.sec')).street===1&&document.querySelector('#streetcard').getBoundingClientRect().height>40"),'Abschnitt klappt auf und bleibt gemerkt')
        check(await ev(pg,fits),'offener Abschnitt passt in die Breite')

        # --- Daten vom eigenen Server, Zürich über den Ersatzweg, Datenstand, Kosten-Uhr, Ausweichen mit P+Rail
        import json,time
        iso=time.strftime('%Y-%m-%dT%H:%M:%S+00:00',time.gmtime());now=int(time.time()*1000);J={'Access-Control-Allow-Origin':'*'}
        pn=await page()
        ful=lambda d:(lambda r:r.fulfill(status=200,content_type='application/json',headers=J,body=json.dumps(d)))
        await pn.route('**/data/live_ch.json',ful({'at':iso,'ok':['basel'],'st':{'basel':iso},'c':{'basel':{'n':'Basel','lots':[{'id':'bs:test','n':'Testhaus','a':'Basel','lat':47.55,'lng':7.59,'t':100,'f':42,'s':'open','ts':iso}]}}}))
        await pn.route('**/data/live_zh.json',ful({'at':iso,'via':'parkendd','lots':{'urania':{'s':'open','f':123,'ts':now},'jelmoli':{'s':'open','f':7,'ts':now},'opera':{'s':'closed','f':None,'ts':now}}}))
        await pn.route('**/plsFeed/rss',lambda r:r.abort())
        async def loc(r):
            x=re.search(r'[?&]x=([\d.]+)',r.request.url).group(1);y=re.search(r'[?&]y=([\d.]+)',r.request.url).group(1)
            await r.fulfill(status=200,content_type='application/json',headers=J,body=json.dumps({'stations':[{'id':'s'+x.replace('.',''),'name':'Bahnhof','coordinate':{'x':float(x),'y':float(y)}}]}))
        await pn.route('**/v1/locations**',loc)
        await pn.route('**/v1/connections**',ful({'connections':[{'from':{'departure':'2026-12-15T10:42:00+0100'},'to':{'arrival':'2026-12-15T10:54:00+0100'},'duration':'00d00:12:00','sections':[{'journey':{}}]}]}))
        await pn.goto(BASE+'?ziel=47.3712,8.5423&name=Paradeplatz')
        check(await ready(pn,"__pz.S.ch&&__pz.S.ch.srv===true&&(__pz.S.live['bs:test']||{}).free===42"),'freie Plätze der Städte kommen vom eigenen Server')
        check(await ready(pn,"__pz.S.zhVia==='pdd'&&(__pz.S.live.urania||{}).free===123&&__pz.S.liveErr===false",15000),'Zürich über den eigenen Server, wenn das Parkleitsystem nicht antwortet')
        await ev(pn,"document.querySelector('[data-more]').click()");await pn.wait_for_timeout(500)
        check(await ev(pn,"!!document.querySelector('.menu [data-ds]')"),'«Datenstand» steht unter «Mehr»')
        check(await ev(pn,"(document.querySelector('a[data-fb]')||{}).href||''")=='mailto:feedback@parkbydean.ch?subject=Feedback%20zu%20Parking%20by%20Dean','Feedback-Link öffnet ein Mail')
        check(await ev(pn,fits),'Seite «Mehr» mit Feedback passt in die Breite')
        await ev(pn,"document.querySelector('[data-back]').click()");await pn.wait_for_timeout(500)
        await pn.click('#live');await pn.wait_for_timeout(700)
        t=await body(pn);check('Wie aktuell sind die Zahlen?' in t and 'Ersatzquelle ParkenDD' in t and '1 von 1 Parkhäusern melden' in t and 'aktuell' in t,'«live» antippen öffnet den Datenstand je Stadt')
        check(await ev(pn,fits),'Datenstand passt in die Breite')
        await ev(pn,"document.querySelector('[data-back]').click()");await pn.wait_for_timeout(500)
        # Kosten-Uhr
        await ev(pn,"__pz.openGarage('urania')");await pn.wait_for_timeout(800)
        await ev(pn,"document.querySelector('[data-park]').click()");await pn.wait_for_timeout(800)
        await ev(pn,"__pz.S.car.start-=50*6e4;__pz.backToList()");await pn.wait_for_timeout(700)
        k=await ev(pn,"JSON.stringify(__pz.costNow(__pz.S.car))");print('     Kosten-Uhr:',k)
        check(await ev(pn,"(()=>{const k=__pz.costNow(__pz.S.car),el=document.querySelector('#carcard .cst');return !!k&&k.v>0&&!!k.nx&&k.nx.v>k.v&&k.nx.m>=1&&!!el&&/Bisher ca. CHF/.test(el.textContent)&&/in [0-9]+ Min. CHF/.test(el.textContent)})()"),'Kosten-Uhr auf der Auto-Karte')
        check(await ev(pn,fits),'Auto-Karte mit Kosten passt in die Breite')
        await ev(pn,"__pz.S.car.start-=6e5;document.querySelector('[data-carclear]').click()");await pn.wait_for_timeout(600)
        # P+Rail: rund ums Ziel alles knapp
        check(await ev(pn,"!document.querySelector('[data-pra]')"),'P+Rail-Ausweichen erscheint nicht, solange es Platz hat')
        await ev(pn,"(()=>{const now=Date.now();for(const g of __pz.GARAGES)if(!g.src)__pz.S.live[g.id]={state:'open',free:2,ts:now};__pz.render(true)})()");await pn.wait_for_timeout(500)
        has=await ev(pn,"!!document.querySelector('[data-pra]')");check(has,'P+Rail-Ausweichen erscheint, wenn es rund ums Ziel eng ist')
        if has:
            await ev(pn,"document.querySelector('[data-pra]').click()")
            ok=await ready(pn,"document.querySelectorAll('.pra .prab').length>=1",30000)
            print('     P+Rail:',(await ev(pn,"(document.querySelector('.pra')||document.querySelector('.ovres')||{}).innerText||''")).replace('\n',' | ')[:300])
            check(ok and 'Min. mit dem ÖV bis zum Ziel' in await body(pn),'P+Rail-Vorschläge mit Fahrzeit')
            check(await ev(pn,fits),'P+Rail-Vorschläge passen in die Breite')
            for lang,word in [('en','min by public transport'),('fr','min en transports publics'),('it','min con i mezzi pubblici')]:
                await ev(pn,"__pz.setLang('"+lang+"')");await pn.wait_for_timeout(600)
                check(word in await body(pn),'P+Rail in Sprache '+lang)
            await ev(pn,"__pz.setLang('de')")

        # --- iPhone im Browser: Anleitung für den Home-Bildschirm
        ph=await page(ua=IOS,init=None,w=375)
        await ph.goto(BASE)
        check(await ready(ph,"document.querySelectorAll('#intro .how li').length===3&&!!document.querySelector('#intro [data-tohome]')",8000),'iPhone: Einführung auf einer Seite')
        check(await ev(ph,"(()=>{const b=document.querySelector('#intro .box').getBoundingClientRect();return b.width<=375&&[...document.querySelectorAll('#intro button')].every(x=>x.scrollWidth<=x.clientWidth+1&&x.getBoundingClientRect().height>=44)})()"),'Einführung: Knöpfe ganz lesbar und gross genug')
        await ph.click('#intro [data-tohome]')
        check(await ready(ph,"document.querySelectorAll('#intro .hs li').length===3",8000),'iPhone: Anleitung für den Home-Bildschirm auf Wunsch')
        await ph.click('#intro [data-next]');await ph.wait_for_timeout(400)
        # --- Liste: kurz, Empfehlung im Bild, Tippflächen und Schrift
        await ph.goto(BASE+'?ziel=47.3696,8.5392&name=Paradeplatz');await ready(ph,"!!document.querySelector('#body .rec .acts')&&document.querySelectorAll('#body [data-g]').length>=6")
        await ph.wait_for_timeout(900)
        check(await ev(ph,"(()=>{const a=document.querySelector('#body .rec .acts').getBoundingClientRect();return a.bottom<=innerHeight&&a.top>0})()"),'Empfehlung mit «Route starten» ist ohne Scrollen sichtbar')
        n=await ev(ph,"document.querySelectorAll('#dyn > button.g').length");check(n==6,'Liste zeigt die 6 nächsten Parkhäuser ('+str(n)+')')
        await ev(ph,"document.querySelector('[data-allg]').click()");await ph.wait_for_timeout(400)
        check(await ev(ph,"document.querySelectorAll('#dyn > button.g').length>6&&document.querySelector('[data-allg]').getAttribute('aria-expanded')==='true'"),'«Alle Parkhäuser anzeigen» zeigt den Rest')
        await ev(ph,"document.querySelector('[data-allg]').click()");await ph.wait_for_timeout(300)
        check(await ev(ph,"document.querySelector('#planbox').hidden&&/2 Std[.]/.test(document.querySelector('#plantxt').textContent)&&/ab jetzt/.test(document.querySelector('#plantxt').textContent)"),'Parkdauer und Ankunft in einer Zeile')
        await ph.click('[data-plan]');await ph.wait_for_timeout(300);await ph.click('#planbox [data-dur="4"]');await ph.wait_for_timeout(400)
        check(await ev(ph,"!document.querySelector('#planbox').hidden&&/4 Std[.]/.test(document.querySelector('#plantxt').textContent)&&/4 Std[.]/.test(document.querySelector('.rec .rs').textContent)"),'Zeile öffnet sich, neue Parkdauer wirkt sofort')
        MEAS="(()=>{const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&!e.closest('[hidden]')&&!e.closest('details:not([open]) > :not(summary)')};const sm=[],tg=[];document.querySelectorAll('#sheet *,#top *').forEach(e=>{if(!vis(e))return;for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()){if(parseFloat(getComputedStyle(e).fontSize)<12)sm.push(n.textContent.trim().slice(0,16));break}});document.querySelectorAll('#sheet button,#sheet a,#sheet select,#sheet input,#sheet summary,#top button,.chip').forEach(e=>{if(!vis(e))return;const r=e.getBoundingClientRect();if(r.height<43.5||r.width<43.5)tg.push((e.id||e.className||e.tagName)+' '+Math.round(r.width)+'x'+Math.round(r.height))});return JSON.stringify({sm,tg})})()"
        for name,go in [('Liste',"document.querySelectorAll('details.sec').forEach(d=>d.open=true)"),('Parkhaus',"__pz.openGarage('urania')"),('Mehr',"__pz.backToList();document.querySelector('[data-more]').click()"),('Datenstand',"document.querySelector('.menu [data-ds]').click()"),('Parkverlauf',"__pz.backToList();document.querySelector('[data-more]').click();document.querySelector('.menu [data-log]').click()"),('Feste Termine',"__pz.backToList();document.querySelector('[data-more]').click();document.querySelector('.menu [data-tm]').click()")]:
            await ev(ph,go);await ph.wait_for_timeout(700);m=json.loads(await ev(ph,MEAS))
            check(not m['sm'] and not m['tg'],name+': keine Schrift unter 12 px, alle Tippflächen mind. 44 px '+(json.dumps(m,ensure_ascii=False)[:300] if m['sm'] or m['tg'] else ''))
            check(await ev(ph,fits),name+' passt bei 375 px in die Breite')
        check(not errs,'keine Skriptfehler '+'; '.join(errs[:3]))
        await b.close()
asyncio.run(main());srv.shutdown()
sys.exit(1 if fails else 0)
