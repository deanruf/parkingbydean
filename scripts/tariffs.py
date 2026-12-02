"""Nächtlicher Abgleich: Tarif-Text jedes Parkhauses mit dem Stand beim Bau vergleichen und Änderungen melden."""
import json,os,sys,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get,clean,segment,digest,parse_tariff
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
base=json.load(open(os.path.join(os.path.dirname(__file__),'baseline.json')))
res={'at':datetime.date.today().isoformat(),'g':{}}
for pid,b in base.items():
    try:txt=clean(get(b['url']))
    except Exception as e:print('fehlt',pid,e);continue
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
json.dump(res,open(os.path.join(OUT,'tariffs.json'),'w'),ensure_ascii=False,separators=(',',':'))
print('geprüft',len(res['g']))
