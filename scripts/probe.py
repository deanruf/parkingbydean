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
B = 'https://data.bs.ch/api/explore/v2.1/catalog/datasets/100014'
get(B + '/records?limit=2&order_by=published%20desc', 2500)
get(B + '/records?limit=0&select=min(published)%20as%20a,max(published)%20as%20b,count(*)%20as%20n&where=published%3E%3D%222026-10-14%22', 600)
get(B + '/records?limit=40&select=id2,avg(free)%20as%20f,count(*)%20as%20n&group_by=id2&where=published%3E%3D%222026-12-01%22', 3000)
get('https://data.bs.ch/api/explore/v2.1/catalog/datasets/100088/records?limit=2', 1800)
S = 'https://daten.stadt.sg.ch/api/explore/v2.1/catalog/datasets/freie-parkplatze-in-der-stadt-stgallen-pls'
get(S + '/records?limit=0&select=count(*)%20as%20n', 400)
get('https://daten.stadt.sg.ch/api/explore/v2.1/catalog/datasets?limit=20&where=search(%22parkpl%22)&select=dataset_id,metas', 200, False)
b = get('https://daten.stadt.sg.ch/api/explore/v2.1/catalog/datasets?limit=30&where=search(%22park%22)', 200, False)
if b:
    for d in json.loads(b).get('results', []): print('   SG:', d.get('dataset_id'), '|', (d.get('metas', {}).get('default', {}) or {}).get('title'), '|', (d.get('metas', {}).get('default', {}) or {}).get('records_count'))
# Tarife Luzern und Genf
get('https://www.pls-luzern.ch/themes/New_pls-luzern/js/parkingConfig.js', 1500)
get('https://www.pls-luzern.ch/de/', 300, False)
b = get('https://vector.sitg.ge.ch/arcgis/rest/services/Hosted/Parkings_LAST/FeatureServer/0?f=json', 200, False)
if b: print('   Felder GE:', [f['name'] for f in json.loads(b).get('fields', [])])
