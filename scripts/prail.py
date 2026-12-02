"""P+Rail und weitere Bahnhof-Parkplätze der Schweiz (SBB-Datensatz «Bike and Car Parking», täglich)."""
import json,re,os,sys,datetime
sys.path.insert(0,os.path.dirname(__file__));from plsparse import get
OUT=sys.argv[1] if len(sys.argv)>1 else 'out';os.makedirs(OUT,exist_ok=True)
src=sys.argv[2] if len(sys.argv)>2 else None
if src:raw=open(src,'rb').read()
else:
    page=get('https://data.opentransportdata.swiss/dataset/bike-and-car-parking').decode('utf-8','replace')
    url=re.search(r'href="(https://data\.opentransportdata\.swiss/dataset/[^"]+/download/bike-and-car-parking\.json)"',page).group(1)
    raw=get(url,timeout=120)
D=['MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY','SUNDAY']
out=[]
for f in json.loads(raw)['features']:
    p=f['properties']
    if p.get('parkingFacilityCategory')!='CAR' or p.get('publicAccess') is False:continue
    if re.search(r'SBB-intern|Kiss\s*\+?\s*(Rail|Ride)',p.get('displayName') or '',re.I):continue
    try:lng,lat=f['geometry']['geometries'][0]['coordinates'][:2]
    except Exception:continue
    if not(5.9<lng<10.6 and 45.8<lat<47.9):continue
    cap=next((c.get('total') for c in p.get('capacities') or [] if c.get('categoryType')=='STANDARD'),None)
    if not cap:continue
    pm=p.get('pricingModel') or {}
    pr={'s':[[s['startingFrom'],s['price']] for s in pm.get('priceSegments') or []],'i':pm.get('viableIncrement') or 60,'mn':pm.get('minimumDuration'),'mx':pm.get('maximumDuration'),'d':pm.get('maximumDayPrice')} if pm.get('priceSegments') else None
    fc=None
    if p.get('predictedForecastedOccupancy'):
        fc=[[None]*24 for _ in range(7)]
        for day in p['predictedForecastedOccupancy']:
            if day.get('dayOfWeek') not in D:continue
            for h in day.get('hourlyOccupancyPrediction') or []:
                try:fc[D.index(day['dayOfWeek'])][int(h['localTime'][:2])]=round(h['occupancyRate']*100)
                except Exception:pass
    a=p.get('address') or {}
    ot=p.get('operationTime') or {}
    if fc:fc=['.'.join('' if v is None else str(v) for v in day).rstrip('.') for day in fc]
    out.append({'id':'pr:'+f['id'][:8],'u':f['id'],'n':p.get('displayName'),'op':p.get('operator'),'t':p.get('parkingFacilityType'),'a':', '.join(x for x in [a.get('addressLine'),((a.get('postalCode') or '')+' '+(a.get('city') or '')).strip()] if x),
      'lat':round(lat,6),'lng':round(lng,6),'cap':cap,'pr':pr,'lv':p.get('currentEstimatedOccupancyLevel'),'fc':fc,
'hrs':None if ot.get('operatingFrom')==ot.get('operatingTo') else [ot.get('operatingFrom','')[:5],ot.get('operatingTo','')[:5]]})
json.dump({'at':datetime.date.today().isoformat(),'p':out},open(os.path.join(OUT,'prail.json'),'w'),ensure_ascii=False,separators=(',',':'))
# Kacheln à 0.5°, damit die App nur lädt, was sie gerade braucht (prail.json bleibt für ältere App-Versionen)
import math,shutil
TD=os.path.join(OUT,'prail_t');shutil.rmtree(TD,ignore_errors=True);os.makedirs(TD)
tiles={}
for x in out:
    k=f"{math.floor(x['lat']*2)/2:.1f}_{math.floor(x['lng']*2)/2:.1f}";tiles.setdefault(k,[]).append(x)
for k,v in tiles.items():json.dump({'at':datetime.date.today().isoformat(),'p':v},open(os.path.join(TD,k+'.json'),'w'),ensure_ascii=False,separators=(',',':'))
json.dump({'at':datetime.date.today().isoformat(),'t':{k:len(v) for k,v in tiles.items()}},open(os.path.join(OUT,'prail_idx.json'),'w'),separators=(',',':'))
print('P+Rail',len(out),sum(1 for x in out if x['fc']),'Kacheln',len(tiles))
