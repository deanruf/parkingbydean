# Prüft mögliche neue Datenquellen von GitHub aus (manuell gestartet). Gibt nur Auszüge aus.
import json, re, sys, time, urllib.request
UA = {'User-Agent': 'parkbydean-probe (+https://parkbydean.ch)'}
def get(u, n=1500, show=True):
    for k in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
            b = r.read()
            print(f'## {u}\n   HTTP {r.status} · {len(b)} Bytes · {r.headers.get("Content-Type")}')
            if show: print('  ', b[:n].decode('utf-8', 'replace').replace('\n', ' ')[:n])
            return b
        except Exception as e:
            err = e; time.sleep(3)
    print(f'## {u}\n   FEHLER {err}')
b = get('https://www.pls-zh.ch/plsFeed/rss', 900)
if b: print('   Einträge:', b.count(b'<item>'))
get('https://api.parkendd.de/Zuerich', 400)
