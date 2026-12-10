"""Freie Plätze in Parkhäusern weiterer Schweizer Städte (alle 15 Min.), für Seiten ohne direkten Browser-Zugriff."""
import json,re,os,sys,html,datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
TZ=ZoneInfo('Europe/Zurich');now=datetime.datetime.now(TZ)
def iso(dt):return dt.astimezone(TZ).isoformat(timespec='minutes')
res={'at':iso(now),'c':{}}
import time
def city(key,name,fn):
    for attempt in (1,2):
        try:lots=fn();res['c'][key]={'n':name,'lots':lots};res.setdefault('ok',[]).append(key);print(name,len(lots));return
        except Exception as e:
            print('fehlt' if attempt==2 else 'nochmals',name,repr(e)[:200])
            if attempt==1:time.sleep(5)
def dur(s):
    s=s.lower().strip();m=re.match(r'^(\d+(?:[.,]\d+)?)\s*(h|std|min)',s)
    if not m:return None
    v=float(m.group(1).replace(',','.'));return v/60 if m.group(2)=='min' else v
def zug():
    d=json.loads(get('https://www.pls-zug.ch/?json=true'))
    out=[]
    for x in d['content']:
        steps=[];incr=None;cap=None
        for row in x.get('prices') or []:
            lab,val=(row[1] or '').strip(),(row[2] or '').strip().replace("'","")
            try:p=float(val)
            except Exception:continue
            if 'weitere' in lab.lower():incr=[1.0,p]
            elif '24' in lab and ('chst' in lab or 'Tages' in lab):cap=p
            elif dur(lab) is not None:steps.append([dur(lab),p])
        h=re.search(r'(\d[.,]\d{2})\s*m',html.unescape(re.sub('<[^>]+>',' ',x.get('additional') or '')))
        st='open' if (x.get('state') or '').lower().startswith('offen') else 'closed'
        out.append({'id':'zg:'+str(x['id']),'n':x['name'],'a':(x.get('address') or '')+', '+(x.get('plz') or '')+' '+(x.get('city') or 'Zug'),'lat':x['latitude'],'lng':x['longitude'],
          'f':x.get('free') if st=='open' else None,'s':st,'ts':iso(datetime.datetime.fromtimestamp(x['last_modified'],TZ)) if x.get('last_modified') else None,
          'tar':{'steps':sorted(steps),'incr':incr,'cap':cap} if steps else None,'h':float(h.group(1).replace(',','.')) if h else None})
    return out
def bern():
    page=get('https://www.parking-bern.ch/d/index.php').decode('utf-8','replace')
    pos={}
    for lat,lng,name,code in re.findall(r"new Parking\('p\d+',\s*([\d.]+),\s*([\d.]+),\s*'([^']*)',\s*'[^']*',\s*'([^']*)'",page):pos[code]=(float(lat),float(lng),name)
    x=get('https://www.parking-bern.ch/parkdata.xml').decode('utf-8-sig','replace')
    upd=re.search(r'updated="([^"]+)"',x);ts=None
    if upd:
        try:ts=iso(datetime.datetime.strptime(upd.group(1),'%d.%m.%Y %H:%M:%S').replace(tzinfo=TZ))
        except Exception:pass
    out=[]
    alias={'P+R':'PnR'}
    for name,state,cnt,free in re.findall(r'<parking name="([^"]+)" state="(\d)" spacecount="(-?\d+)" spacefree="(-?\d+)"',x):
        code=alias.get(name,name)
        if code not in pos:continue
        lat,lng,n=pos[code]
        out.append({'id':'be:'+code.lower().replace('+',''),'n':n+(' Parking' if not re.search(r'park|ride',n,re.I) else ''),'a':'Bern','lat':lat,'lng':lng,'t':int(cnt) if int(cnt)>0 else None,
          'f':int(free) if state=='1' else None,'s':'open' if state=='1' else 'closed','ts':ts})
    return out
def ods(base,ds,key,mapf):
    d=json.loads(get(f'{base}/api/explore/v2.1/catalog/datasets/{ds}/records?limit=100'))
    return [mapf(r) for r in d['results']]
