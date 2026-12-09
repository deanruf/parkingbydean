// Parking by Dean: Erinnerung vor Ablauf der Parkzeit per Web Push.
// Pro Gerät ein Durable Object mit Wecker (alarm): 10 Minuten vorher und beim Ablauf.
// Gespeichert werden nur die Push-Adresse des Geräts, die Ablaufzeit und die beiden Texte.

const ORIGINS = ['https://parkbydean.ch', 'https://www.parkbydean.ch', 'http://localhost:8765'];
const PUSH_HOSTS = /(^|\.)(push\.apple\.com|fcm\.googleapis\.com|googleapis\.com|push\.services\.mozilla\.com|notify\.windows\.com)$/;

const b64u = {
  enc: (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''),
  dec: (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0)),
};
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length } return o };
const te = new TextEncoder();

function cors(req, res) {
  const o = req.headers.get('Origin');
  const h = new Headers(res.headers);
  if (ORIGINS.includes(o)) { h.set('Access-Control-Allow-Origin', o); h.set('Vary', 'Origin') }
  h.set('Access-Control-Allow-Methods', 'GET,PUT,DELETE,OPTIONS');
  h.set('Access-Control-Allow-Headers', 'Content-Type');
  return new Response(res.body, { status: res.status, headers: h });
}
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { 'Content-Type': 'application/json' } });

// ---------- VAPID ----------
async function vapidKeys(env) {
  const jwk = JSON.parse(env.VAPID_JWK);
  const pub = cat(new Uint8Array([4]), b64u.dec(jwk.x), b64u.dec(jwk.y));
  const key = await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', d: jwk.d, x: jwk.x, y: jwk.y, ext: true }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  return { pub: b64u.enc(pub), key };
}
async function vapidHeader(env, endpoint) {
  const { pub, key } = await vapidKeys(env);
  const aud = new URL(endpoint).origin;
  const h = b64u.enc(te.encode(JSON.stringify({ typ: 'JWT', alg: 'ES256' })));
  const c = b64u.enc(te.encode(JSON.stringify({ aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: 'https://parkbydean.ch' })));
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, te.encode(h + '.' + c));
  return `vapid t=${h}.${c}.${b64u.enc(sig)}, k=${pub}`;
}

// ---------- Verschlüsselung nach RFC 8291 (aes128gcm) ----------
async function hkdf(salt, ikm, info, len) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info }, k, len * 8));
}
async function encrypt(sub, payload) {
  const uaPub = b64u.dec(sub.keys.p256dh), auth = b64u.dec(sub.keys.auth);
  const as = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', as.publicKey));
  const uaKey = await crypto.subtle.importKey('raw', uaPub, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, as.privateKey, 256));
  const ikm = await hkdf(auth, secret, cat(te.encode('WebPush: info\0'), uaPub, asPub), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, te.encode('Content-Encoding: aes128gcm\0'), 16);
  const nonce = await hkdf(salt, ikm, te.encode('Content-Encoding: nonce\0'), 12);
  const key = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, key, cat(te.encode(payload), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]); // 4096
  return cat(salt, rs, new Uint8Array([asPub.length]), asPub, ct);
}
async function sendPush(env, sub, msg) {
  const body = await encrypt(sub, JSON.stringify(msg));
  return fetch(sub.endpoint, {
    method: 'POST', body,
    headers: { Authorization: await vapidHeader(env, sub.endpoint), 'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream', TTL: '900', Urgency: 'high' },
  });
}

