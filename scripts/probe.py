# Prüft mögliche neue Datenquellen von GitHub aus (manuell gestartet). Gibt nur Auszüge aus.
import json, sys, urllib.request
UA = {'User-Agent': 'parkbydean-probe (+https://parkbydean.ch)'}
def get(u, n=1500):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30)
        b = r.read()
        print(f'## {u}\n   HTTP {r.status} · {len(b)} Bytes · {r.headers.get("Content-Type")}')
        print('  ', b[:n].decode('utf-8', 'replace').replace('\n', ' ')[:n])
        return b
    except Exception as e:
        print(f'## {u}\n   FEHLER {e}')
W = 'https://stadtplan.winterthur.ch/wms/Parkleitsystem'
cap = get(W + '?SERVICE=WFS&REQUEST=GetCapabilities', 4000)
for fmt in ['geojson', 'application/json', 'GML2']:
    get(W + f'?SERVICE=WFS&VERSION=1.1.0&REQUEST=GetFeature&TYPENAME=ms:ParkleitsystemLayer&OUTPUTFORMAT={fmt}&SRSNAME=EPSG:4326', 3000)
get('https://data.bs.ch/api/explore/v2.1/catalog/datasets/100329/records?limit=3', 3000)
get('https://data.bs.ch/api/explore/v2.1/catalog/datasets/100329/records?limit=0&group_by=typ', 1500)
get('https://data.bs.ch/api/explore/v2.1/catalog/datasets/100329?select=fields', 3000)
