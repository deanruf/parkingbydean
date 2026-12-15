// Prüft die Sammelfunktionen des Servers (worker/src/collect.js) gegen die echten Quellen
// und vergleicht sie mit dem Ergebnis von scripts/cities.py (aufrufen mit dem Ordner, in dem live_ch.json liegt).
import fs from 'fs';
import { CITIES, city, zurich, parsePdd, ZH, get } from '../worker/src/collect.js';
const dir = process.argv[2] || 'out';
let py = {};
try { py = JSON.parse(fs.readFileSync(dir + '/live_ch.json', 'utf8')).c || {} } catch (e) { console.log('kein live_ch.json von Python:', String(e)) }
let bad = 0;
for (const key of Object.keys(CITIES)) {
  const t0 = Date.now();
  try {
    const L = await city(key, {}), P = (py[key] || {}).lots || [], pm = Object.fromEntries(P.map((l) => [l.id, l]));
    const ids = L.map((l) => l.id), miss = P.filter((l) => !ids.includes(l.id)).map((l) => l.id), extra = ids.filter((i) => !pm[i]);
    const diff = [];
    for (const l of L) { const p = pm[l.id]; if (!p) continue;
      for (const k of ['n', 'a', 'lat', 'lng', 't', 's', 'u', 'h']) if (JSON.stringify(l[k] ?? null) !== JSON.stringify(p[k] ?? null)) diff.push(`${l.id}.${k}: js=${JSON.stringify(l[k])} py=${JSON.stringify(p[k])}`);
      if (l.f != null && p.f != null && Math.abs(l.f - p.f) > Math.max(15, (l.t || 100) * 0.1)) diff.push(`${l.id}.f: js=${l.f} py=${p.f}`);
      if ((l.f == null) !== (p.f == null)) diff.push(`${l.id}.f: js=${l.f} py=${p.f}`);
      if (key === 'zug' && JSON.stringify(l.tar) !== JSON.stringify(p.tar)) diff.push(`${l.id}.tar: js=${JSON.stringify(l.tar)} py=${JSON.stringify(p.tar)}`);
      if (l.ts && p.ts && Math.abs(Date.parse(l.ts) - Date.parse(p.ts)) > 20 * 60e3) diff.push(`${l.id}.ts: js=${l.ts} py=${p.ts}`); }
    if (miss.length || extra.length || diff.length) bad++;
    console.log(`## ${key}: ${L.length} Parkhäuser (Python ${P.length}) · ${Date.now() - t0} ms · fehlen ${JSON.stringify(miss)} · zusätzlich ${JSON.stringify(extra)} · Abweichungen ${diff.length}`);
    for (const d of diff.slice(0, 12)) console.log('   ' + d);
    console.log('   Beispiel:', JSON.stringify(L[0]).slice(0, 300));
  } catch (e) { bad++; console.log(`## ${key}: FEHLER ${String(e)} · ${Date.now() - t0} ms`) }
}
try { const z = await zurich(); console.log(`## zürich: ${Object.keys(z.lots).length} Parkhäuser über ${z.via} · mit Zahl ${Object.values(z.lots).filter((l) => l.f != null).length}`) } catch (e) { bad++; console.log('## zürich: FEHLER', String(e)) }
try { const d = await (await get('https://api.parkendd.de/Zuerich')).json(), names = (d.lots || []).map((l) => l.name);
  console.log(`## ParkenDD: ${names.length} Einträge · Stand ${d.last_updated} UTC · ohne Zuordnung ${JSON.stringify(names.filter((n) => !ZH[n]))} · in der App ohne ParkenDD ${JSON.stringify(Object.keys(ZH).filter((n) => !names.includes(n)))} · zugeordnet ${Object.keys(parsePdd(d)).length}`) } catch (e) { bad++; console.log('## ParkenDD: FEHLER', String(e)) }
console.log(bad ? `\n${bad} Quelle(n) mit Abweichung` : '\nAlles stimmt überein');
