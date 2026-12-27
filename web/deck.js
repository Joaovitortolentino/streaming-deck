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
  let sysState = {}, btnById = {};
  const GL = window.DECK_GLYPHS;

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
    if ((b.type === 'sys' || b.type === 'youtube') && GL) {
      return `<button class="tile" data-id="${esc(b.id)}" data-glyph="1" aria-label="${esc(b.name)}">${GL.tile(b, sysState)}<span class="label">${esc(b.name)}</span></button>`;
    }
    const icon = b.icon
      ? `<img src="/icons/${encodeURIComponent(b.icon)}?v=${encodeURIComponent(b.iconV || 1)}" alt="" decoding="async">`
      : `<span class="letter">${esc((b.name || '?').trim()[0] || '?')}</span>`;
    return `<button class="tile" data-id="${esc(b.id)}" aria-label="${esc(b.name)}">${icon}<span class="label">${esc(b.name)}</span></button>`;
  }

  function render() {
    applyTheme();
    const cap = cfg.grid.cols * cfg.grid.rows;
    const list = cfg.pages.filter(p => (p.buttons || []).some(Boolean));
    btnById = {};
    list.forEach(p => (p.buttons || []).forEach(b => { if (b) btnById[b.id] = b; }));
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
      if (ytOpen) ws.send(JSON.stringify({ t: 'ytsub', on: true }));
      if (!connect.reported) {
        connect.reported = true;
        const nav = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {};
        metric({ kind: 'tela', secure: window.isSecureContext,
                 mode: ['fullscreen', 'standalone', 'minimal-ui', 'browser'].find(m => matchMedia('(display-mode: ' + m + ')').matches),
                 fullscreenApi: !!document.documentElement.requestFullscreen, w: innerWidth, h: innerHeight });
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
      } else if (m.t === 'build') {
        // app atualizado no notebook: recarrega uma vez para usar a versao nova
        let old = null; try { old = localStorage.getItem('deck_build'); localStorage.setItem('deck_build', m.b); } catch (e) {}
        if (old && old !== m.b) {
          const go = () => location.reload();
          (window.caches ? caches.keys().then(ks => Promise.all(ks.map(k => caches.delete(k)))) : Promise.resolve()).then(go, go);
        }
      } else if (m.t === 'sys') {
        delete m.t; sysState = m; refreshGlyphs();
      } else if (m.t === 'yt') {
        ytFrame(m);
      } else if (m.t === 'yterr') {
        toast(m.err || 'Erro no YouTube');
      } else if (m.t === 'bench') {
        bench();
      } else if (m.t === 'v') {
        if (m.v !== version) ws.send(JSON.stringify({ t: 'get' }));
      }
    };
    ws.onclose = () => { wsReady = false; setOnline(false); checkPaired(); later(); };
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
  document.addEventListener('pointerup', goFullscreen);   // tenta a cada toque ate conseguir

  function fire(t) {
    const b = btnById[t.dataset.id];
    const meta = b && b.type === 'sys' && GL && GL.byAction[b.action];
    if (meta && meta.confirm && !t.dataset.confirmed) { askConfirm(meta.confirm, () => { t.dataset.confirmed = '1'; fire(t); delete t.dataset.confirmed; }); return; }
    if (b && b.type === 'youtube') openPlayer();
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
  function isInstalled() {
    return matchMedia('(display-mode: fullscreen)').matches || matchMedia('(display-mode: standalone)').matches;
  }
  function goFullscreen() {
    const el = document.documentElement;
    if (!isInstalled() && !document.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen({ navigationUI: 'hide' })
        .then(() => { $fs.hidden = true; screen.orientation && screen.orientation.lock && screen.orientation.lock('landscape').catch(() => {}); })
        .catch(e => metric({ kind: 'fullscreen_erro', msg: String(e && e.message || e) }));
    }
    keepAwake();
  }
  // botao visivel de tela cheia enquanto o app estiver no navegador
  const $fs = document.createElement('button');
  $fs.id = 'fsbtn'; $fs.textContent = '⛶  Tela cheia';
  $fs.hidden = isInstalled();
  document.body.appendChild($fs);
  $fs.addEventListener('click', goFullscreen);
  document.addEventListener('fullscreenchange', () => { $fs.hidden = !!document.fullscreenElement || isInstalled(); });
  let lock = null;
  async function keepAwake() {
    try { if (!lock && 'wakeLock' in navigator) { lock = await navigator.wakeLock.request('screen'); lock.addEventListener('release', () => { lock = null; }); } } catch (e) {}
  }
  document.addEventListener('visibilitychange', () => {
    if (ytOpen && wsReady) ws.send(JSON.stringify({ t: 'ytsub', on: document.visibilityState === 'visible' }));
    if (document.visibilityState === 'visible') {
      keepAwake();
      if (!wsReady) { retry = 100; connect(); }
    }
  });

  // ---------------------------------------------------------------- confirmacao (acoes perigosas)
  function askConfirm(text, ok) {
    const box = document.createElement('div');
    box.id = 'confirm';
    box.innerHTML = `<div class="cbox"><p>${esc(text)}</p><div class="cbtns"><button class="cno">Cancelar</button><button class="cyes">Reiniciar</button></div></div>`;
    document.body.appendChild(box);
    const close = () => box.remove();
    box.querySelector('.cno').onclick = close;
    box.querySelector('.cyes').onclick = () => { close(); ok(); };
    box.onclick = e => { if (e.target === box) close(); };
    setTimeout(() => { if (box.isConnected) close(); }, 8000);
  }

  // ---------------------------------------------------------------- controles do sistema
  function refreshGlyphs() {
    if (!GL) return;
    $pages.querySelectorAll('.tile[data-glyph]').forEach(t => {
      const b = btnById[t.dataset.id];
      if (b) t.innerHTML = GL.tile(b, sysState) + `<span class="label">${esc(b.name)}</span>`;
    });
  }

  // ---------------------------------------------------------------- mini player do YouTube
  const $yt = document.getElementById('yt'), $img = document.getElementById('ytimg'), $msg = document.getElementById('ytmsg');
  const $ytTitle = document.getElementById('yttitle'), $ytTime = document.getElementById('yttime');
  const $prog = document.getElementById('ytprog'), $vol = document.getElementById('ytvol');
  const $hide = document.getElementById('ythide'), $toggle = $yt.querySelector('[data-yt=toggle]');
  let ytOpen = false, ytLast = {}, ytFrameAt = 0, ytGuard = 0;
  if (GL) {
    $yt.querySelector('[data-yt=prev]').innerHTML = GL.G.prev;
    $yt.querySelector('[data-yt=next]').innerHTML = GL.G.next;
    $yt.querySelector('[data-yt="vol-"]').innerHTML = GL.G.vol_down;
    $yt.querySelector('[data-yt="vol+"]').innerHTML = GL.G.vol_up;
    $toggle.innerHTML = GL.G.play;
    document.getElementById('ytclose').innerHTML = GL.G.close + 'Voltar ao deck';
  }
  const fmt = s => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
  function setHideLabel(hidden) {
    $hide.dataset.yt = hidden ? 'show' : 'hide';
    $hide.innerHTML = GL ? (hidden ? GL.G.show + 'Mostrar no PC' : GL.G.hide + 'Esconder no PC') : (hidden ? 'Mostrar no PC' : 'Esconder no PC');
  }
  setHideLabel(false);
  function openPlayer() {
    ytGuard = performance.now() + 500;  // ignora o "clique fantasma" do toque que abriu o player
    ytOpen = true; $yt.classList.add('on');
    $msg.hidden = false; $msg.textContent = 'Abrindo o YouTube no notebook…';
    if (wsReady) ws.send(JSON.stringify({ t: 'ytsub', on: true }));
  }
  function closePlayer() {
    ytOpen = false; $yt.classList.remove('on');
    if (wsReady) ws.send(JSON.stringify({ t: 'ytsub', on: false }));
  }
  function ytFrame(m) {
    if (!ytOpen) return;
    if (m.off) {
      $msg.hidden = false;
      $msg.innerHTML = 'O YouTube não está aberto no notebook.<br><button class="yt-pill" id="ytreopen">Abrir no notebook</button>';
      const r = document.getElementById('ytreopen');
      if (r) r.onclick = () => { const b = Object.values(btnById).find(x => x.type === 'youtube'); if (b && wsReady) ws.send(JSON.stringify({ t: 'launch', id: b.id, n: ++seq })); $msg.textContent = 'Abrindo…'; };
      return;
    }
    setHideLabel(!!m.hidden);
    if (m.none) {
      $msg.hidden = false; $msg.textContent = 'Escolha um vídeo no YouTube do notebook.';
      $ytTitle.textContent = m.title || 'YouTube'; $ytTime.textContent = ''; $prog.style.width = '0';
      return;
    }
    $msg.hidden = true;
    if (m.f) $img.src = m.f;
    ytLast = m; ytFrameAt = performance.now();
    if ($ytTitle.textContent !== m.title) $ytTitle.textContent = m.title || '';
    $ytTime.textContent = `${fmt(m.cur)} / ${fmt(m.dur)}`;
    $prog.style.width = (m.dur ? Math.min(100, 100 * m.cur / m.dur) : 0) + '%';
    $vol.textContent = m.muted ? 'mudo' : (m.vol + '%');
    const icon = m.paused ? 'play' : 'pause';
    if ($toggle.dataset.icon !== icon && GL) { $toggle.dataset.icon = icon; $toggle.innerHTML = GL.G[icon]; }
  }
  function ytSend(a, v) {
    if (navigator.vibrate) navigator.vibrate(8);
    if (wsReady) ws.send(JSON.stringify({ t: 'yt', a, v }));
  }
  $yt.addEventListener('click', e => {
    if (performance.now() < ytGuard) return;
    const b = e.target.closest('[data-yt]');
    if (b) {
      const a = b.dataset.yt;
      if (a === 'vol+') return ytSend('vol', 10);
      if (a === 'vol-') return ytSend('vol', -10);
      return ytSend(a);
    }
    if (e.target.closest('#ytclose')) closePlayer();
  });
  document.getElementById('ytbar').addEventListener('pointerdown', e => {
    if (performance.now() < ytGuard) return;
    const r = e.currentTarget.getBoundingClientRect();
    const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
    $prog.style.width = (f * 100) + '%';
    ytSend('seek', f);
  });
  // toque duplo na imagem: lado esquerdo volta 10 s, lado direito avanca 10 s
  let lastTap = 0;
  $img.parentElement.addEventListener('pointerup', e => {
    const now = performance.now();
    if (now - lastTap < 320) {
      const r = e.currentTarget.getBoundingClientRect();
      ytSend('skip', (e.clientX - r.left) < r.width / 2 ? -10 : 10);
      lastTap = 0;
    } else lastTap = now;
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
  // celular ainda nao pareado (ou PIN trocado no PC): volta para a tela do PIN
  async function checkPaired() {
    try {
      const r = await fetch('/api/version', { cache: 'no-store' });
      if (r.status === 401) {
        try { const ks = await caches.keys(); await Promise.all(ks.map(k => caches.delete(k))); } catch (e) {}
        location.replace('/?pair=1');
      }
    } catch (e) {}
  }
  // sem "contexto seguro" o Chrome bloqueia tela ligada e app instalado: avisa uma vez
  if (!window.isSecureContext && location.hostname !== 'localhost') {
    let shown = false; try { shown = localStorage.getItem('deck_secure_hint') === '1'; localStorage.setItem('deck_secure_hint', '1'); } catch (e) {}
    if (!shown) setTimeout(() => toast('Ative a opção do Chrome do LEIA-ME para tela cheia e app instalado'), 1500);
  }
  // reserva: se o WebSocket nao abrir (ex.: rede estranha), busca por HTTP
  setTimeout(() => {
    if (!cfg) fetch('/api/config', { cache: 'no-store' }).then(r => r.json()).then(c => setConfig(c, true)).catch(() => {});
  }, 1200);
  // mantem a conexao viva
  setInterval(() => { if (wsReady) ws.send(JSON.stringify({ t: 'ping', n: 0 })); }, 20000);
  keepAwake();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').then(r => r.update()).catch(() => {});
})();
