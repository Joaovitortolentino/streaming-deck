// Icones desenhados (SVG) para os botoes de controle do sistema e do YouTube.
window.DECK_GLYPHS = (() => {
  const S = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
  const SPK = '<path d="M11 5 6 9H2v6h4l5 4V5Z" fill="currentColor"/>';
  const MIC = '<rect x="9" y="2" width="6" height="12" rx="3" fill="currentColor"/><path d="M5 10v1a7 7 0 0 0 14 0v-1M12 18v4M8 22h8"/>';
  const G = {
    media_prev: S('<path d="M19 20 9 12l10-8v16Z" fill="currentColor"/><path d="M5 19V5"/>'),
    media_play: S('<path d="M3 5v14l9-7Z" fill="currentColor" stroke="none"/><path d="M15.5 6v12M20.5 6v12"/>'),
    media_next: S('<path d="m5 4 10 8-10 8V4Z" fill="currentColor"/><path d="M19 5v14"/>'),
    vol_down: S(SPK + '<path d="M15.5 12h6"/>'),
    vol_up: S(SPK + '<path d="M15.5 12h6M18.5 9v6"/>'),
    vol_mute: S(SPK + '<path d="m16 9 6 6M22 9l-6 6"/>'),
    bright_down: S('<circle cx="12" cy="12" r="3.6" fill="currentColor"/><path d="M12 4.5v1M12 18.5v1M4.5 12h1M18.5 12h1M6.7 6.7l.7.7M16.6 16.6l.7.7M6.7 17.3l.7-.7M16.6 7.4l.7-.7"/>'),
    bright_up: S('<circle cx="12" cy="12" r="4.4" fill="currentColor"/><path d="M12 1.5v3M12 19.5v3M1.5 12h3M19.5 12h3M4.4 4.4l2.1 2.1M17.5 17.5l2.1 2.1M4.4 19.6l2.1-2.1M17.5 6.5l2.1-2.1"/>'),
    mic_on: S(MIC),
    mic_off: S(MIC + '<path d="M3 3l18 18" stroke-width="2.4"/>'),
    reboot_linux: S('<path d="M12 3v8"/><path d="M6.3 6.6a8 8 0 1 0 11.4 0"/>'),
    youtube: '<svg viewBox="0 0 24 24"><rect x="1.5" y="4.5" width="21" height="15" rx="4.6" fill="#ff2a2a"/><path d="M10 8.7v6.6l5.7-3.3Z" fill="#fff"/></svg>',
    play: S('<path d="M7 4v16l13-8Z" fill="currentColor" stroke="none"/>'),
    pause: S('<path d="M8 5v14M16 5v14" stroke-width="3.2"/>'),
    prev: S('<path d="M19 20 9 12l10-8v16Z" fill="currentColor"/><path d="M5 19V5"/>'),
    next: S('<path d="m5 4 10 8-10 8V4Z" fill="currentColor"/><path d="M19 5v14"/>'),
    back10: S('<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>'),
    fwd10: S('<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>'),
    close: S('<path d="M6 6l12 12M18 6 6 18"/>'),
    hide: S('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4M8 11l4 3 4-3"/>'),
    show: S('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4M8 12l4-3 4 3"/>'),
  };
  const COLORS = {
    media: ['#5b93ff', '#2453c9'], vol: ['#2fd39a', '#0f8a5f'], bright: ['#ffbf3c', '#e07b00'],
    mic: ['#a878ff', '#6b35d6'], os: ['#ffb347', '#e0571b'], micOff: ['#ff6464', '#c02626'], yt: ['#3a3a3a', '#141414'],
  };
  const ACTIONS = [
    { a: 'media_prev', n: 'Anterior', c: 'media' },
    { a: 'media_play', n: 'Play / Pausar', c: 'media' },
    { a: 'media_next', n: 'Próximo', c: 'media' },
    { a: 'vol_down', n: 'Volume −', c: 'vol' },
    { a: 'vol_up', n: 'Volume +', c: 'vol' },
    { a: 'vol_mute', n: 'Mudo (liga/desliga)', c: 'vol' },
    { a: 'bright_down', n: 'Brilho −', c: 'bright' },
    { a: 'bright_up', n: 'Brilho +', c: 'bright' },
    { a: 'mic_toggle', n: 'Microfone (liga/muta)', c: 'mic' },
    { a: 'mic_on', n: 'Ligar microfone', c: 'mic' },
    { a: 'mic_off', n: 'Mutar microfone', c: 'micOff' },
    { a: 'reboot_linux', n: 'Reiniciar no Linux', c: 'os', confirm: 'Reiniciar o notebook no Linux? O que não estiver salvo será perdido.' },
  ];
  const byAction = Object.fromEntries(ACTIONS.map(x => [x.a, x]));

  // conteudo do botao (icone + indicador), conforme o estado do sistema
  function tile(b, st) {
    st = st || {};
    if (b.type === 'youtube') {
      const [c1, c2] = COLORS.yt;
      return `<span class="glyph" style="background:linear-gradient(160deg,${c1},${c2})">${G.youtube}</span>`;
    }
    const meta = byAction[b.action] || { c: 'media' };
    let glyph = G[b.action] || G.media_play, color = meta.c, badge = '';
    if (b.action === 'mic_toggle') {
      const off = st.mic === false;
      glyph = off ? G.mic_off : G.mic_on; color = off ? 'micOff' : 'mic';
      badge = st.mic == null ? '' : (off ? 'mudo' : 'ligado');
    } else if (b.action && b.action.startsWith('vol')) {
      badge = st.vol == null ? '' : (st.mute ? 'mudo' : st.vol + '%');
    } else if (b.action && b.action.startsWith('bright')) {
      badge = st.bright == null ? '' : st.bright + '%';
    }
    const [c1, c2] = COLORS[color];
    return `<span class="glyph" style="background:linear-gradient(160deg,${c1},${c2})">${glyph}</span>` +
      (badge ? `<span class="badge">${badge}</span>` : '');
  }
  return { G, ACTIONS, tile, byAction };
})();