def stgallen():
    def m(r):
        st='open' if r.get('ph_status_code')==1 else 'closed'
        return {'id':'sg:'+str(r['ph_id']),'n':r['ph_name'].replace('Parkhaus ',''),'a':'St. Gallen','lat':r['koordinaten']['lat'],'lng':r['koordinaten']['lon'],'t':r.get('anzahl_parkplatze'),
                'f':r.get('frei') if st=='open' else None,'s':st,'ts':r.get('letzte_aktualisierung')}
    return ods('https://daten.stadt.sg.ch','freie-parkplatze-in-der-stadt-stgallen-pls',None,m)
def basel():
    def m(r):
        g=r.get('geo_point_2d') or {};st=(r.get('status') or '').lower()
        return {'id':'bs:'+str(r.get('id') or r.get('name')),'n':re.sub(r'^Parkhaus\s+','',r.get('name') or ''),'a':(r.get('address') or '')+', Basel','lat':g.get('lat'),'lng':g.get('lon'),
                't':r.get('total'),'f':r.get('free') if st in('open','offen','') else None,'s':'open' if st in('open','offen','') else 'closed','ts':r.get('published')}
    return [x for x in ods('https://data.bs.ch','100088',None,m) if x['lat']]
def genf():
    d=json.loads(get('https://vector.sitg.ge.ch/arcgis/rest/services/Hosted/Parkings_LAST/FeatureServer/0/query?where=1%3D1&outFields=id,nom,capacite,placedisponible,date,etat&outSR=4326&f=json'))
    out=[]
    for f in d.get('features',[]):
        a=f['attributes'];g=f.get('geometry') or {}
        if a.get('id') in (None,-1) or not a.get('capacite') or g.get('x') is None:continue
        ts=iso(datetime.datetime.fromtimestamp(a['date']/1000,TZ)) if a.get('date') else None
        st='open' if a.get('etat')==1 else 'closed'
        out.append({'id':'ge:'+str(a['id']),'n':a['nom'],'a':'Genève','lat':round(g['y'],6),'lng':round(g['x'],6),'t':a['capacite'],
                    'f':min(a['placedisponible'],a['capacite']) if st=='open' and a.get('placedisponible') is not None else None,'s':st,'ts':ts})
    return out
def luzern():
    cfg=get('https://www.pls-luzern.ch/themes/New_pls-luzern/js/parkingConfig.js').decode('utf-8','replace')
    pos={}
    for code,body in re.findall(r"\b([A-Z]{2,3}\d{0,2}):\s*\{([^}]*)\}",cfg):
        m=dict(re.findall(r"(description|lat|lng|url):\s*'([^']*)'",body))
        if 'lat' in m and 'lng' in m:pos[code]=m
    d=json.loads(get('https://info.pls-luzern.ch/TeqParkingWS/GetFreeParks'))['data']['parkings']
    out=[]
    for code,x in d.items():
        p=pos.get(code)
        if not p or not x.get('capacity'):continue
        st='open' if x.get('opened') and not x.get('maintenance') else 'closed'
        out.append({'id':'lu:'+code.lower(),'n':p.get('description') or x.get('description'),'a':'Luzern','lat':float(p['lat']),'lng':float(p['lng']),'t':x['capacity'],
                    'f':x.get('vacancy') if st=='open' else None,'s':st,'ts':x.get('datestamp'),**({'u':p['url']} if p.get('url','').startswith('https://') and 'parkopedia' not in p['url'] else {})})   # nur Seiten der Betreiber, keine Vermittlungsportale
    return out
city('basel','Basel',basel);city('genf','Genève',genf);city('luzern','Luzern',luzern);city('bern','Bern',bern);city('stgallen','St. Gallen',stgallen);city('zug','Zug',zug)
prev={}
try:prev=json.load(open(os.path.join(OUT,'live_ch.json'))).get('c',{})
except Exception:pass
tarch={}
try:tarch=json.load(open(os.path.join(OUT,'tar_ch.json')))
except Exception:pass
for c in res['c'].values():                     # Tarife, Höhe, Öffnungszeiten aus dem nächtlichen Abgleich (scripts/tarch.py)
    for l in c['lots']:
        t=tarch.get(l['id'])
        if not t:continue
        for k in ('tar','alt','hrs','raw'):
            if t.get(k) and not l.get(k):l[k]=t[k]
        if t.get('h') and not l.get('h'):l['h']=t['h']
for k,v in prev.items():                       # Stadt nicht erreichbar: letzten Stand behalten (wird in der App als veraltet erkannt)
    if k not in res['c']:res['c'][k]=v
json.dump(res,open(os.path.join(OUT,'live_ch.json'),'w'),ensure_ascii=False,separators=(',',':'))
