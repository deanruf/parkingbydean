"""Speichert alle 15 Minuten die freien Plätze aus dem Parkleitsystem als Durchschnitt je Wochentag und halbe Stunde."""
import json,re,os,sys,datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out'
os.makedirs(OUT,exist_ok=True);P=os.path.join(OUT,'stats.json')
try:S=json.load(open(P))
except Exception:S={'v':1,'since':None,'runs':0,'g':{}}
try:x=get('https://www.pls-zh.ch/plsFeed/rss').decode('utf-8','replace')
except Exception as e:print('Zürich nicht erreichbar',repr(e)[:150]);x=''
now=datetime.datetime.now(ZoneInfo('Europe/Zurich'))
slot=now.weekday()*48+now.hour*2+(now.minute>=30)
n=0
for link,desc,pub in re.findall(r'<link>(.*?)</link>\s*<description>(.*?)</description>\s*<pubDate>(.*?)</pubDate>',x,re.S):
    m=re.search(r'pid=([\w-]+)',link);d=re.match(r'\s*(\S+)\s*/\s*(\S+)',desc)
    if not m or not d or d.group(1)!='open' or not d.group(2).isdigit():continue
    try:age=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.strptime(pub.strip(),'%a, %d %b %Y %H:%M:%S %Z').replace(tzinfo=datetime.timezone.utc)).total_seconds()
    except Exception:age=0
    if age>3600:continue          # veraltete Meldung nicht zählen
    free=int(d.group(2));g=S['g'].setdefault(m.group(1),{})
    v=g.get(str(slot),[free,0,0]);k=min(v[1]+1,12)
    if v[1]>=4:                                   # Treffsicherheit: Prognose vor dem Update mit dem echten Wert vergleichen
        e=S.setdefault('e',{}).get(m.group(1),[0,0]);ke=min(e[1]+1,200)
        S['e'][m.group(1)]=[round(e[0]+(abs(free-v[0])-e[0])/ke,1),e[1]+1]            # gleitender Mittelwert über ca. 12 Wochen
    v=[round(v[0]+(free-v[0])/k,1),v[1]+1,round(v[2]+((1 if free<=5 else 0)-v[2])/k,3)]
    g[str(slot)]=v;n+=1
S['last_n']=n
# weitere Städte (aus cities.py, alle 15 Min.)
try:
    LC=json.load(open(os.path.join(OUT,'live_ch.json')))
    for city in LC.get('c',{}).values():
        for lot in city.get('lots',[]):
            if lot.get('f') is None:continue
            try:
                if lot.get('ts') and (now-datetime.datetime.fromisoformat(lot['ts'].replace('Z','+00:00'))).total_seconds()>7200:continue   # veraltete Meldung
            except Exception:pass
            free=int(lot['f']);g=S['g'].setdefault(lot['id'],{})
            v=g.get(str(slot),[free,0,0]);k=min(v[1]+1,12)
            if v[1]>=4:
                e=S.setdefault('e',{}).get(lot['id'],[0,0]);ke=min(e[1]+1,200);S['e'][lot['id']]=[round(e[0]+(abs(free-v[0])-e[0])/ke,1),e[1]+1]
            g[str(slot)]=[round(v[0]+(free-v[0])/k,1),v[1]+1,round(v[2]+((1 if free<=5 else 0)-v[2])/k,3)];n+=1
except FileNotFoundError:pass
S['runs']+=1;S['since']=S['since'] or now.isoformat(timespec='minutes');S['at']=now.isoformat(timespec='minutes')
json.dump(S,open(P,'w'),separators=(',',':'))
print('garages',n,'slot',slot)