// ---------- Erinnerung pro Gerät ----------
export class Reminder {
  constructor(state, env) { this.state = state; this.env = env }
  async fetch(req) {
    if (req.method === 'DELETE') { await this.state.storage.deleteAlarm(); await this.state.storage.deleteAll(); return json({ ok: true }) }
    const r = await req.json();
    await this.state.storage.put('r', { ...r, sent: [] });
    await this.plan(r, []);
    return json({ ok: true });
  }
  async plan(r, sent) {
    const now = Date.now();
    const next = r.at.map((x, i) => [x.t, i]).filter(([t, i]) => !sent.includes(i) && t > now - 60e3).sort((a, b) => a[0] - b[0])[0];
    if (next) await this.state.storage.setAlarm(Math.max(next[0], now + 1000));
    else await this.state.storage.deleteAll();
  }
  async alarm() {
    const r = await this.state.storage.get('r');
    if (!r) return;
    const now = Date.now(), sent = r.sent || [];
    for (let i = 0; i < r.at.length; i++) {
      const x = r.at[i];
      if (sent.includes(i) || x.t > now + 30e3) continue;
      sent.push(i);
      if (now - x.t > 15 * 60e3) continue; // zu spät, nicht mehr schicken
      const res = await sendPush(this.env, r.sub, { title: x.title, body: x.body, tag: 'pz-car', url: './?wo=1' });
      if (res.status === 404 || res.status === 410) { await this.state.storage.deleteAll(); return }
    }
    await this.state.storage.put('r', { ...r, sent });
    await this.plan(r, sent);
  }
}


// ---------- Plan B: Parkhaus beobachten, bis man ankommt ----------
const RAW_LIVE = 'https://raw.githubusercontent.com/deanruf/parkingbydean/data/live_ch.json';
async function liveData(src) {
  const out = {};
  if (src === 'zh') {
    const x = await (await fetch('https://www.pls-zh.ch/plsFeed/rss', { headers: { 'User-Agent': 'parkbydean-push' } })).text();
    for (const m of x.matchAll(/<link>[^<]*pid=([\w-]+)[^<]*<\/link>\s*<description>\s*([^\s<\/]+)\s*\/\s*([^\s<]+)/g))
      out[m[1]] = { s: m[2], f: /^\d+$/.test(m[3]) && m[2] === 'open' ? +m[3] : null };
  } else {
    const d = await (await fetch(RAW_LIVE + '?t=' + Date.now(), { cf: { cacheTtl: 60 } })).json();
    for (const c of Object.values(d.c || {})) for (const l of c.lots || []) out[l.id] = { s: l.s || 'open', f: l.f ?? null };
  }
  return out;
}
const fill = (t, o) => String(t || '').replace(/\{(\w+)\}/g, (_, k) => (o[k] ?? ''));
export class Watcher {
  constructor(state, env) { this.state = state; this.env = env }
  async fetch(req) {
    if (req.method === 'DELETE') { await this.state.storage.deleteAlarm(); await this.state.storage.deleteAll(); return json({ ok: true }) }
    const r = await req.json();
    await this.state.storage.put('w', r);
    await this.state.storage.setAlarm(Date.now() + 90e3);
    return json({ ok: true });
  }
  async alarm() {
    const r = await this.state.storage.get('w');
    if (!r) return;
    if (Date.now() > r.until) { await this.state.storage.deleteAll(); return }
    let d = null;
    try { d = await liveData(r.w.src) } catch (e) { }
    const t = d && d[r.w.id];
    if (t && (t.s !== 'open' || (t.f != null && t.f <= r.w.min))) {
      const alt = (r.w.alts || []).map((a) => ({ ...a, f: d[a.id] && d[a.id].s === 'open' ? d[a.id].f : null })).find((a) => a.f != null && a.f >= Math.max(10, r.w.min * 2));
      const o = { n: r.w.n, f: t.f ?? 0, a: alt && alt.n, ad: alt && alt.d, af: alt && alt.f };
      const title = fill(t.s !== 'open' || !t.f ? r.tpl.full : r.tpl.title, o);
      const body = fill(alt ? r.tpl.body : r.tpl.bodyNoAlt, o);
      const res = await sendPush(this.env, r.sub, { title, body, tag: 'pz-planb' });
      await this.state.storage.deleteAll();
      return;
    }
    await this.state.storage.setAlarm(Date.now() + 120e3);
  }
}

