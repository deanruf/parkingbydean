"""Holt die Anlässe im Hallenstadion (öffentliche Veranstaltungsliste), damit die App vor vollen Parkhäusern in Oerlikon warnen kann."""
import re,html,json,os,sys,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
MON={'Jan':1,'Feb':2,'Mar':3,'Mär':3,'Apr':4,'May':5,'Mai':5,'Jun':6,'Jul':7,'Aug':8,'Sep':9,'Oct':10,'Okt':10,'Nov':11,'Dec':12,'Dez':12}
t=get('https://hallenstadion.ch/events/').decode('utf-8','replace')
t=re.sub(r'<svg.*?</svg>|<script.*?</script>|<style.*?</style>','',t,flags=re.S)
txt=html.unescape(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' | ',t)));txt=re.sub(r'(\|\s*)+','| ',txt)
ev=[];seen=set()
for name,d,m,y,hh,mm in re.findall(r'\|\s*([^|]{2,80}?)\s*\|\s*(\d{1,2})\s*\|\s*([A-Za-zä]{3})\s*\|\s*(\d{4})\s*\|\s*(\d{1,2}):(\d{2})\s*Uhr',txt):
    if m not in MON:continue
    s=f"{y}-{MON[m]:02d}-{int(d):02d}T{int(hh):02d}:{mm}"
    if (name,s) in seen:continue
    seen.add((name,s));ev.append({'t':name.strip()[:80],'s':s})
prev=[]
try:prev=json.load(open(os.path.join(OUT,'events.json'))).get('hs',[])
except Exception:pass
if not ev and prev:ev=prev                      # Seite nicht lesbar: alten Stand behalten
today=datetime.date.today().isoformat()
ev=[e for e in ev if e['s'][:10]>=today][:120]
json.dump({'at':today,'hs':ev},open(os.path.join(OUT,'events.json'),'w'),ensure_ascii=False,separators=(',',':'))
print('Anlässe',len(ev))
