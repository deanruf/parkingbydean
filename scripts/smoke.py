"""Automatischer Test: startet die App lokal, prüft Liste, Karte, Parkhaus-Ansicht und Sprachen."""
import asyncio,threading,http.server,functools,sys,os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8799),functools.partial(Quiet,directory=ROOT))
threading.Thread(target=srv.serve_forever,daemon=True).start()
fails=[]
def check(ok,msg):
    print(('OK   ' if ok else 'FEHLER ')+msg)
    if not ok:fails.append(msg)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=os.environ.get('CHROME') or None,args=['--no-sandbox'])
        c=await b.new_context(viewport={'width':390,'height':844},locale='de-CH',service_workers='block')
        pg=await c.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('pz.intro','1')")
        await pg.goto('http://127.0.0.1:8799/?ziel=47.3712,8.5423&name=Paradeplatz');await pg.wait_for_timeout(8000)
        t=await pg.evaluate("document.querySelector('#body').innerText")
        check('Empfehlung' in t,'Liste mit Empfehlung')
        check(await pg.evaluate("document.querySelectorAll('.gm').length")>=10,'Parkhäuser auf der Karte')
        check(await pg.evaluate("!!document.querySelector('[data-g]')"),'Parkhaus-Liste')
        await pg.evaluate("document.querySelector('[data-g]').click()");await pg.wait_for_timeout(800)
        t=await pg.evaluate("document.querySelector('#body').innerText")
        check('Was kostet es' in t or 'Tarif' in t,'Parkhaus-Ansicht')
        await pg.evaluate("document.querySelector('[data-back]').click()");await pg.wait_for_timeout(500)
        for lang,word in [('en','Recommendation'),('fr','Recommandation'),('it','Consiglio')]:
            await pg.select_option('#langsel',lang);await pg.wait_for_timeout(600)
            t=await pg.evaluate("document.querySelector('#body').innerText");check(word in t,'Sprache '+lang)
        await pg.select_option('#langsel','de')
        await pg.goto('http://127.0.0.1:8799/?ziel=46.9479,7.4446&name=Bern');await pg.wait_for_timeout(8000)
        t=await pg.evaluate("document.querySelector('#body').innerText")
        check('Empfehlung' in t and 'Parkhäuser' in t,'Bern')
        check(not errs,'keine Skriptfehler '+'; '.join(errs[:3]))
        await b.close()
asyncio.run(main());srv.shutdown()
sys.exit(1 if fails else 0)
