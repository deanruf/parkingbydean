"""Strassenparkplätze der Stadt Bern (Open Data «Parkplätze (öffentlich)», Tiefbau Stadt Bern), nächtlich.
Schreibt street_be.txt im gleichen Format wie die Zürcher Daten in der App (Breite als laufende Differenz ab 47.3,
Länge ab 8.44, je ×100000; Code = Klasse·16; Tarif-Kennung 255 = Bern). Pro Parkfeld-Fläche so viele Punkte,
wie die Fläche Parkfelder hat, gleichmässig entlang ihrer Längsachse."""
import json,math,os,sys,collections,urllib.parse,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
B='https://map.bern.ch/arcgis/rest/services/Geoportal/Parkplaetze_oeffentlich/MapServer'
LAY={12:0,11:1,13:1,14:1,5:3,7:4}          # Ebene → Klasse der App (0 blau, 1 weiss gebührenpflichtig, 3 Gehbehinderte, 4 E-Auto)
def query(lid):
    feats,off=[],0
    while True:
        q=urllib.parse.urlencode({'where':'1=1','outFields':'*','returnGeometry':'true','outSR':'4326','f':'geojson','resultOffset':off,'resultRecordCount':1000})
        d=json.loads(get(f'{B}/{lid}/query?{q}',timeout=120));fs=d.get('features') or []
        feats+=fs;off+=len(fs)
        more=d.get('exceededTransferLimit') or (d.get('properties') or {}).get('exceededTransferLimit')
        if not fs or (len(fs)<1000 and not more) or off>60000:break
    return feats
def axis(ring):
    lat0=sum(p[1] for p in ring)/len(ring);k=math.cos(math.radians(lat0))
    best=(0,ring[0],ring[0])
    for i,a in enumerate(ring):
        for b in ring[i+1:]:
            d=((a[0]-b[0])*k)**2+(a[1]-b[1])**2
            if d>best[0]:best=(d,a,b)
    return best[1],best[2]
pts=[];stat=collections.Counter();skip=collections.Counter()
for lid,cls in LAY.items():
    try:fs=query(lid)
    except Exception as e:print('Ebene',lid,'Fehler',e);continue
    print('Ebene',lid,len(fs),'Objekte')
    for f in fs:
        p=f.get('properties') or {};g=f.get('geometry') or {}
        st=str(p.get('Status_beschrieb') or p.get('Status') or '')
        stat[(lid,st)]+=1
        if any(w in st.lower() for w in ('aufgehoben','geplant','projekt','ausser betrieb')):skip[st]+=1;continue
        if g.get('type')=='Point':
            lng,lat=g['coordinates'][:2];pts.append((lat,lng,cls));continue
        if g.get('type') not in ('Polygon','MultiPolygon'):continue
        rings=g['coordinates'] if g['type']=='Polygon' else [r for poly in g['coordinates'] for r in poly[:1]]
        ring=rings[0]
        if len(ring)<3:continue
        n=max(1,min(int(p.get('Anzahl_parkfelder') or 1),80))
        a,b=axis(ring[:-1] if ring[0]==ring[-1] else ring)
        for j in range(n):
            t=(j+.5)/n;pts.append((a[1]+(b[1]-a[1])*t,a[0]+(b[0]-a[0])*t,cls))
pts=[x for x in pts if 46.85<x[0]<47.05 and 7.25<x[1]<7.6]
pts.sort()
out,la=[],0
for lat,lng,cls in pts:
    y=round((lat-47.3)*1e5);out+= [str(y-la),str(round((lng-8.44)*1e5)),str(cls<<4),'255'];la=y
print('Status:',dict(stat));print('übersprungen:',dict(skip));print('Punkte:',len(pts),collections.Counter(c for *_,c in pts))
if len(pts)<2000:sys.exit('zu wenige Punkte, Datei bleibt unverändert')
open(os.path.join(OUT,'street_be.txt'),'w').write(','.join(out))
json.dump({'n':len(pts),'_at':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')},open(os.path.join(OUT,'street_be_meta.json'),'w'))
