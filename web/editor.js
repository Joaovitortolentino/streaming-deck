(() => {
  const S = { cfg: null, page: 0, sel: null, addTab: 'apps', apps: null, appsLoading: false, saveTimer: 0, saving: false, dirty: false };
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const uid = () => Math.random().toString(36).slice(2, 12);
  const rgb = h => { h = String(h || '#fff').replace('#', ''); if (h.length === 3) h = h.split('').map(c => c + c).join(''); const n = parseInt(h, 16) || 0; return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`; };
  const get = u => fetch(u, { cache: 'no-store' }).then(r => r.json());
  const post = (u, b) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }).then(r => r.json());
  let toastT = 0;
  const toast = m => { const t = $('toast'); t.textContent = m; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 2400); };

  const PRESETS = [
    { bg1: '#6b3214', bg2: '#140a05', glow: '#ff9a52', tile: '#ffffff' },
    { bg1: '#1e3a8a', bg2: '#060912', glow: '#60a5fa', tile: '#ffffff' },
    { bg1: '#5b21b6', bg2: '#0b0614', glow: '#c084fc', tile: '#ffffff' },
    { bg1: '#065f46', bg2: '#04110d', glow: '#34d399', tile: '#ffffff' },
    { bg1: '#9f1239', bg2: '#12040a', glow: '#fb7185', tile: '#ffffff' },
    { bg1: '#3f3f46', bg2: '#09090b', glow: '#e4e4e7', tile: '#ffffff' },
    { bg1: '#0e7490', bg2: '#120414', glow: '#f0abfc', tile: '#67e8f9' },
  ];

  const cap = () => S.cfg.grid.cols * S.cfg.grid.rows;
  const page = () => S.cfg.pages[S.page];

  // garante que cada pagina tem exatamente "cap" espacos; o que sobrar vai para a pagina seguinte
  function normalize() {
    const c = cap();
    for (let i = 0; i < S.cfg.pages.length; i++) {
      const p = S.cfg.pages[i];
      p.buttons = p.buttons || [];
      if (!p.id) p.id = uid();
      if (p.buttons.length > c) {
        const extra = p.buttons.splice(c).filter(Boolean);
        if (extra.length) {
          if (!S.cfg.pages[i + 1]) S.cfg.pages.push({ id: uid(), name: 'Página ' + (i + 2), buttons: [] });
          const nx = S.cfg.pages[i + 1];
          nx.buttons = extra.concat(nx.buttons.filter(Boolean));
        }
      }
      while (p.buttons.length < c) p.buttons.push(null);
    }
    S.page = Math.min(S.page, S.cfg.pages.length - 1);
  }

  function save() {
    S.dirty = true;
    clearTimeout(S.saveTimer);
    S.saveTimer = setTimeout(async () => {
      S.saving = true;
      try {
        const r = await post('/api/config', S.cfg);
        if (r.ok) S.cfg.version = r.version; else toast('Erro ao salvar: ' + (r.error || ''));
      } catch (e) { toast('Servidor desligado? Não foi possível salvar.'); }
      S.saving = false; S.dirty = false;
    }, 250);
  }

  // ---------------------------------------------------------------- render
  function renderAll() { renderTheme(); renderTabs(); renderPreview(); renderInspector(); }

  function renderTheme() {
    const t = S.cfg.theme;
    document.querySelectorAll('[data-theme]').forEach(el => {
      const k = el.dataset.theme;
      if (el.type === 'checkbox') el.checked = !!t[k]; else el.value = t[k];
    });
    document.querySelectorAll('[data-phone]').forEach(el => {
      const v = S.cfg.phone?.[el.dataset.phone];
      el.checked = el.dataset.phone === 'usb' ? v === true : v !== false;
    });
    $('cols').value = S.cfg.grid.cols; $('rows').value = S.cfg.grid.rows;
    const pv = $('preview').style;
    pv.setProperty('--bg1', t.bg1); pv.setProperty('--bg2', t.bg2);
    pv.setProperty('--glow', rgb(t.glow)); pv.setProperty('--tile', rgb(t.tile));
    pv.setProperty('--a', t.tileAlpha); pv.setProperty('--r', (t.radius * 0.8) + 'px');
    pv.setProperty('--icon', t.iconScale);
    pv.setProperty('--cols', S.cfg.grid.cols); pv.setProperty('--rows', S.cfg.grid.rows);
    $('preview').classList.toggle('labels', !!t.showLabels);
  }

  function renderTabs() {
    $('tabs').innerHTML = S.cfg.pages.map((p, i) =>
      `<button data-page="${i}" class="${i === S.page ? 'on' : ''}">${esc(p.name || 'Página ' + (i + 1))}</button>`).join('') +
      `<button id="addpage" class="ghost">+ Página</button>`;
    $('pagename').value = page().name || '';
    $('delpage').disabled = S.cfg.pages.length < 2;
  }

  function tileHTML(b) {
    if ((b.type === 'sys' || b.type === 'youtube') && window.DECK_GLYPHS) {
      return `<div class="tile" draggable="true" title="${esc(b.name)}">${window.DECK_GLYPHS.tile(b, {})}<span class="label">${esc(b.name)}</span></div>`;
    }
    const icon = b.icon
      ? `<img src="/icons/${encodeURIComponent(b.icon)}?v=${encodeURIComponent(b.iconV || '')}" alt="">`
      : `<span class="letter">${esc((b.name || '?').trim()[0] || '?')}</span>`;
    return `<div class="tile" draggable="true" title="${esc(b.name)}">${icon}<span class="label">${esc(b.name)}</span></div>`;
  }

  function renderPreview() {
    const p = page();
    let h = '';
    for (let i = 0; i < cap(); i++) {
      const b = p.buttons[i];
      h += `<div class="slot ${b ? '' : 'empty'} ${S.sel === i ? 'sel' : ''}" data-i="${i}">${b ? tileHTML(b) : ''}</div>`;
    }
    $('preview').innerHTML = `<div class="page">${h}</div>`;
  }

  function renderInspector() {
    const el = $('right');
    if (S.sel === null) {
      el.innerHTML = `<h3>Como usar</h3>
        <div class="stack muted">
          <p>1. Clique num espaço <b>+</b> da pré-visualização para adicionar um programa.</p>
          <p>2. Clique num botão existente para editar, testar ou trocar o ícone.</p>
          <p>3. Tudo é salvo sozinho e aparece no celular em ~2 segundos.</p>
          <p>No celular, deslize para os lados para trocar de página.</p>
        </div>`;
      return;
    }
    const b = page().buttons[S.sel];
    if (!b) return renderAdd(el);
    const typeLabel = { app: 'Programa instalado', path: 'Arquivo / pasta', url: 'Site', sys: 'Controle do sistema', youtube: 'YouTube com mini player no deck' }[b.type] || b.type;
    const special = b.type === 'sys' || b.type === 'youtube';
    el.innerHTML = `<h3>Botão</h3>
      <div class="bigicon">${special && window.DECK_GLYPHS ? `<div class="tile" style="--size:96px;--icon:.8;width:96px;height:96px;background:none;box-shadow:none">${window.DECK_GLYPHS.tile(b, {})}</div>` : b.icon ? `<img src="/icons/${encodeURIComponent(b.icon)}?v=${encodeURIComponent(b.iconV || '')}">` : '<span class="muted">sem ícone</span>'}</div>
      <div class="stack">
        <label>Nome<input id="f-name" value="${esc(b.name)}"></label>
        <div class="meta">${esc(typeLabel)}${b.target ? '<br>' + esc(b.target) : ''}${b.type === 'youtube' ? '<br>Abre o YouTube numa janela própria no notebook e mostra o vídeo no deck, com controles.' : ''}</div>
        ${b.type === 'path' ? `<label>Argumentos (opcional)<input id="f-args" value="${esc(b.args || '')}" placeholder="ex: --new-window"></label>` : ''}
        ${!special && b.type !== 'url' ? `<label class="row">Se já estiver aberto, só trazer para a frente<input type="checkbox" id="f-focus" ${b.focusIfOpen !== false ? 'checked' : ''}></label>` : ''}
        <label>Mover para a página<select id="f-move">${S.cfg.pages.map((p, i) => `<option value="${i}" ${i === S.page ? 'selected' : ''}>${esc(p.name || 'Página ' + (i + 1))}</option>`).join('')}</select></label>
        <div class="btns">
          <button class="primary" id="f-test">Testar</button>
          ${special ? '' : `<button id="f-icon">Trocar ícone</button>
          <button id="f-reicon" class="ghost">Reextrair ícone</button>`}
        </div>
        <div class="btns">
          <button id="f-left" class="ghost">← Mover</button>
          <button id="f-right" class="ghost">Mover →</button>
          <button id="f-del" class="ghost danger">Remover</button>
        </div>
      </div>`;
    $('f-name').oninput = e => { b.name = e.target.value; renderPreview(); save(); };
    if ($('f-args')) $('f-args').oninput = e => { b.args = e.target.value; save(); };
    if ($('f-focus')) $('f-focus').onchange = e => { b.focusIfOpen = e.target.checked; save(); };
    $('f-move').onchange = e => moveToPage(S.sel, +e.target.value);
    $('f-test').onclick = async () => {
      const r = await post('/api/launch', { id: b.id }).catch(() => ({ ok: false, error: 'servidor offline' }));
      toast(r.ok ? `${r.result === 'focado' ? 'Trazido para a frente' : 'Aberto'} em ${r.ms} ms` : 'Falhou: ' + r.error);
    };
    if ($('f-icon')) $('f-icon').onclick = () => { $('iconfile').value = ''; $('iconfile').click(); };
    if ($('f-reicon')) $('f-reicon').onclick = async () => {
      toast('Extraindo ícone…');
      const r = await post('/api/make-icon', { type: b.type, target: b.target, force: true });
      if (r.ok) { b.icon = r.icon; b.iconV = Date.now(); renderPreview(); renderInspector(); save(); toast('Ícone atualizado'); }
      else toast('Não consegui extrair o ícone. Use "Trocar ícone".');
    };
    $('f-left').onclick = () => swap(S.sel, S.sel - 1);
    $('f-right').onclick = () => swap(S.sel, S.sel + 1);
    $('f-del').onclick = () => { page().buttons[S.sel] = null; renderPreview(); renderInspector(); save(); };
  }

  function renderAdd(el) {
    const tab = S.addTab;
    el.innerHTML = `<h3>Adicionar atalho</h3>
      <div class="seg">
        <button data-tab="apps" class="${tab === 'apps' ? 'on' : ''}">Programas</button>
        <button data-tab="path" class="${tab === 'path' ? 'on' : ''}">Arquivo/Pasta</button>
        <button data-tab="url" class="${tab === 'url' ? 'on' : ''}">Site</button>
        <button data-tab="ctrl" class="${tab === 'ctrl' ? 'on' : ''}">Controles</button>
      </div>
      <div id="addbody"></div>`;
    el.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { S.addTab = b.dataset.tab; renderAdd(el); });
    const body = $('addbody');
    if (tab === 'apps') {
      body.innerHTML = `<div class="row"><input id="q" class="full" placeholder="Buscar programa… (ex: premiere)"><button id="reload" class="ghost" title="Atualizar lista">↻</button></div><div id="applist"></div>`;
      $('q').oninput = renderAppList;
      $('reload').onclick = () => loadApps(true);
      $('q').focus();
      if (!S.apps) loadApps(false); else renderAppList();
    } else if (tab === 'path') {
      body.innerHTML = `<div class="stack">
        <div class="btns"><button id="b-file">Procurar programa/arquivo…</button><button id="b-folder">Procurar pasta…</button></div>
        <label>Caminho<input id="p-path" placeholder="C:\\Programas\\app.exe ou uma pasta"></label>
        <label>Nome<input id="p-name"></label>
        <label>Argumentos (opcional)<input id="p-args"></label>
        <button class="primary" id="p-add">Adicionar</button></div>`;
      const pick = async kind => {
        toast('Abrindo janela no notebook…');
        const r = await post('/api/browse', { kind });
        if (r.path) {
          $('p-path').value = r.path;
          if (!$('p-name').value) $('p-name').value = r.path.split(/[\\/]/).pop().replace(/\.(exe|lnk|bat|cmd)$/i, '');
        }
      };
      $('b-file').onclick = () => pick('file');
      $('b-folder').onclick = () => pick('folder');
      $('p-add').onclick = () => {
        const path = $('p-path').value.trim().replace(/^"|"$/g, '');
        if (!path) return toast('Informe o caminho');
        addButton({ name: $('p-name').value.trim() || path.split(/[\\/]/).pop(), type: 'path', target: path, args: $('p-args').value.trim(), exe: /\.exe$/i.test(path) ? path : '' });
      };
    } else if (tab === 'ctrl') {
      const G = window.DECK_GLYPHS;
      const items = [{ a: '__yt', n: 'YouTube com mini player', yt: true }].concat(G ? G.ACTIONS : []);
      body.innerHTML = `<div id="applist">${items.map((x, i) => `<button data-ctrl="${i}" style="display:flex;align-items:center;gap:10px"><span class="tile" style="--size:34px;--icon:1;width:34px;height:34px;background:none;box-shadow:none;flex:none">${G ? G.tile(x.yt ? { type: 'youtube' } : { type: 'sys', action: x.a }, {}) : ''}</span>${esc(x.n)}</button>`).join('')}</div>`;
      body.querySelectorAll('[data-ctrl]').forEach(btn => btn.onclick = () => {
        const x = items[+btn.dataset.ctrl];
        if (x.yt) addButton({ name: 'YouTube', type: 'youtube', target: 'https://www.youtube.com', focusIfOpen: false });
        else addButton({ name: x.n.replace(/ \(.*\)$/, ''), type: 'sys', action: x.a, target: '', focusIfOpen: false });
      });
    } else {
      body.innerHTML = `<div class="stack">
        <label>Endereço<input id="u-url" type="url" placeholder="https://instagram.com"></label>
        <label>Nome<input id="u-name" placeholder="Instagram"></label>
        <button class="primary" id="u-add">Adicionar</button></div>`;
      $('u-add').onclick = () => {
        let url = $('u-url').value.trim();
        if (!url) return toast('Informe o endereço');
        if (!/^[a-z]+:\/\//i.test(url)) url = 'https://' + url;
        let host = url; try { host = new URL(url).hostname.replace(/^www\./, ''); } catch (e) {}
        addButton({ name: $('u-name').value.trim() || host, type: 'url', target: url });
      };
    }
  }

  async function loadApps(refresh) {
    S.appsLoading = true; renderAppList();
    try { S.apps = await get('/api/apps' + (refresh ? '?refresh=1' : '')); } catch (e) { S.apps = []; }
    S.appsLoading = false; renderAppList();
  }

  function renderAppList() {
    const box = $('applist');
    if (!box) return;
    if (S.appsLoading || !S.apps) { box.innerHTML = '<div class="none">Lendo programas instalados…</div>'; return; }
    const q = ($('q')?.value || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const list = S.apps.filter(a => a.name.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').includes(q)).slice(0, 300);
    box.innerHTML = list.length ? list.map((a, i) => `<button data-app="${S.apps.indexOf(a)}">${esc(a.name)}</button>`).join('') : '<div class="none">Nada encontrado. Use a aba "Arquivo/Pasta".</div>';
    box.querySelectorAll('[data-app]').forEach(btn => btn.onclick = () => {
      const a = S.apps[+btn.dataset.app];
      const isExplorer = /explor/i.test(a.name);
      addButton({ name: a.name, type: 'app', target: a.appid, exe: a.exe || '', focusIfOpen: !isExplorer });
    });
  }

  async function addButton(partial) {
    const slot = S.sel;
    const b = { id: uid(), args: '', focusIfOpen: true, icon: null, ...partial };
    page().buttons[slot] = b;
    renderPreview(); renderInspector(); save();
    if (b.type === 'sys' || b.type === 'youtube') { toast('Adicionado'); return; }
    toast('Extraindo ícone…');
    try {
      const r = await post('/api/make-icon', { type: b.type, target: b.target });
      if (r.ok) { b.icon = r.icon; b.iconV = Date.now(); save(); renderPreview(); if (S.sel === slot) renderInspector(); toast('Adicionado'); }
      else toast('Adicionado (sem ícone — use "Trocar ícone")');
    } catch (e) { toast('Adicionado'); }
    if (next >= 0 && S.sel === slot && S.addTab !== 'apps') { /* mantem selecao no botao recem criado */ }
  }

  function swap(a, b) {
    const p = page().buttons;
    if (b < 0 || b >= p.length || a === b) return;
    [p[a], p[b]] = [p[b], p[a]];
    S.sel = b; renderPreview(); renderInspector(); save();
  }

  function moveToPage(i, target) {
    if (target === S.page) return;
    const btn = page().buttons[i];
    const dest = S.cfg.pages[target].buttons;
    const free = dest.findIndex(x => !x);
    if (free < 0) return toast('A página de destino está cheia');
    dest[free] = btn; page().buttons[i] = null;
    S.page = target; S.sel = free;
    renderAll(); save();
  }

  // ---------------------------------------------------------------- eventos
  document.querySelectorAll('[data-theme]').forEach(el => el.addEventListener('input', () => {
    const k = el.dataset.theme;
    S.cfg.theme[k] = el.type === 'checkbox' ? el.checked : (el.type === 'range' ? +el.value : el.value);
    renderTheme(); save();
  }));
  document.querySelectorAll('[data-phone]').forEach(el => el.addEventListener('change', () => {
    S.cfg.phone = S.cfg.phone || {};
    S.cfg.phone[el.dataset.phone] = el.checked; save();
  }));
  ['cols', 'rows'].forEach(k => $(k).addEventListener('change', e => {
    const max = k === 'cols' ? 8 : 5;
    S.cfg.grid[k] = Math.max(1, Math.min(max, parseInt(e.target.value) || 1));
    S.sel = null; normalize(); renderAll(); save();
  }));
  $('presets').innerHTML = PRESETS.map((p, i) => `<button data-preset="${i}" title="Tema ${i + 1}" style="background:radial-gradient(circle at 30% 25%, ${p.bg1}, ${p.bg2});box-shadow:inset 0 0 0 2px ${p.glow}"></button>`).join('');
  $('presets').onclick = e => {
    const b = e.target.closest('[data-preset]'); if (!b) return;
    Object.assign(S.cfg.theme, PRESETS[+b.dataset.preset]); renderTheme(); save();
  };

  $('tabs').addEventListener('click', e => {
    if (e.target.id === 'addpage') {
      S.cfg.pages.push({ id: uid(), name: 'Página ' + (S.cfg.pages.length + 1), buttons: [] });
      normalize(); S.page = S.cfg.pages.length - 1; S.sel = null; renderAll(); save(); return;
    }
    const b = e.target.closest('[data-page]'); if (!b) return;
    S.page = +b.dataset.page; S.sel = null; renderAll();
  });
  $('pagename').addEventListener('input', e => { page().name = e.target.value; renderTabs(); save(); $('pagename').focus(); });
  $('delpage').onclick = () => {
    if (S.cfg.pages.length < 2) return;
    const n = page().buttons.filter(Boolean).length;
    if (n && !confirm(`Excluir a página "${page().name}" e seus ${n} botões?`)) return;
    S.cfg.pages.splice(S.page, 1); S.page = Math.max(0, S.page - 1); S.sel = null; renderAll(); save();
  };

  $('preview').addEventListener('click', e => {
    const s = e.target.closest('.slot'); if (!s) return;
    S.sel = +s.dataset.i; renderPreview(); renderInspector();
  });

  // arrastar e soltar
  let dragFrom = null;
  $('preview').addEventListener('dragstart', e => {
    const s = e.target.closest('.slot'); if (!s) return;
    dragFrom = +s.dataset.i; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', 'x');
  });
  $('preview').addEventListener('dragover', e => {
    const s = e.target.closest('.slot'); if (!s || dragFrom === null) return;
    e.preventDefault();
    document.querySelectorAll('.slot.over').forEach(x => x.classList.remove('over')); s.classList.add('over');
  });
  $('preview').addEventListener('drop', e => {
    const s = e.target.closest('.slot'); if (!s || dragFrom === null) return;
    e.preventDefault(); swap(dragFrom, +s.dataset.i); dragFrom = null;
  });
  $('tabs').addEventListener('dragover', e => { const t = e.target.closest('[data-page]'); if (t && dragFrom !== null) { e.preventDefault(); t.classList.add('drop'); } });
  $('tabs').addEventListener('dragleave', e => { const t = e.target.closest('[data-page]'); if (t) t.classList.remove('drop'); });
  $('tabs').addEventListener('drop', e => {
    const t = e.target.closest('[data-page]'); if (!t || dragFrom === null) return;
    e.preventDefault(); moveToPage(dragFrom, +t.dataset.page); dragFrom = null;
  });
  document.addEventListener('dragend', () => { dragFrom = null; document.querySelectorAll('.over,.drop').forEach(x => x.classList.remove('over', 'drop')); });

  $('iconfile').addEventListener('change', e => {
    const f = e.target.files[0]; if (!f || S.sel === null) return;
    const b = page().buttons[S.sel]; if (!b) return;
    const rd = new FileReader();
    rd.onload = async () => {
      const r = await post('/api/upload-icon', { dataUrl: rd.result });
      if (r.ok) { b.icon = r.icon; b.iconV = Date.now(); renderPreview(); renderInspector(); save(); toast('Ícone trocado'); }
      else toast('Imagem inválida');
    };
    rd.readAsDataURL(f);
  });

  document.addEventListener('keydown', e => {
    if (S.sel === null || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
    if (e.key === 'Delete' && page().buttons[S.sel]) { page().buttons[S.sel] = null; renderPreview(); renderInspector(); save(); }
    if (e.key === 'Escape') { S.sel = null; renderPreview(); renderInspector(); }
  });

  // ---------------------------------------------------------------- status e sincronia
  // ---------------------------------------------------------------- painel Wi-Fi
  let wifiKey = '';
  async function renderWifi() {
    let w;
    try { w = await get('/api/wifi'); } catch (e) { return; }
    const key = JSON.stringify([w.pin, w.ips, w.phones, w.enabled]);
    if (key === wifiKey) return w;
    wifiKey = key;
    const box = $('wifi');
    if (!w.enabled) {
      box.innerHTML = '<span class="muted">Wi-Fi desligado.</span><button id="wifi-on">Ligar Wi-Fi</button>';
      $('wifi-on').onclick = async () => { await post('/api/wifi', { enabled: true }); toast('Reinicie o servidor (PARAR + INICIAR)'); };
      return w;
    }
    if (!w.ips.length) {
      box.innerHTML = '<span class="muted">O notebook não está conectado a nenhuma rede Wi-Fi.</span>';
      return w;
    }
    const url = `http://${w.ips[0]}:${w.port}`;
    box.innerHTML = `
      <div class="lbl">No celular, abra</div><div class="addr">${esc(url)}</div>
      <div class="lbl">PIN</div><div class="pin">${esc(w.pin)}</div>
      <div class="qr" id="qr"></div>
      <div class="muted" id="qrtxt" style="text-align:center">Ou aponte a câmera do celular para o QR code</div>
      <div class="lbl">Celulares conectados</div>
      <div>${w.phones.length ? w.phones.map(esc).join('<br>') : '<span class="muted">nenhum</span>'}</div>
      ${w.ips.length > 1 ? `<div class="lbl">Outros endereços</div><div class="addr">${w.ips.slice(1).map(ip => esc(`http://${ip}:${w.port}`)).join('<br>')}</div>` : ''}
      <details class="passos"${w.phones.length ? '' : ' open'}><summary>Primeira vez? Passo a passo no celular</summary><ol>
        <li>Conecte o celular no <b>mesmo Wi-Fi</b> deste PC.</li>
        <li>No Chrome do celular, abra <b>chrome://flags</b> e procure <b>Insecure origins treated as secure</b>.</li>
        <li>No campo, escreva <b>${esc(url)}</b>, mude para <b>Enabled</b> e toque em <b>Relaunch</b>.
          <button id="wifi-copy" class="ghost">Copiar endereço</button></li>
        <li>Abra o endereço acima (ou leia o QR code) e digite o PIN.</li>
        <li>No menu <b>⋮</b> do Chrome, toque em <b>Instalar app</b>. Depois, abra sempre pelo ícone.</li>
      </ol></details>
      <button id="wifi-pin" class="ghost">Gerar novo PIN (desconecta os celulares)</button>`;
    if (window.QRCode) new QRCode($('qr'), { text: `${url}/?k=${w.pin}`, width: 168, height: 168, correctLevel: QRCode.CorrectLevel.M });
    else { $('qr').remove(); $('qrtxt').remove(); }
    $('wifi-copy').onclick = () => navigator.clipboard.writeText(url).then(() => toast('Endereço copiado'), () => toast(url));
    $('wifi-pin').onclick = async () => {
      if (!confirm('Gerar um novo PIN? Os celulares pareados precisarão digitar o PIN novo.')) return;
      await post('/api/wifi', { newPin: true }); wifiKey = ''; renderWifi(); toast('Novo PIN gerado');
    };
    return w;
  }

  async function pollStatus() {
    const pill = $('adb');
    try {
      const w = await renderWifi();
      const s = await get('/api/status');
      if (w && w.phones && w.phones.length) {
        pill.className = 'pill ok'; pill.textContent = '● Celular conectado via Wi-Fi';
        if (!S.dirty && !S.saving && s.version > S.cfg.version) { S.cfg = await get('/api/config'); normalize(); renderAll(); }
        setTimeout(pollStatus, 2000); return;
      }
      if (!S.cfg.phone || !S.cfg.phone.usb) {
        pill.className = 'pill'; pill.textContent = 'Aguardando o celular no Wi-Fi';
        if (!S.dirty && !S.saving && s.version > S.cfg.version) { S.cfg = await get('/api/config'); normalize(); renderAll(); }
        setTimeout(pollStatus, 2000); return;
      }
      const online = (s.devices || []).some(d => d.state === 'device');
      const unauth = (s.devices || []).some(d => d.state === 'unauthorized');
      pill.className = 'pill ' + (!s.adb ? 'bad' : online ? 'ok' : unauth ? 'warn' : '');
      pill.textContent = !s.adb ? 'ADB não instalado — rode INSTALAR.bat'
        : online ? '● Celular conectado via USB'
        : unauth ? 'Autorize a depuração USB no celular'
        : 'Nenhum celular conectado';
      if (!S.dirty && !S.saving && s.version > S.cfg.version) {
        S.cfg = await get('/api/config'); normalize(); renderAll();
      }
    } catch (e) { pill.className = 'pill bad'; pill.textContent = 'Servidor desligado — rode INICIAR.bat'; }
    setTimeout(pollStatus, 2000);
  }

  (async () => {
    S.cfg = await get('/api/config');
    normalize(); renderAll(); pollStatus();
  })();
})();
