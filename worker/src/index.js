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
      const res = await sendPush(this.env, r.sub, { title: x.title, body: x.body, tag: 'pz-car' });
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

// ---------- Schnittstelle für die App ----------
export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return cors(req, new Response(null, { status: 204 }));
    const url = new URL(req.url);
    const res = await (async () => {
      if (url.pathname === '/key' && req.method === 'GET') return json({ key: (await vapidKeys(env)).pub });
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
