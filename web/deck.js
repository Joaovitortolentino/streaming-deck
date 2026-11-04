(() => {
  const T0 = performance.now();
  const $pages = document.getElementById('pages');
  const $dots = document.getElementById('dots');
  const $title = document.getElementById('title');
  const $net = document.getElementById('net');
  const $toast = document.getElementById('toast');
  const $empty = document.getElementById('empty');
  let cfg = null, version = -1, current = 0, titleTimer = 0, toastTimer = 0;
  let ws = null, wsReady = false, seq = 0, retry = 300;
  const pending = new Map();      // n -> {t, tile}
  const pings = new Map();        // n -> resolve

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const rgb = h => {
    h = String(h || '#ffffff').replace('#', '');
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    const n = parseInt(h, 16) || 0;
    return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`;
  };
  const store = {
    get() { try { return JSON.parse(localStorage.getItem('deck_cfg') || 'null'); } catch (e) { return null; } },
    set(c) { try { localStorage.setItem('deck_cfg', JSON.stringify(c)); } catch (e) {} },
  };

  // ---------------------------------------------------------------- render
  function applyTheme() {
    const t = cfg.theme, g = cfg.grid, s = document.body.style;
    s.setProperty('--bg1', t.bg1); s.setProperty('--bg2', t.bg2);
    s.setProperty('--glow', rgb(t.glow)); s.setProperty('--tile', rgb(t.tile));
    s.setProperty('--a', t.tileAlpha); s.setProperty('--r', t.radius + 'px');
    s.setProperty('--icon', t.iconScale);
    s.setProperty('--cols', g.cols); s.setProperty('--rows', g.rows);
    document.body.classList.toggle('labels', !!t.showLabels);
    document.querySelector('meta[name=theme-color]').content = t.bg2;
  }

  function tileHTML(b) {
    const icon = b.icon
      ? `<img src="/icons/${encodeURIComponent(b.icon)}?v=${encodeURIComponent(b.iconV || 1)}" alt="" decoding="async">`
      : `<span class="letter">${esc((b.name || '?').trim()[0] || '?')}</span>`;
    return `<button class="tile" data-id="${esc(b.id)}" aria-label="${esc(b.name)}">${icon}<span class="label">${esc(b.name)}</span></button>`;
  }

  function render() {
    applyTheme();
    const cap = cfg.grid.cols * cfg.grid.rows;
    const list = cfg.pages.filter(p => (p.buttons || []).some(Boolean));
    $empty.style.display = list.length ? 'none' : 'grid';
    $pages.innerHTML = list.map(p => {
      let h = '';
      for (let i = 0; i < cap; i++) {
        const b = (p.buttons || [])[i];
        h += `<div class="slot">${b ? tileHTML(b) : ''}</div>`;
      }
      return `<section class="page">${h}</section>`;
    }).join('');
    $pages.dataset.names = JSON.stringify(list.map(p => p.name || ''));
    $dots.innerHTML = list.length > 1 ? list.map(() => '<i></i>').join('') : '';
    current = Math.min(current, Math.max(0, list.length - 1));
    $pages.scrollLeft = current * $pages.clientWidth;
    updateDots();
  }

  function setConfig(c, save) {
    if (!c || !c.pages) return;
    if (cfg && c.version === version) return;
    cfg = c; version = c.version;
    render();
    if (save) store.set(c);
  }

  function updateDots() { [...$dots.children].forEach((d, i) => d.classList.toggle('on', i === current)); }

  function showTitle() {
    const names = JSON.parse($pages.dataset.names || '[]');
    if (!names[current] || names.length < 2) return;
    $title.textContent = names[current];
    $title.classList.add('show');
    clearTimeout(titleTimer);
    titleTimer = setTimeout(() => $title.classList.remove('show'), 900);
  }

  $pages.addEventListener('scroll', () => {
    const i = Math.round($pages.scrollLeft / $pages.clientWidth);
    if (i !== current) { current = i; updateDots(); showTitle(); }
  }, { passive: true });
  addEventListener('resize', () => { $pages.scrollLeft = current * $pages.clientWidth; });

  function toast(msg) {
    $toast.textContent = msg;
    $toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $toast.classList.remove('show'), 2200);
  }
  const setOnline = on => $net.classList.toggle('off', !on);

  // ---------------------------------------------------------------- conexao permanente
  function connect() {
    try { ws = new WebSocket(`ws://${location.host}/ws`); } catch (e) { return later(); }
    ws.onopen = () => {
      wsReady = true; retry = 300; setOnline(true);
      ws.send(JSON.stringify({ t: 'hello', v: version }));
      if (!connect.reported) {
        connect.reported = true;
        const nav = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {};
        metric({ kind: 'startup', fromCache: startedFromCache, htmlPronto: Math.round(nav.responseEnd || 0),
                 scriptInicio: Math.round(T0), primeiroDesenho: firstRenderMs, conectado: Math.round(performance.now()) });
      }
      if (/bench/.test(location.search)) setTimeout(bench, 500);
    };
    ws.onmessage = e => {
      const m = JSON.parse(e.data);
      if (m.t === 'ack') {
        const p = pending.get(m.n);
        if (p) { p.tile.classList.remove('ok', 'err'); void p.tile.offsetWidth; p.tile.classList.add('ok'); }
      } else if (m.t === 'done') {
        const p = pending.get(m.n); pending.delete(m.n);
        if (p && !m.ok) { p.tile.classList.remove('ok'); void p.tile.offsetWidth; p.tile.classList.add('err'); toast(m.err || 'Não foi possível abrir'); }
      } else if (m.t === 'pong') {
        const r = pings.get(m.n); if (r) { pings.delete(m.n); r(); }
      } else if (m.t === 'cfg') {
        setConfig(m.cfg, true);
      } else if (m.t === 'bench') {
        bench();
      } else if (m.t === 'v') {
        if (m.v !== version) ws.send(JSON.stringify({ t: 'get' }));
      }
    };
    ws.onclose = () => { wsReady = false; setOnline(false); later(); };
    ws.onerror = () => { try { ws.close(); } catch (e) {} };
  }
  function later() { setTimeout(connect, retry); retry = Math.min(retry * 1.6, 2000); }
  function metric(data) { if (wsReady) ws.send(JSON.stringify({ t: 'metric', data })); }

  // ---------------------------------------------------------------- toque
  let down = null;
  const cancel = () => { if (down) { down.t.classList.remove('down'); down = null; } };
  $pages.addEventListener('pointerdown', e => {
    const t = e.target.closest('.tile');
    if (!t) return;
    down = { t, x: e.clientX, y: e.clientY };
    t.classList.add('down');
  }, { passive: true });
  $pages.addEventListener('pointermove', e => {
    if (down && Math.abs(e.clientX - down.x) + Math.abs(e.clientY - down.y) > 14) cancel();
  }, { passive: true });
  $pages.addEventListener('pointercancel', cancel);
  $pages.addEventListener('pointerup', () => {
    if (!down) return;
    const t = down.t;
    cancel();
    fire(t);
  });
  $pages.addEventListener('contextmenu', e => e.preventDefault());
  document.addEventListener('pointerup', goFullscreen, { once: true });

  function fire(t) {
    if (wsReady) {
      const n = ++seq;
      pending.set(n, { t: performance.now(), tile: t });
      ws.send(JSON.stringify({ t: 'launch', id: t.dataset.id, n }));   // envia antes de qualquer outra coisa
      if (navigator.vibrate) navigator.vibrate(10);
      return;
    }
    if (navigator.vibrate) navigator.vibrate(10);
    fetch('/api/launch', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: t.dataset.id }) })
      .then(r => r.json()).then(j => { t.classList.add(j.ok ? 'ok' : 'err'); if (!j.ok) toast(j.error || 'Não foi possível abrir'); })
      .catch(() => { t.classList.add('err'); toast('Sem conexão com o notebook'); });
  }

  // ---------------------------------------------------------------- tela cheia e tela ligada
  function goFullscreen() {
    const installed = matchMedia('(display-mode: fullscreen)').matches || matchMedia('(display-mode: standalone)').matches;
    const el = document.documentElement;
    if (!installed && !document.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen({ navigationUI: 'hide' })
        .then(() => screen.orientation && screen.orientation.lock && screen.orientation.lock('landscape').catch(() => {}))
        .catch(() => {});
    }
    keepAwake();
  }
  let lock = null;
  async function keepAwake() {
    try { if (!lock && 'wakeLock' in navigator) { lock = await navigator.wakeLock.request('screen'); lock.addEventListener('release', () => { lock = null; }); } } catch (e) {}
  }
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      keepAwake();
      if (!wsReady) { retry = 100; connect(); }
    }
  });

  // ---------------------------------------------------------------- benchmark (abrir com ?bench)
  async function bench() {
    const stat = a => { a.sort((x, y) => x - y); const m = a[Math.floor(a.length / 2)]; return { min: +a[0].toFixed(2), med: +m.toFixed(2), p95: +a[Math.floor(a.length * .95)].toFixed(2), max: +a[a.length - 1].toFixed(2) }; };
    const wsT = [];
    for (let i = 0; i < 60; i++) {
      const n = ++seq, t = performance.now();
      await new Promise(r => { pings.set(n, r); ws.send(JSON.stringify({ t: 'ping', n })); });
      wsT.push(performance.now() - t);
    }
    const httpT = [];
    for (let i = 0; i < 30; i++) {
      const t = performance.now();
      await fetch('/api/ping?' + i, { cache: 'no-store' }).then(r => r.json());
      httpT.push(performance.now() - t);
    }
    const res = { websocket: stat(wsT), http_keepalive: stat(httpT), ua: navigator.userAgent };
    await fetch('/api/bench', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(res) });
    toast(`WS ${res.websocket.med} ms · HTTP ${res.http_keepalive.med} ms`);
  }

  // ---------------------------------------------------------------- inicio: desenha na hora com o cache local
  let firstRenderMs = null, startedFromCache = false;
  const cached = store.get();
  if (cached) { startedFromCache = true; setConfig(cached, false); }
  firstRenderMs = cached ? Math.round(performance.now()) : null;
  connect();
  // reserva: se o WebSocket nao abrir (ex.: rede estranha), busca por HTTP
  setTimeout(() => {
    if (!cfg) fetch('/api/config', { cache: 'no-store' }).then(r => r.json()).then(c => setConfig(c, true)).catch(() => {});
  }, 1200);
  // mantem a conexao viva
  setInterval(() => { if (wsReady) ws.send(JSON.stringify({ t: 'ping', n: 0 })); }, 20000);
  keepAwake();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').then(r => r.update()).catch(() => {});
})();
