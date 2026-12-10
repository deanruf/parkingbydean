"""Einmalig: Verlauf der Basler Parkhäuser nachladen, damit die Muster dort nicht bei null beginnen.
Quelle: Kanton Basel-Stadt, «Zeitreihe der Belegung öffentlicher Parkhäuser Basel» (data.bs.ch, Datensatz 100014,
stündliche Werte). Die letzten 8 Wochen werden je Wochentag und halbe Stunde gemittelt und mit den eigenen
Messungen in stats.json zusammengeführt. Läuft nur einmal (Merker S['bf']['bs'])."""
import json,os,sys,datetime,collections,urllib.parse
from zoneinfo import ZoneInfo
sys.path.insert(0,os.path.dirname(__file__))
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';P=os.path.join(OUT,'stats.json');TZ=ZoneInfo('Europe/Zurich')
try:S=json.load(open(P))
except Exception:sys.exit('stats.json fehlt noch')
if S.get('bf',{}).get('bs'):print('Basel-Verlauf ist schon nachgeladen:',S['bf']['bs']);sys.exit(0)
now=datetime.datetime.now(TZ);since=(now-datetime.timedelta(days=56)).astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
src=os.environ.get('BS_FILE')
if src:rows=json.load(open(src))
else:
    from plsparse import get
    q=urllib.parse.urlencode({'select':'published,free,id','where':f'published>="{since}"','timezone':'UTC'})
    rows=json.loads(get('https://data.bs.ch/api/explore/v2.1/catalog/datasets/100014/exports/json?'+q,timeout=180))
A=collections.defaultdict(lambda:collections.defaultdict(list))
for r in rows:
    if r.get('free') is None or not r.get('id') or not r.get('published'):continue
    t=datetime.datetime.fromisoformat(r['published'].replace('Z','+00:00')).astimezone(TZ)
    A['bs:'+r['id']][t.weekday()*48+t.hour*2+(t.minute>=30)].append(int(r['free']))
done=0;skipped=[]
for gid,slots in A.items():
    if gid not in S['g']:skipped.append(gid+' (nicht in der App)');continue
    if max(max(v) for v in slots.values())==0:skipped.append(gid+' (immer 0 frei, wohl geschlossen)');continue
    g=S['g'][gid]
    for sl,vals in slots.items():
        n=len(vals);mean=sum(vals)/n;pf=sum(1 for x in vals if x<=5)/n;e=g.get(str(sl))
        if e and e[1]>0:c=e[1];mean=(mean*n+e[0]*c)/(n+c);pf=(pf*n+e[2]*c)/(n+c);n+=c
        g[str(sl)]=[round(mean,1),min(n,12),round(pf,3)]
    done+=1
print('Zeilen',len(rows),'· Parkhäuser ergänzt',done,'· übersprungen',skipped)
if done<5:sys.exit('zu wenige Parkhäuser, stats.json bleibt unverändert')
S.setdefault('bf',{})['bs']=now.date().isoformat()
json.dump(S,open(P,'w'),separators=(',',':'))
