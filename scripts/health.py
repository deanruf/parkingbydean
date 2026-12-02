"""Prüft nach jedem Lauf, ob alle Datenquellen liefern. Schreibt out/health.json und
gibt in GITHUB_OUTPUT aus, ob ein Issue eröffnet oder geschlossen werden soll."""
import json,os,sys,datetime
from zoneinfo import ZoneInfo
OUT=sys.argv[1] if len(sys.argv)>1 else 'out'
TZ=ZoneInfo('Europe/Zurich');now=datetime.datetime.now(TZ)
def load(n):
    try:return json.load(open(os.path.join(OUT,n)))
    except Exception:return None
H=load('health.json') or {'streak':{}}
st=H.setdefault('streak',{})
def check(key,ok):st[key]=0 if ok else st.get(key,0)+1
def age_h(ts):
    try:
        d=datetime.datetime.fromisoformat(str(ts).replace('Z','+00:00'))
        if d.tzinfo is None:d=d.replace(tzinfo=TZ)
        return (now-d).total_seconds()/3600
    except Exception:return 1e9
# Städte: in diesem Lauf erfolgreich abgefragt?
lc=load('live_ch.json') or {}
for k,c in (lc.get('c') or {}).items():
    ok=k in (lc.get('ok') or [])
    check('Stadt '+c.get('n',k),ok)
# Zürich (Prognose-Sammlung)
s=load('stats.json') or {}
check('Zürich Parkleitsystem',(s.get('last_n') or 0)>0)
# Nächtliche Dateien: nicht älter als 2 Tage
for f,label in [('tariffs.json','Tarife Zürich'),('events.json','Anlässe'),('prail_idx.json','P+Rail'),('tar_ch.json','Tarife weitere Städte')]:
    d=load(f);at=(d or {}).get('at') if isinstance(d,dict) else None
    if f=='tar_ch.json':at=(d or {}).get('_at')
    st[label]=0 if age_h(at)<50 else st.get(label,0)+1
# Schwellen: Städte nach 2 Std. Ausfall (8 Läufe), nächtliche Dateien sobald veraltet
bad=sorted(k for k,v in st.items() if (v>=8 if k.startswith(('Stadt','Zürich')) else v>=1))
H['bad']=bad;H['at']=now.isoformat(timespec='minutes')
json.dump(H,open(os.path.join(OUT,'health.json'),'w'),ensure_ascii=False,separators=(',',':'))
go=os.environ.get('GITHUB_OUTPUT')
body='Diese Datenquellen liefern seit einiger Zeit nichts mehr:\n\n'+'\n'.join(f'- {k} ({st[k]} Läufe)' for k in bad)+'\n\nDie App zeigt dort den letzten Stand als veraltet an. Das Issue schliesst sich von selbst, sobald alles wieder läuft.'
if go:
    with open(go,'a') as g:g.write(f"bad={'1' if bad else '0'}\n");g.write('body<<EOF\n'+body+'\nEOF\n')
print('Ausfälle:',bad or 'keine')
