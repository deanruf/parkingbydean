"""Freie Plätze in Parkhäusern weiterer Schweizer Städte (alle 15 Min.), für Seiten ohne direkten Browser-Zugriff."""
import json,re,os,sys,html,datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
TZ=ZoneInfo('Europe/Zurich');now=datetime.datetime.now(TZ)
def iso(dt):return dt.astimezone(TZ).isoformat(timespec='minutes')
res={'at':iso(now),'c':{}}
def city(key,name,fn):
    try:lots=fn();res['c'][key]={'n':name,'lots':lots};print(name,len(lots))
    except Exception as e:print('fehlt',name,repr(e)[:200])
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
city('basel','Basel',basel);city('bern','Bern',bern);city('stgallen','St. Gallen',stgallen);city('zug','Zug',zug)
prev={}
try:prev=json.load(open(os.path.join(OUT,'live_ch.json'))).get('c',{})
except Exception:pass
for k,v in prev.items():                       # Stadt nicht erreichbar: letzten Stand behalten (wird in der App als veraltet erkannt)
    if k not in res['c']:res['c'][k]=v
json.dump(res,open(os.path.join(OUT,'live_ch.json'),'w'),ensure_ascii=False,separators=(',',':'))
