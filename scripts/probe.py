# Prüft mögliche neue Datenquellen von GitHub aus (manuell gestartet). Gibt nur Auszüge aus.
import json, re, sys, urllib.request
UA = {'User-Agent': 'parkbydean-probe (+https://parkbydean.ch)'}
def get(u, n=1500, show=True):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40)
        b = r.read()
        print(f'## {u}\n   HTTP {r.status} · {len(b)} Bytes · {r.headers.get("Content-Type")}')
        if show: print('  ', b[:n].decode('utf-8', 'replace').replace('\n', ' ')[:n])
        return b
    except Exception as e:
        print(f'## {u}\n   FEHLER {e}')
B = 'https://map.bern.ch/arcgis/rest/services/Geoportal/Parkplaetze_oeffentlich/MapServer'
L = get(B + '/layers?f=json', 200, False)
if L:
    for l in json.loads(L).get('layers', []):
        print('   Ebene', l.get('id'), l.get('name'), l.get('geometryType'), [f['name'] for f in (l.get('fields') or [])])
    get(B + '/0/query?where=1%3D1&outFields=*&resultRecordCount=3&outSR=4326&f=geojson', 2500)
    get(B + '/0/query?where=1%3D1&returnCountOnly=true&f=json', 300)
for u in ['https://api.geo.bs.ch/collections?f=json', 'https://wfs.geo.bs.ch/?SERVICE=WFS&REQUEST=GetCapabilities']:
    b = get(u, 200, False)
    if b:
        t = b.decode('utf-8', 'replace')
        hits = sorted(set(re.findall(r'[\w:.-]*(?:[Pp]ark)[\w:.-]*', t)))
        print('   Treffer «park»:', hits[:60])