// ---------- Feste Termine: vor dem Termin das beste Parkhaus melden ----------
const TZ = 'Europe/Zurich';
const zParts = (t) => Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(t)).filter((x) => x.type !== 'literal').map((x) => [x.type, +x.value]));
function zUtc(y, mo, d, h, mi) {            // Ortszeit Zürich → Zeitpunkt (Sommer-/Winterzeit beachtet)
  const want = Date.UTC(y, mo - 1, d, h, mi); let g = want;
  for (let i = 0; i < 3; i++) { const p = zParts(g); g += want - Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) }
  return g;
}
function nextStart(it, from, skip) {  // nächster Termin, dessen Meldezeit nach «from» liegt
  const [h, mi] = it.hm.split(':').map(Number), p = zParts(from);
  for (let k = 0; k < 9; k++) {
    const dt = new Date(Date.UTC(p.year, p.month - 1, p.day + k));
    if (!it.days.includes(dt.getUTCDay())) continue;
    const t = zUtc(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate(), h, mi);
    if (t - it.lead * 60e3 > from && t !== skip) return t;
  }
  return null;
}
function pickGarage(c, live) {
  const xs = c.map((x) => ({ ...x, f: live[x.id] && live[x.id].s === 'open' ? live[x.id].f : null }));
  const ok = xs.filter((x) => x.f != null && x.f >= 15);
  if (ok.length) return { best: ok[0], alt: ok.find((x) => x !== ok[0] && x.f >= 2 * ok[0].f && x.d - ok[0].d <= 6) || null };
  const any = xs.filter((x) => x.f).sort((a, b) => b.f - a.f)[0];
  return { best: any || null, alt: null };
}
export class Termine {
  constructor(state, env) { this.state = state; this.env = env }
  async fetch(req) {
    if (req.method === 'DELETE') { await this.state.storage.deleteAlarm(); await this.state.storage.deleteAll(); return json({ ok: true }) }
    const r = await req.json(), old = (await this.state.storage.get('r')) || {};
    r.sent = old.sent || {};
    await this.state.storage.put('r', r);
    return json({ ok: true, next: await this.plan(r) });
  }
  async plan(r) {
    const now = Date.now(); let a = null;
    for (const it of r.list) { const t = nextStart(it, now, r.sent[it.id]); if (t != null) { const x = t - it.lead * 60e3; if (a == null || x < a) a = x } }
    if (a != null) await this.state.storage.setAlarm(Math.max(a, now + 1000)); else await this.state.storage.deleteAlarm();
    return a;
  }
  async alarm() {
    const r = await this.state.storage.get('r');
    if (!r) return;
    const now = Date.now(), cache = {};
    for (const it of r.list) {
      const t = nextStart(it, now - 15 * 60e3, r.sent[it.id]);
      if (t == null || t - it.lead * 60e3 > now + 60e3) continue;     // noch nicht dran
      r.sent[it.id] = t;
      if (now - (t - it.lead * 60e3) > 15 * 60e3) continue;           // zu spät, nicht mehr schicken
      const live = {};
      for (const src of [...new Set(it.c.map((x) => x.src))]) { try { cache[src] = cache[src] || await liveData(src) } catch (e) { cache[src] = {} } Object.assign(live, cache[src]) }
      const { best, alt } = pickGarage(it.c, live);
      const title = fill(r.tpl.title, { n: it.n, t: it.hm });
      const body = best ? fill(r.tpl.body, { g: best.n, f: best.f, d: best.d }) + (alt ? fill(r.tpl.alt, { a: alt.n, af: alt.f }) : '') : fill(r.tpl.none, { n: it.n });
      const res = await sendPush(this.env, r.sub, { title, body, tag: 'pz-tm-' + it.id, url: `./?ziel=${it.lat},${it.lng}&name=${encodeURIComponent(it.n)}` });
      if (res.status === 404 || res.status === 410) { await this.state.storage.deleteAll(); return }
    }
    await this.state.storage.put('r', r);
    await this.plan(r);
  }
}

