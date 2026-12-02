"""Tarife, Höhe und Öffnungszeiten der Parkhäuser in Basel, Bern und St. Gallen (nächtlich).
Liest die Seiten der Parkleitsysteme, schreibt out/tar_ch.json: {id: {tar, alt, hrs, h, raw}}."""
import json,re,os,sys,html,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)

DAYS={'mo':1,'montag':1,'di':2,'dienstag':2,'mi':3,'mittwoch':3,'do':4,'donnerstag':4,'fr':5,'freitag':5,'sa':6,'samstag':6,'so':0,'sonntag':0}
def toks(raw:bytes):
    t=raw.decode('utf-8','replace')
    t=re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->','',t,flags=re.S)
    t=html.unescape(re.sub(r'<(br|/p|/li|/td|/tr|/h\d|/div)[^>]*>','|',t,flags=re.I));t=re.sub(r'<[^>]+>',' ',t)
    return [re.sub(r'\s+',' ',x).strip() for x in t.split('|') if x.strip()]
def num(s):return float(s.replace("'",'').replace(',','.'))
def days_of(tok):
    """'Montag - Samstag', 'Mo - So', 'So - Fr', 'Sonntag', 'täglich' → Liste der Wochentage (0=So) oder None."""
    s=tok.lower().replace('–','-').replace(' bis ','-')
    if re.search(r'täglich|mo\s*-\s*so\b|montag\s*-\s*sonntag',s):return [0,1,2,3,4,5,6]
    m=re.match(r'^(?:an\s+)?([a-zä]+)\.?\s*-\s*([a-zä]+)\.?\b',s)
    if m and m.group(1) in DAYS and m.group(2) in DAYS:
        a,b=DAYS[m.group(1)],DAYS[m.group(2)];out=[];d=a
        while True:
            out.append(d)
            if d==b:break
            d=(d+1)%7
        return sorted(out)
    m=re.match(r'^(?:an\s+)?(sonntag|samstag|sonn-|sonn- und feiertag)',s)
    if m:return [0] if m.group(1).startswith('sonn') else [6]
    return None
TW=re.compile(r'(\d{1,2})[.:](\d{2})\s*(?:uhr)?\s*[-–]\s*(\d{1,2})[.:](\d{2})',re.I)
def window(tok):
    m=TW.search(tok)
    if not m:return None
    f=int(m.group(1))+int(m.group(2))/60;t=int(m.group(3))+int(m.group(4))/60
    if f>=24:f=0
    if t==0:t=24
    return [round(f,2),round(t,2)]
def steps_of(seg):
    """Segment → (steps, incr) in Stunden/CHF."""
    first=seg['first'];unit=seg.get('unit')
    if not unit and not first:return None
    if not unit:unit=first[-1] if len(first)==1 else [first[-1][0]-first[-2][0],first[-1][1]-first[-2][1]]
    st=[[round(m/60,4),round(p,2)] for m,p in first] or [[round(unit[0]/60,4),round(unit[1],2)]]
    return st,[round(unit[0]/60,4),round(unit[1],2)]
def label(seg):
    f,t=seg['w'];d=seg['d']
    if seg.get('n'):return seg['n']
    if d==[0]:return 'Sonntagstarif'
    if f>=18 and (t<=6 or t==24) or (f>=22 or t<=7 and f<t and f==0):return 'Nachttarif' if (t<=8 or f>=22) else 'Abendtarif'
    if f>=17:return 'Abendtarif'
    return 'Tarif %02d–%02d Uhr'%(int(f),int(t))
