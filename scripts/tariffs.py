"""Nächtlicher Abgleich: Tarif-Text jedes Parkhauses mit dem Stand beim Bau vergleichen und Änderungen melden."""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get,clean,segment,digest,parse_tariff
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
base=json.load(open(os.path.join(os.path.dirname(__file__),'baseline.json')))
res={'at':datetime.date.today().isoformat(),'g':{}}
miss=0
for pid,b in base.items():
    try:txt=clean(get(b['url'],timeout=15));miss=0
    except Exception as e:
        print('fehlt',pid,e);miss+=1
        if miss>=3:sys.exit('Parkleitsystem Zürich nicht erreichbar, Tarif-Abgleich bleibt beim letzten Stand')   # nicht 37-mal auf das Zeitlimit warten
        continue
    lines=segment(txt)
    if not lines:continue
    h=digest(lines)
    if h==b['hash']:res['g'][pid]={'changed':False};continue
    res['g'][pid]={'changed':True,'since':res['at'],'raw':lines,'tar':parse_tariff(txt)}
    print('geändert',pid)
prev={}
try:prev=json.load(open(os.path.join(OUT,'tariffs.json')))['g']
except Exception:pass
for pid,v in res['g'].items():
    if v.get('changed') and prev.get(pid,{}).get('changed') and prev[pid].get('raw')==v['raw']:v['since']=prev[pid]['since']
if len(res['g'])<len(base)//2:sys.exit('zu wenige Tarifseiten gelesen, tariffs.json bleibt unverändert')
json.dump(res,open(os.path.join(OUT,'tariffs.json'),'w'),ensure_ascii=False,separators=(',',':'))
print('geprüft',len(res['g']))