// ---------- Schnittstelle für die App ----------
export default {
  // Alle 15 Min.: den Sammellauf auf GitHub anstossen. GitHub selbst startet ihn trotz Zeitplan nur etwa stündlich.
  async scheduled(event, env) {
    if (!env.GH_DISPATCH) return;                 // Schlüssel noch nicht hinterlegt
    const r = await fetch('https://api.github.com/repos/deanruf/parkingbydean/actions/workflows/data.yml/dispatches', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + env.GH_DISPATCH, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'parkbydean-push', 'Content-Type': 'application/json' },
      body: JSON.stringify({ ref: 'main', inputs: { quick: 'true' } }),
    });
    if (!r.ok) console.log('Sammellauf', r.status, (await r.text()).slice(0, 200));
  },
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return cors(req, new Response(null, { status: 204 }));
    const url = new URL(req.url);
    const res = await (async () => {
      if (url.pathname === '/key' && req.method === 'GET') return json({ key: (await vapidKeys(env)).pub });
      if (url.pathname === '/cron' && req.method === 'GET') return json({ on: !!env.GH_DISPATCH });   // stösst der Server den Sammellauf an?
      if (url.pathname === '/live' && req.method === 'GET') {          // Prüfhilfe: liest der Server die Daten?
        const d = await liveData(url.searchParams.get('src') === 'ch' ? 'ch' : 'zh');
        return json({ n: Object.keys(d).length, x: d[url.searchParams.get('id')] || null });
      }
      const w = url.pathname.match(/^\/w\/([A-Za-z0-9_-]{16,64})$/);
      if (w) {
        const stub = env.WATCHER.get(env.WATCHER.idFromName(w[1]));
        if (req.method === 'DELETE') return stub.fetch('https://do/', { method: 'DELETE' });
        if (req.method !== 'PUT') return json({ error: 'method' }, 405);
        const txt = await req.text();
        if (txt.length > 6000) return json({ error: 'zu gross' }, 413);
        let b; try { b = JSON.parse(txt) } catch { return json({ error: 'json' }, 400) }
        const s = b.sub, x = b.w || {};
        if (!s || typeof s.endpoint !== 'string' || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ error: 'sub' }, 400);
        let host; try { host = new URL(s.endpoint).hostname } catch { return json({ error: 'endpoint' }, 400) }
        if (!PUSH_HOSTS.test(host)) return json({ error: 'endpoint' }, 400);
        if (!/^[\w:+-]{1,40}$/.test(x.id || '') || !['zh', 'ch'].includes(x.src)) return json({ error: 'w' }, 400);
        const str = (v, n) => String(v || '').slice(0, n);
        const rec = {
          sub: { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth } },
          w: { id: x.id, src: x.src, n: str(x.n, 60), min: Math.max(1, Math.min(100, +x.min || 5)),
            alts: (Array.isArray(x.alts) ? x.alts : []).slice(0, 6).filter((a) => /^[\w:+-]{1,40}$/.test(a.id || '')).map((a) => ({ id: a.id, n: str(a.n, 60), d: Math.max(0, Math.min(99, +a.d || 0)) })) },
          until: Math.min(Date.now() + 3 * 36e5, +b.until || Date.now() + 36e5),
          tpl: { title: str(b.tpl && b.tpl.title, 80), full: str(b.tpl && b.tpl.full, 80), body: str(b.tpl && b.tpl.body, 200), bodyNoAlt: str(b.tpl && b.tpl.bodyNoAlt, 200) },
        };
        return stub.fetch('https://do/', { method: 'PUT', body: JSON.stringify(rec) });
      }
      const tm = url.pathname.match(/^\/t\/([A-Za-z0-9_-]{16,64})$/);
      if (tm) {
        const stub = env.TERMINE.get(env.TERMINE.idFromName(tm[1]));
        if (req.method === 'DELETE') return stub.fetch('https://do/', { method: 'DELETE' });
        if (req.method !== 'PUT') return json({ error: 'method' }, 405);
        const txt = await req.text();
        if (txt.length > 20000) return json({ error: 'zu gross' }, 413);
        let b; try { b = JSON.parse(txt) } catch { return json({ error: 'json' }, 400) }
        const s = b.sub;
        if (!s || typeof s.endpoint !== 'string' || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ error: 'sub' }, 400);
        let host; try { host = new URL(s.endpoint).hostname } catch { return json({ error: 'endpoint' }, 400) }
        if (!PUSH_HOSTS.test(host)) return json({ error: 'endpoint' }, 400);
        const str = (v, n) => String(v || '').slice(0, n);
        const list = (Array.isArray(b.list) ? b.list : []).slice(0, 10).map((x) => ({
          id: str(x.id, 16).replace(/[^a-z0-9]/g, ''), n: str(x.n, 40), lat: +x.lat, lng: +x.lng,
          days: [...new Set((Array.isArray(x.days) ? x.days : []).map(Number).filter((d) => d >= 0 && d <= 6))],
          hm: /^([01]\d|2[0-3]):[0-5]\d$/.test(x.hm) ? x.hm : '', lead: Math.max(10, Math.min(120, +x.lead || 30)),
          c: (Array.isArray(x.c) ? x.c : []).slice(0, 6).filter((a) => /^[\w:+-]{1,40}$/.test(a.id || '') && ['zh', 'ch'].includes(a.src)).map((a) => ({ id: a.id, src: a.src, n: str(a.n, 60), d: Math.max(0, Math.min(99, +a.d || 0)) })),
        })).filter((x) => x.id.length >= 4 && x.n && x.hm && x.days.length && x.c.length && x.lat > 45.8 && x.lat < 47.9 && x.lng > 5.9 && x.lng < 10.6);
        if (!list.length) return json({ error: 'termine' }, 400);
        const tpl = { title: str(b.tpl && b.tpl.title, 80), body: str(b.tpl && b.tpl.body, 200), alt: str(b.tpl && b.tpl.alt, 200), none: str(b.tpl && b.tpl.none, 200) };
        if (!tpl.title || !tpl.body) return json({ error: 'tpl' }, 400);
        return stub.fetch('https://do/', { method: 'PUT', body: JSON.stringify({ sub: { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth } }, list, tpl }) });
      }
      const m = url.pathname.match(/^\/r\/([A-Za-z0-9_-]{16,64})$/);
      if (!m) return json({ error: 'not found' }, 404);
      const stub = env.REMINDER.get(env.REMINDER.idFromName(m[1]));
      if (req.method === 'DELETE') return stub.fetch('https://do/', { method: 'DELETE' });
      if (req.method !== 'PUT') return json({ error: 'method' }, 405);
      const txt = await req.text();
      if (txt.length > 4000) return json({ error: 'zu gross' }, 413);
      let b; try { b = JSON.parse(txt) } catch { return json({ error: 'json' }, 400) }
      const s = b.sub;
      if (!s || typeof s.endpoint !== 'string' || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ error: 'sub' }, 400);
      let host; try { host = new URL(s.endpoint).hostname } catch { return json({ error: 'endpoint' }, 400) }
      if (!PUSH_HOSTS.test(host)) return json({ error: 'endpoint' }, 400);
      const now = Date.now();
      const at = (Array.isArray(b.at) ? b.at : []).slice(0, 3).map((x) => ({ t: +x.t, title: String(x.title || '').slice(0, 80), body: String(x.body || '').slice(0, 200) }))
        .filter((x) => x.t > now - 60e3 && x.t < now + 8 * 864e5 && x.title);
      if (!at.length) return json({ error: 'zeit' }, 400);
      if (b.test) {                                   // Probe-Mitteilung sofort
        const r = await sendPush(env, { endpoint: s.endpoint, keys: s.keys }, { title: at[0].title, body: at[0].body, tag: 'pz-test' });
        return json({ ok: r.ok, status: r.status }, r.ok ? 200 : 502);
      }
      return stub.fetch('https://do/', { method: 'PUT', body: JSON.stringify({ sub: { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth } }, at }) });
    })();
    return cors(req, res);
  },
};
