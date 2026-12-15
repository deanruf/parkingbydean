// Sammeln der freien Plätze direkt auf dem Server (alle 15 Min.), unabhängig vom Zeitplan von GitHub.
// Entspricht scripts/cities.py und scripts/collect.py. Reine Funktionen, damit sie sich mit Node gegen die echten Quellen prüfen lassen.

// Zürich: Name bei ParkenDD → Kennung im Parkleitsystem
export const ZH = {"Accu": "accu", "Albisriederplatz": "albisriederplatz", "Bleicherweg": "bleicherweg", "Center Eleven": "center_11", "City Parking": "cp", "Cityport": "cityport", "Crowne Plaza": "crowne_plaza", "Dorflinde": "dorflinde", "Feldegg": "feldegg", "Globus": "globus", "Hafen Enge": "hafen_enge", "Hardau II": "hardau", "Hauptbahnhof": "hb", "Helvetiaplatz": "helvetia", "Hohe Promenade": "promenade", "Jelmoli": "jelmoli", "Jungholz": "jungholz", "Max-Bill-Platz": "max_bill_platz", "Messe Zürich AG": "messe", "Nordhaus": "nordhaus", "Octavo": "octavo", "Opéra": "opera", "P West": "p_west", "Park Hyatt": "park_hyatt", "Parkside": "parkside", "Pfingstweid": "pfingstweid", "Stampfenbach": "stampfenbach", "Talgarten": "talgarten", "USZ Nord": "unispital_nord", "Uni Irchel": "uni_irchel", "Urania": "urania", "Utoquai": "utoquai", "Züri 11 Shopping": "zueri11", "Zürichhorn": "zuerichhorn", "Theater 11": "theater_11", "USZ Süd": "unispital_sued", "Puls 5 Parkgarage": "puls5"};
const PLS = 'https://www.pls-zh.ch/plsFeed/rss', PDD = 'https://api.parkendd.de/Zuerich';
const UA = { 'User-Agent': 'parkbydean-bot/1.0 (+https://parkbydean.ch)' };
export async function get(url, ms = 7000) {
  const r = await fetch(url, { headers: UA, signal: AbortSignal.timeout(ms) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r;
}

// ---------- Zeit (Europe/Zurich) ----------
const TZ = 'Europe/Zurich';
const WD = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };
const fmt = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short', hourCycle: 'h23' });
const zp = (t) => Object.fromEntries(fmt.formatToParts(new Date(t)).filter((x) => x.type !== 'literal').map((x) => [x.type, x.value]));
export function iso(t) {                                  // 2026-12-15T10:19+01:00
  const p = zp(t), off = Math.round((Date.UTC(+p.year, p.month - 1, +p.day, +p.hour, +p.minute) - Math.floor(t / 60000) * 60000) / 60000), a = Math.abs(off);
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}${off < 0 ? '-' : '+'}${String((a / 60) | 0).padStart(2, '0')}:${String(a % 60).padStart(2, '0')}`;
}
export function slotOf(t) { const p = zp(t); return WD[p.weekday] * 48 + +p.hour * 2 + (+p.minute >= 30 ? 1 : 0) }   // Wochentag × halbe Stunde
function zLocal(y, mo, d, h, mi) {                         // Ortszeit Zürich → Zeitpunkt
  const want = Date.UTC(y, mo - 1, d, h, mi); let g = want;
  for (let i = 0; i < 3; i++) { const p = zp(g); g += want - Date.UTC(+p.year, p.month - 1, +p.day, +p.hour, +p.minute) }
  return g;
}

// ---------- Zürich: Parkleitsystem, sonst ParkenDD ----------
export function parsePls(x) {
  const out = {};
  for (const m of x.matchAll(/<link>(.*?)<\/link>\s*<description>(.*?)<\/description>\s*<pubDate>(.*?)<\/pubDate>/gs)) {
    const pid = (m[1].match(/pid=([\w-]+)/) || [])[1], d = m[2].match(/^\s*(\S+)\s*\/\s*(\S+)/);
    if (!pid || !d) continue;
    out[pid] = { s: d[1], f: d[1] === 'open' && /^\d+$/.test(d[2]) ? +d[2] : null, ts: Date.parse(m[3].trim()) || null };
  }
  return out;
}
export function parsePdd(d) {
  const out = {}, ts = Date.parse(d.last_updated + 'Z') || null;
  for (const l of d.lots || []) { const id = ZH[l.name]; if (id) out[id] = { s: l.state, f: l.state === 'open' && Number.isFinite(l.free) ? l.free : null, ts } }
  return out;
}
let plsDown = 0;                                           // antwortet das Parkleitsystem nicht, eine halbe Stunde direkt die Ersatzquelle nehmen
export async function zurich(g = get) {
  if (Date.now() > plsDown) {
    try { const o = parsePls(await (await g(PLS, 6000)).text()); if (Object.keys(o).length) return { lots: o, via: 'pls' } } catch (e) { }
    plsDown = Date.now() + 30 * 60e3;
  }
  const o = parsePdd(await (await g(PDD, 7000)).json());
  if (!Object.keys(o).length) throw new Error('Zürich: keine Daten');
  return { lots: o, via: 'parkendd' };
}

// ---------- weitere Städte ----------
const dur = (s) => { const m = s.toLowerCase().trim().match(/^(\d+(?:[.,]\d+)?)\s*(h|std|min)/); if (!m) return null; const v = parseFloat(m[1].replace(',', '.')); return m[2] === 'min' ? v / 60 : v };
const untag = (s) => String(s || '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;|&#160;/g, ' ').replace(/&amp;/g, '&');
async function zug(g) {
  const d = await (await g('https://www.pls-zug.ch/?json=true')).json(), out = [];
  for (const x of d.content) {
    const steps = []; let incr = null, cap = null;
    for (const row of x.prices || []) {
      const lab = String(row[1] || '').trim(), p = parseFloat(String(row[2] || '').trim().replace(/'/g, ''));
      if (!Number.isFinite(p) || !/^-?\d+(\.\d+)?$/.test(String(row[2] || '').trim().replace(/'/g, ''))) continue;
      if (lab.toLowerCase().includes('weitere')) incr = [1.0, p];
      else if (lab.includes('24') && (lab.includes('chst') || lab.includes('Tages'))) cap = p;
      else if (dur(lab) != null) steps.push([dur(lab), p]);
    }
    const h = untag(x.additional).match(/(\d[.,]\d{2})\s*m/), st = String(x.state || '').toLowerCase().startsWith('offen') ? 'open' : 'closed';
    out.push({ id: 'zg:' + x.id, n: x.name, a: (x.address || '') + ', ' + (x.plz || '') + ' ' + (x.city || 'Zug'), lat: x.latitude, lng: x.longitude,
      f: st === 'open' ? x.free ?? null : null, s: st, ts: x.last_modified ? iso(x.last_modified * 1000) : null,
      tar: steps.length ? { steps: steps.sort((a, b) => a[0] - b[0] || a[1] - b[1]), incr, cap } : null, h: h ? parseFloat(h[1].replace(',', '.')) : null });
  }
  return out;
}
async function bern(g, memo) {
  if (!memo.pos || Date.now() - memo.at > 24 * 36e5) {     // Standorte ändern selten: einmal am Tag holen
    const page = await (await g('https://www.parking-bern.ch/d/index.php')).text(), pos = {};
    for (const m of page.matchAll(/new Parking\('p\d+',\s*([\d.]+),\s*([\d.]+),\s*'([^']*)',\s*'[^']*',\s*'([^']*)'/g)) pos[m[4]] = [parseFloat(m[1]), parseFloat(m[2]), m[3]];
    if (Object.keys(pos).length) { memo.pos = pos; memo.at = Date.now() }
  }
  const pos = memo.pos || {}, x = await (await g('https://www.parking-bern.ch/parkdata.xml')).text();
  const u = x.match(/updated="(\d{2})\.(\d{2})\.(\d{4}) (\d{2}):(\d{2}):\d{2}"/), ts = u ? iso(zLocal(+u[3], +u[2], +u[1], +u[4], +u[5])) : null;
  const out = [], alias = { 'P+R': 'PnR' };
  for (const m of x.matchAll(/<parking name="([^"]+)" state="(\d)" spacecount="(-?\d+)" spacefree="(-?\d+)"/g)) {
    const code = alias[m[1]] || m[1]; if (!pos[code]) continue;
    const [lat, lng, n] = pos[code];
    out.push({ id: 'be:' + code.toLowerCase().replace(/\+/g, ''), n: n + (/park|ride/i.test(n) ? '' : ' Parking'), a: 'Bern', lat, lng, t: +m[3] > 0 ? +m[3] : null,
      f: m[2] === '1' ? +m[4] : null, s: m[2] === '1' ? 'open' : 'closed', ts });
  }
  return out;
}
const ods = async (g, base, ds) => (await (await g(`${base}/api/explore/v2.1/catalog/datasets/${ds}/records?limit=100`)).json()).results;
async function stgallen(g) {
  return (await ods(g, 'https://daten.stadt.sg.ch', 'freie-parkplatze-in-der-stadt-stgallen-pls')).map((r) => {
    const st = r.ph_status_code === 1 ? 'open' : 'closed';
    return { id: 'sg:' + r.ph_id, n: r.ph_name.replace('Parkhaus ', ''), a: 'St. Gallen', lat: r.koordinaten.lat, lng: r.koordinaten.lon, t: r.anzahl_parkplatze ?? null,
      f: st === 'open' ? r.frei ?? null : null, s: st, ts: r.letzte_aktualisierung ?? null };
  });
}
async function basel(g) {
  return (await ods(g, 'https://data.bs.ch', '100088')).map((r) => {
    const p = r.geo_point_2d || {}, st = String(r.status || '').toLowerCase(), open = ['open', 'offen', ''].includes(st);
    return { id: 'bs:' + (r.id || r.name), n: String(r.name || '').replace(/^Parkhaus\s+/, ''), a: (r.address || '') + ', Basel', lat: p.lat, lng: p.lon,
      t: r.total ?? null, f: open ? r.free ?? null : null, s: open ? 'open' : 'closed', ts: r.published ?? null };
  }).filter((x) => x.lat);
}
async function genf(g) {
  const d = await (await g('https://vector.sitg.ge.ch/arcgis/rest/services/Hosted/Parkings_LAST/FeatureServer/0/query?where=1%3D1&outFields=id,nom,capacite,placedisponible,date,etat&outSR=4326&f=json')).json(), out = [];
  for (const f of d.features || []) {
    const a = f.attributes, p = f.geometry || {};
    if (a.id == null || a.id === -1 || !a.capacite || p.x == null) continue;
    const st = a.etat === 1 ? 'open' : 'closed';
    out.push({ id: 'ge:' + a.id, n: a.nom, a: 'Genève', lat: Math.round(p.y * 1e6) / 1e6, lng: Math.round(p.x * 1e6) / 1e6, t: a.capacite,
      f: st === 'open' && a.placedisponible != null ? Math.min(a.placedisponible, a.capacite) : null, s: st, ts: a.date ? iso(a.date) : null });
  }
  return out;
}
async function luzern(g, memo) {
  if (!memo.pos || Date.now() - memo.at > 24 * 36e5) {
    const cfg = await (await g('https://www.pls-luzern.ch/themes/New_pls-luzern/js/parkingConfig.js')).text(), pos = {};
    for (const m of cfg.matchAll(/\b([A-Z]{2,3}\d{0,2}):\s*\{([^}]*)\}/g)) {
      const o = Object.fromEntries([...m[2].matchAll(/(description|lat|lng|url):\s*'([^']*)'/g)].map((x) => [x[1], x[2]]));
      if (o.lat && o.lng) pos[m[1]] = o;
    }
    if (Object.keys(pos).length) { memo.pos = pos; memo.at = Date.now() }
  }
  const pos = memo.pos || {}, d = (await (await g('https://info.pls-luzern.ch/TeqParkingWS/GetFreeParks')).json()).data.parkings, out = [];
  for (const [code, x] of Object.entries(d)) {
    const p = pos[code]; if (!p || !x.capacity) continue;
    const st = x.opened && !x.maintenance ? 'open' : 'closed', u = String(p.url || '');
    out.push({ id: 'lu:' + code.toLowerCase(), n: p.description || x.description, a: 'Luzern', lat: parseFloat(p.lat), lng: parseFloat(p.lng), t: x.capacity,
      f: st === 'open' ? x.vacancy ?? null : null, s: st, ts: x.datestamp ?? null, ...(u.startsWith('https://') && !u.includes('parkopedia') ? { u } : {}) });   // nur Seiten der Betreiber
  }
  return out;
}
export const CITIES = { basel: ['Basel', basel], genf: ['Genève', genf], luzern: ['Luzern', luzern], bern: ['Bern', bern], stgallen: ['St. Gallen', stgallen], zug: ['Zug', zug] };
export async function city(key, memo = {}, g = get) {
  const [, fn] = CITIES[key];
  const t0 = Date.now();
  try { return await fn(g, memo) } catch (e) {
    if (Date.now() - t0 > 6000) throw e;                     // Quelle hängt: nicht nochmals warten, der nächste Lauf kommt in 15 Min.
    await new Promise((r) => setTimeout(r, 1500)); return await fn(g, memo);   // sonst ein zweiter Versuch
  }
}
export function addTar(lots, tarch) {                      // Tarife, Höhe, Öffnungszeiten aus dem nächtlichen Abgleich (scripts/tarch.py)
  for (const l of lots) {
    const t = tarch && tarch[l.id]; if (!t) continue;
    for (const k of ['tar', 'alt', 'hrs', 'raw']) if (t[k] && !l[k]) l[k] = t[k];
    if (t.h && !l.h) l.h = t.h;
  }
  return lots;
}

// ---------- Statistik je Wochentag und halbe Stunde: [Mittel frei, Anzahl, Anteil «fast voll»] ----------
const r1 = (x) => Math.round(x * 10) / 10, r3 = (x) => Math.round(x * 1000) / 1000;
export function bump(G, E, slot, free) {                   // G: Slots eines Parkhauses, E: [mittlere Abweichung der Prognose, Anzahl]
  const v = G[slot] || [free, 0, 0], k = Math.min(v[1] + 1, 12);
  if (v[1] >= 4) { const ke = Math.min(E[1] + 1, 200); E[0] = r1(E[0] + (Math.abs(free - v[0]) - E[0]) / ke); E[1]++ }
  G[slot] = [r1(v[0] + (free - v[0]) / k), v[1] + 1, r3(v[2] + ((free <= 5 ? 1 : 0) - v[2]) / k)];
}