def build(tk,takt=None):
    """Tokens des Tarifabschnitts → (tar, alt, raw)."""
    segs=[];cur=None;days=[1,2,3,4,5,6,0];cap=None;raw=[];stop=False;name=None;free=None;grund=None;colunit=None
    for i,k in enumerate(tk):
        low=k.lower()
        mcap=re.search(r'(?:tagesmaximum|maximum für 24 stunden|tagespauschale|bis 24 stunden|max\.? 24 ?h|24 std\.?)\D{0,12}(?:chf\s*)?([\d.]+)',low)
        if mcap is None and re.search(r'maximum für 24 stunden|tagesmaximum$',low) and i+1<len(tk) and re.match(r'^[\d.]+$',tk[i+1]):mcap=re.match(r'([\d.]+)',tk[i+1])
        if mcap and cap is None:
            try:cap=num(mcap.group(1))
            except ValueError:pass
        if re.search(r'sondertarif|veranstaltung|spezialpreis|verlorene|zahlungsmittel|preisberechnung|dauermiet|monatskarte|abonnement',low):stop=True
        if len(raw)<24 and not re.match(r'^[\d.]+$',k):raw.append(k)
        if stop:continue
        if 'normaltarif' in low and segs:segs=[];cur=None;free=None     # Vorspann (z.B. Kurzparking) verwerfen
        if re.search(r'nachttarif',low):name='Nachttarif'
        elif re.search(r'abendtarif',low):name='Abendtarif'
        elif 'normaltarif' in low:name=None
        d=days_of(k)
        if d:days=d
        m=re.search(r'(\d+)\s*min(?:uten)?\.?\s*gratis',low)
        if m:free=int(m.group(1))
        w=window(k)
        if w:cur={'d':days,'w':w,'first':[],'unit':None,'n':name};segs.append(cur)
        def need():
            nonlocal cur
            if cur is None:cur={'d':days,'w':[0,24],'first':[],'unit':None,'n':name};segs.append(cur)
            return cur
        # Bern: Spalten «inkl. erste 60 Min.» (Grundtaxe) und «pro 15 Min.», Preise als reine Zahlen
        m=re.match(r'^inkl\.?\s*erste\s*(\d+)\s*min',low)
        if m:grund=int(m.group(1));continue
        m=re.match(r'^pro\s*(\d+)\s*min\.?$',low)
        if m:colunit=int(m.group(1));continue
        if re.match(r'^[\d.]+$',k) and cur is not None and colunit:
            if grund and not cur['first']:cur['first']=[[grund,num(k)]]
            elif cur['unit'] is None:cur['unit']=[colunit,num(k)]
            continue
        # «30 Min. CHF 2.00»
        m=re.match(r'^(\d+)\s*min\.?\s*chf\s*([\d.]+)',low)
        if m:need()['first'].append([int(m.group(1)),num(m.group(2))]);continue
        # «pro angebrochene Std. CHF 1.00», «Bis 6 Stunden pro Stunde CHF 2.50»
        m=re.search(r'pro\s*(weitere\s*)?(?:angebrochene|angefangene)?\s*(?:std|stunde|(\d+)\s*min)\.?\s*chf\s*([\d.]+)',low)
        if m:
            s=need();u=int(m.group(2)) if m.group(2) else 60;p=num(m.group(3))
            if m.group(1) or re.match(r'^danach',low):
                if s['unit'] is None:s['unit']=[u,p]
                elif not s['first']:s['first']=[s['unit']];s['unit']=[u,p]
            elif s['unit'] is None:s['unit']=[u,p]
            continue
        # «1. Std.: CHF 2.00», «erste Stunde CHF 1.50 / 30 Min.», «bis 20 Minuten CHF 0.50»
        m=re.search(r'(?:^1\s*\.\s*std|erste stunde)\D*?chf\s*([\d.]+)(?:\s*/\s*(\d+)\s*min)?',low)
        if m:
            s=need();p=num(m.group(1))
            if m.group(2):u=int(m.group(2));s['first']=[[u*j,p*j] for j in range(1,60//u+1)]
            else:s['first'].append([60,p])
            continue
        m=re.search(r'bis\s*(\d+)\s*min(?:uten)?\.?\s*chf\s*([\d.]+)',low)
        if m:need()['first'].append([int(m.group(1)),num(m.group(2))]);continue
        # «ab 2. Std.: CHF 1.00 / 30 Min.», «CHF 3.00 / Std.», «CHF 2.60 / Stunde»
        m=re.search(r'chf\s*([\d.]+)\s*(?:/|pro)\s*(?:(\d+)\s*min|std|stunde)',low)
        if m:
            s=need();p=num(m.group(1));u=int(m.group(2)) if m.group(2) else 60
            if re.search(r'ab\s*(2\.|zweit)',low):
                if s['unit'] and not s['first']:s['first']=[s['unit']] if s['unit'][0]>=60 else [[s['unit'][0]*j,s['unit'][1]*j] for j in range(1,60//s['unit'][0]+1)]
                s['unit']=[u,p]
            elif s['unit'] is None and not s['first']:
                if u==60 and takt:s['unit']=[takt,p*takt/60]
                else:s['unit']=[u,p]
            elif s['unit'] is None:s['unit']=[u,p]
            continue
    segs=[s for s in segs if s['unit'] or s['first']]
    if not segs:return None,None,raw
    def covers(s,day,h):
        f,t=s['w']; return day in s['d'] and (f<=h<t if f<t else (h>=f or h<t))
    base=next((s for s in segs if covers(s,1,12)),segs[0])
    st,inc=steps_of(base)
    if free:st=[[round(free/60,4),0]]+[x for x in st if x[0]>free/60]
    tar={'steps':st,'incr':inc,'cap':cap}
    alt=[]
    for s in segs:
        if s is base:continue
        r=steps_of(s)
        if not r:continue
        if s['first']==base['first'] and s['unit']==base['unit']:continue
        alt.append({'n':label(s),'d':s['d'],'f':s['w'][0],'t':s['w'][1],'s':r[0],'i':r[1]})
    # Tage, an denen das Basis-Fenster nicht gilt und kein anderes Segment greift (z.B. Sonntag), laufen zum Basistarif
    return tar,alt or None,raw
def height(tk):
    for k in tk:
        m=re.search(r'(?:einfahrtsh|durchfahrtsh|max\.?\s*h)[^\d]{0,20}(\d[.,]\d{1,2})\s*m',k.lower())
        if m:return num(m.group(1))
    return None
def hours(tk):
    for i,k in enumerate(tk):
        if k.lower().startswith('öffnungszeiten'):
            nxt=' '.join(tk[i:i+3]).lower()
            if re.search(r'24 stunden|00[:.]00\s*-\s*24[:.]00|täglich 24',nxt):return None
            w=window(nxt)
            if w and not (w[0]==0 and w[1]==24):return w
    return None
def section(tk,start,ends):
    i=next((j for j,k in enumerate(tk) if re.match(start,k,re.I)),None)
    if i is None:return []
    out=[]
    for k in tk[i+1:]:
        if re.match(ends,k,re.I):break
        out.append(k)
    return out

res={}
def basel():
    idx=get('https://www.parkleitsystem-basel.ch/').decode('utf-8','replace')
    for slug in sorted(set(re.findall(r'href="parkhaus/([a-z0-9-]+)"',idx))):
        try:
            tk=toks(get(f'https://www.parkleitsystem-basel.ch/parkhaus/{slug}.html'))
            sec=section(tk,r'^Tarife',r'^(Website|zum Routenplaner)')
            m=re.search(r'alle\s*(\d+)\s*Minuten',' '.join(sec));tar,alt,raw=build(sec,int(m.group(1)) if m else None)
            res['bs:baselparkhaus'+slug]={'tar':tar,'alt':alt,'h':height(tk),'hrs':hours(tk),'raw':['Tarif']+raw if raw else None}
        except Exception as e:print('Basel',slug,repr(e)[:120])
def bern():
    s=get('https://www.parking-bern.ch/d/index.php')
    page=s.decode('utf-8','replace')
    for code in re.findall(r"new Parking\('p\d+',\s*[\d.]+,\s*[\d.]+,\s*'[^']*',\s*'[^']*',\s*'([^']*)'",page):
        i=page.find(f'id="parking_{code}"')
        if i<0:continue
        j=page.find('id="parking_',i+10);tk=toks(page[i:j if j>0 else None].encode())
        sec=section(tk,r'^Tarife$',r'^(Preisberechnung|Einfahrt:)')
        tar,alt,_=build(sec)
        # Bern: Preis-Spalten (normal, S-Kompakt, XXL), nur die erste gilt für normale Autos; Zeilen fürs Aushang-Bild zusammensetzen
        raw=[];grund=None;unit=None;i=0
        while i<len(sec):
            k=sec[i];low=k.lower()
            m=re.match(r'^inkl\.?\s*erste\s*(\d+)\s*min',low)
            if m:grund=int(m.group(1));i+=1;continue
            m=re.match(r'^pro\s*(\d+)\s*min\.?$',low)
            if m:unit=int(m.group(1));i+=1;continue
            if window(k):
                nums=[];j=i+1
                while j<len(sec) and (re.match(r'^[\d.]+$',sec[j]) or re.match(r'^pro\s*\d+\s*min',sec[j].lower())):
                    mm=re.match(r'^pro\s*(\d+)\s*min',sec[j].lower())
                    if mm:unit=int(mm.group(1))
                    else:nums.append(sec[j])
                    j+=1
                if grund and len(nums)>=2:raw.append(f'{k} · CHF {nums[0]} für die ersten {grund} Min., danach CHF {nums[1]} pro {unit} Min.')
                elif nums:raw.append(f'{k} · CHF {nums[0]} pro {unit} Min.')
                else:raw.append(k)
                i=j;continue
            if re.match(r'^(maximum|tagesmaximum)',low) and i+1<len(sec) and re.match(r'^[\d.]+$',sec[i+1]):
                raw.append(f'{k} · CHF {sec[i+1]}');i+=1
                while i+1<len(sec) and re.match(r'^[\d.]+$',sec[i+1]):i+=1
                i+=1;continue
            if re.match(r'^(grundtaxe|preis)$',low) or re.match(r'^[\d.]+$',k):i+=1;continue
            raw.append(k.rstrip(':')+(':' if days_of(k) else ''));i+=1
        res['be:'+code.lower().replace('+','')]={'tar':tar,'alt':alt,'h':height(tk),'hrs':hours(tk),'raw':['Tarif']+raw if raw else None}
def stgallen():
    idx=get('https://www.pls-sg.ch/parkraeume').decode('utf-8','replace')
    for path in sorted(set(re.findall(r'href="(/parkraeume/(?:parking/)?[a-z0-9-]+)"',idx))):
        if '/quartier/' in path or path=='/parkraeume':continue
        try:
            tk=toks(get('https://www.pls-sg.ch'+path))
            hdr=next((k for k in tk if re.match(r'^\d+\s+\S',k)),None)
            if not hdr:continue
            pid=re.match(r'^(\d+)',hdr).group(1)
            sec=section(tk,r'^Preise$',r'^(Zahlungsmittel|Verwaltung)')
            tar,alt,raw=build(sec)
            res['sg:'+pid]={'tar':tar,'alt':alt,'h':height(tk),'hrs':hours(tk),'raw':['Tarif']+raw if raw else None}
        except Exception as e:print('St. Gallen',path,repr(e)[:120])
for fn in (basel,bern,stgallen):
    try:fn()
    except Exception as e:print('fehlt',fn.__name__,repr(e)[:200])
prev={}
try:prev=json.load(open(os.path.join(OUT,'tar_ch.json')))
except Exception:pass
fresh=len(res)
for k,v in prev.items():res.setdefault(k,v)
if fresh:res['_at']=datetime.datetime.now().astimezone().isoformat(timespec='minutes')
json.dump(res,open(os.path.join(OUT,'tar_ch.json'),'w'),ensure_ascii=False,separators=(',',':'))
print(len(res)-1,'Tarife,',sum(1 for k,v in res.items() if k!='_at' and v.get('tar')),'mit Preis')
