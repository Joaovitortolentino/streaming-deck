// Service worker: entrega o painel direto do cache do celular (abre na hora)
// e atualiza em segundo plano quando o notebook responde.
const CACHE = 'deck-v5';
const SHELL = ['/', '/tiles.css', '/deck.js', '/glyphs.js', '/manifest.webmanifest', '/app-icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).catch(() => {}));
  self.skipWaiting();
});
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  if (u.pathname.startsWith('/api/') || u.pathname === '/ws' || u.pathname.startsWith('/editor')) return;
  if (/[?&](k|pair)=/.test(u.search) || u.search === '?pair') return;   // pareamento: sempre pela rede

  // icones tem a versao no endereco: cache primeiro, sem revalidar
  if (u.pathname.startsWith('/icons/')) {
    e.respondWith(caches.open(CACHE).then(async c => {
      const hit = await c.match(e.request);
      if (hit) return hit;
      const r = await fetch(e.request);
      if (r.ok) c.put(e.request, r.clone());
      return r;
    }));
    return;
  }

  // telas do painel: responde do cache e atualiza em segundo plano
  const key = u.pathname === '/' ? '/' : e.request;
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(key, { ignoreSearch: u.pathname === '/' });
    const net = fetch(e.request).then(r => { if (r.ok && !r.redirected && !r.headers.get('X-Deck-Pair')) c.put(key, r.clone()); return r; }).catch(() => hit);
    if (hit) { e.waitUntil(net); return hit; }
    return net;
  }));
});
