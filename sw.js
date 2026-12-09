/* Parking Zürich: App-Hülle und Bibliotheken zwischenspeichern, Live-Daten und Karte immer frisch laden */
const V='pz-2026-12-09a';
const SHELL=['./','core.js','street.js','manifest.webmanifest','icon-192.png','icon-180.png','vendor/leaflet.js','vendor/leaflet.css','vendor/leaflet-maplibre-gl.js','vendor/maplibre-gl.css','vendor/Inter-latin.woff2','vendor/BricolageGrotesque-latin.woff2'];
const LIBS=/^https:\/\/(cdnjs\.cloudflare\.com|unpkg\.com|fonts\.googleapis\.com|fonts\.gstatic\.com|raw\.githubusercontent\.com)\//;
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('pz-')&&x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;
  const own=new URL(r.url).origin===location.origin;if(!own&&!LIBS.test(r.url))return;
  if(/^https:\/\/raw\.githubusercontent\.com\//.test(r.url)){     // Daten (freie Plätze, Tarife): zuerst Netz, offline den letzten Stand
    e.respondWith(caches.open(V).then(c=>fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res}).catch(()=>c.match(r).then(h=>h||Response.error()))));return}
  e.respondWith(caches.open(V).then(async c=>{const hit=await c.match(r,{ignoreSearch:own});
    const net=fetch(r).then(res=>{if(res&&(res.ok||res.type==='opaque'))c.put(r,res.clone());return res}).catch(()=>hit||Response.error());
    if(hit){e.waitUntil(net);return hit}return net}))});
self.addEventListener('notificationclick',e=>{e.notification.close();const u=(e.notification.data&&e.notification.data.url)||'./';e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{for(const c of cs)if('focus' in c){try{c.postMessage({t:'open',url:u})}catch(x){}return c.focus()}return self.clients.openWindow(u)}))});
self.addEventListener('push',e=>{let d={};try{d=e.data?e.data.json():{}}catch(x){d={title:'Parking by Dean',body:e.data?e.data.text():''}}
  const u=typeof d.url==='string'&&/^\.\/(\?[\w=&%.,+-]*)?$/.test(d.url)?d.url:'./';
  e.waitUntil(self.registration.showNotification(d.title||'Parking by Dean',{body:d.body||'',icon:'icon-192.png',badge:'icon-192.png',tag:d.tag||'pz-car',renotify:true,data:{url:u}}))});
