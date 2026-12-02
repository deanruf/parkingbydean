"""Gemeinsame Funktionen für die Seiten des Parkleitsystems (Build und nächtlicher Abgleich)."""
import re,html,hashlib,urllib.request
UA={'User-Agent':'parkbydean-bot/1.0 (+https://parkbydean.ch)'}
def get(url,timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=timeout) as r:return r.read()
def clean(raw:bytes)->str:
    t=raw.decode('latin-1')
    t=re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->','',t,flags=re.S)
    t=html.unescape(re.sub(r'<[^>]+>','|',t));return re.sub(r'[|\s]*\|[|\s]*',' | ',t)
def segment(txt):
    m=re.search(r'Angebot:(.*?)(?=\|\s*Besonderes|\|\s*Öffnungszeiten|\|\s*Betreiber)',txt,re.S)
    return [re.sub(r'\s+',' ',x).strip() for x in (m.group(1) if m else '').split('|') if x.strip()]
def digest(lines):return hashlib.sha1('\n'.join(lines).encode()).hexdigest()[:16]
def _dur(s):
    s=s.strip().lower()
    m=re.match(r'^(?:bis\s+)?(\d+)\s*min$',s)
    if m:return int(m.group(1))/60
    m=re.match(r'^(\d+)\s*std\s*(\d+)\s*min$',s)
    if m:return int(m.group(1))+int(m.group(2))/60
    m=re.match(r'^(\d+(?:\.\d+)?)\.?\s*(?:std\.?|stunden?)$',s)
    if m:return float(m.group(1))
    return None
def parse_tariff(txt):
    """Normaltarif als {steps,incr,cap}; None wenn nichts erkennbar."""
    sec=re.search(r'(?:Normal-Tarife?[^|]*|Tarife[^|]*):?\s*\|(.*?)(?=Nacht|Sonn-|Verlorenes|Parkabonnement|Gross-|Park-Gutschrift|Nur Werktags|Tarif von 20|Besonderes|$)',txt,re.S)
    if not sec:return None
    toks=[x.strip() for x in sec.group(1).split('|') if x.strip()];steps=[];incr=None;cap=None;i=0
    while i<len(toks):
        k=toks[i];m=re.match(r'^(.*?)\s*/\s*CHF\s*([\d.]+)$',k)
        if m and _dur(m.group(1)) is not None:steps.append([_dur(m.group(1)),float(m.group(2))]);i+=1;continue
        if _dur(k) is not None and i+1<len(toks):
            m=re.match(r'^CHF\s*([\d.]+)$',toks[i+1])
            if m:steps.append([_dur(k),float(m.group(1))]);i+=2;continue
        m=re.match(r'^Jede weitere\s*(1/2|[\d.]+)?\s*(Stunde|Std\.?|Min\.?)\w*:?\s*\+?\s*CHF\s*([\d.]+)',k)
        if m:
            n=m.group(1);h=0.5 if n=='1/2' else float(n) if n else 1.0
            if m.group(2).startswith('Min'):h/=60
            incr=[h,float(m.group(3))];i+=1;continue
        m=re.search(r'(?:Tagespauschale|bis 24 Std\.?|24Std)\s*\|?\s*CHF\s*([\d.]+)',k+(' | '+toks[i+1] if i+1<len(toks) else ''))
        if m:cap=float(m.group(1));i+=1;continue
        i+=1
    d24=re.findall(r'24 Std\. / CHF ([\d.]+)',sec.group(1))
    if d24:cap=float(d24[0])
    steps=sorted(s for s in steps if s[0]<24)
    if not steps and not incr:return None
    return {'steps':steps,'incr':incr,'cap':cap}
