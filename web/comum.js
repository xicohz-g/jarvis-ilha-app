/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Coisas que a ilha e o app usam: API, eventos ao vivo e ícones. */
(function () {
  const api = {
    async get(p) { const r = await fetch(p, { cache: "no-store" }); return r.json(); },
    async post(p, corpo) {
      const r = await fetch(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo || {}) });
      try { return await r.json(); } catch { return {}; }
    },
  };

  function eventos(onMsg) {
    let es;
    const ligar = () => {
      es = new EventSource("/api/eventos");
      es.onmessage = (e) => { try { onMsg(JSON.parse(e.data)); } catch (_) {} };
      es.onerror = () => { es.close(); setTimeout(ligar, 1200); };
    };
    ligar();
  }

  // Ícones de traço, 24x24. Desenhados para este app.
  const P = {
    nuvem: '<path d="M7.2 18.5h9.9a4 4 0 0 0 .6-7.95 5.9 5.9 0 0 0-11.3-1.2A4.65 4.65 0 0 0 7.2 18.5z"/>',
    telefone: '<path d="M6.6 3.5h2.7l1.5 4.2-2 1.5a12 12 0 0 0 6 6l1.5-2 4.2 1.5v2.7a2.1 2.1 0 0 1-2.3 2.1A16.6 16.6 0 0 1 4.5 5.8a2.1 2.1 0 0 1 2.1-2.3z"/>',
    casa: '<path d="M4 11.2 12 4l8 7.2V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1z"/>',
    chat: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
    rede: '<circle cx="12" cy="12" r="2.6"/><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18.5" cy="18" r="2"/><path d="m6.6 7.3 3.4 3M17.4 7.3 14 10.3M7.6 17.6l2.6-3.6M16.9 16.6l-2.7-2.9"/>',
    check: '<rect x="3.5" y="3.5" width="17" height="17" rx="5"/><path d="m8 12.4 2.8 2.8L16.4 9"/>',
    sino: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.6 2H4.4z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/>',
    alvo: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1" fill="currentColor"/>',
    relogio: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4.4l2.8 1.8M9.5 2.5h5"/>',
    nota: '<path d="M9 18V5.5l11-2v12.5"/><circle cx="6.5" cy="18" r="2.6"/><circle cx="17.5" cy="16" r="2.6"/>',
    prancheta: '<rect x="5" y="4.5" width="14" height="17" rx="3"/><path d="M9 4.5V3.6c0-.6.4-1.1 1-1.1h4c.6 0 1 .5 1 1.1v.9M9 11h6M9 15h4"/>',
    monitor: '<rect x="2.5" y="4" width="19" height="13" rx="2.5"/><path d="M8.5 21h7M12 17v4"/>',
    video: '<rect x="2.5" y="5.5" width="13.5" height="13" rx="3"/><path d="m16 10.4 5.5-3.2v9.6L16 13.6"/>',
    pincel: '<path d="M14.5 4.5 19.5 9.5 11 18l-5-5z"/><path d="M6 13c-2.5 0-3 2-3 3.5S2.4 20 2.4 20s3.2.6 5-1 1.6-3 1.6-3"/>',
    engrenagem: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.6M12 18.6v2.6M21.2 12h-2.6M5.4 12H2.8M18.5 5.5l-1.9 1.9M7.4 16.6l-1.9 1.9M18.5 18.5l-1.9-1.9M7.4 7.4 5.5 5.5"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    mic_off: '<path d="M9 9.5V11a3 3 0 0 0 5 2.2M15 10V6a3 3 0 0 0-5.8-1M5.5 11a6.5 6.5 0 0 0 10.6 5M18.5 11a6.5 6.5 0 0 1-.7 3M12 17.5V21M4 3l16 18"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    expandir: '<path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/>',
    menos: '<path d="M5 12h14"/>',
    mais: '<path d="M12 5v14M5 12h14"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>',
    pausa: '<rect x="7" y="5.5" width="3.4" height="13" rx="1" fill="currentColor"/><rect x="13.6" y="5.5" width="3.4" height="13" rx="1" fill="currentColor"/>',
    prox: '<path d="M6 6l8 6-8 6z" fill="currentColor"/><path d="M18 6v12"/>',
    ant: '<path d="M18 6l-8 6 8 6z" fill="currentColor"/><path d="M6 6v12"/>',
    lixo: '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13M10 11v5.5M14 11v5.5"/>',
    lupa: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>',
    pino: '<path d="M9 3.5h6l-1 5 3 3.5H7l3-3.5zM12 12v8.5"/>',
    copiar: '<rect x="8" y="8" width="12.5" height="12.5" rx="3"/><path d="M16 8V6a2.5 2.5 0 0 0-2.5-2.5H6A2.5 2.5 0 0 0 3.5 6v7.5A2.5 2.5 0 0 0 6 16h2"/>',
    baixar: '<path d="M12 3.5v11.5M7 10.5l5 5 5-5M4.5 20.5h15"/>',
    link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1.2 1.2"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1.2-1.2"/>',
    gota: '<path d="M12 3.2s6.5 7 6.5 11.3a6.5 6.5 0 0 1-13 0C5.5 10.2 12 3.2 12 3.2z"/>',
    livro: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/>',
    raio: '<path d="M13.5 2.5 5 13.5h6l-1 8 8.5-11h-6z"/>',
    estrela: '<path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8l-5.4 2.9 1.1-6.1L3.2 9.4l6.1-.8z"/>',
    ok: '<circle cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.8 5.2-5.4"/>',
    alerta: '<path d="M12 3.5 21.5 20h-19z"/><path d="M12 10v4.5M12 17.4v.1"/>',
    sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    lua: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    teclado: '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7.5 14h9"/>',
    chip: '<rect x="6" y="6" width="12" height="12" rx="2.5"/><path d="M9.5 2.5v3.5M14.5 2.5v3.5M9.5 18v3.5M14.5 18v3.5M2.5 9.5H6M2.5 14.5H6M18 9.5h3.5M18 14.5h3.5"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/>',
    som: '<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11"/>',
    seta: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    voltar: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    enviar: '<path d="M4 12 20 4l-4 16-4-6.5z"/><path d="M12 13.5 20 4"/>',
    pasta: '<path d="M3 7a2 2 0 0 1 2-2h4.5l2 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    arquivo: '<path d="M6.5 2.5h8l4.5 4.5v13a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 20V4a1.5 1.5 0 0 1 1.5-1.5z"/><path d="M14 2.5V7.5h5"/>',
    youtube: '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="m10 9.2 5 2.8-5 2.8z" fill="currentColor"/>',
    imagem: '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
    memoria: '<rect x="4" y="7" width="16" height="10" rx="2"/><path d="M7 7V4.5M10.5 7V4.5M14 7V4.5M17.5 7V4.5M7 17v2.5M10.5 17v2.5M14 17v2.5M17.5 17v2.5"/>',
    disco: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    foguete: '<path d="M12 15.5 8.5 12C10 6.5 14 3.5 20.5 3.5 20.5 10 17.5 14 12 15.5z"/><path d="M8.5 12 5 11.5l2.5-3.5h4M12 15.5l.5 3.5 3.5-2.5v-4M5.5 18.5c1-2 2.5-2.5 2.5-2.5"/><circle cx="15.5" cy="8.5" r="1.4"/>',
    camera: '<path d="M4 8h3.500L9 5.500h6L16.500 8H20a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.200" r="3.400"/>',
    olho: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    minimizar: '<path d="M5 12h14"/>',
    janela: '<rect x="5" y="5" width="14" height="14" rx="3"/>',
    lista: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2" fill="currentColor"/><circle cx="4.5" cy="12" r="1.2" fill="currentColor"/><circle cx="4.5" cy="18" r="1.2" fill="currentColor"/>',
    email: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m3.5 7 8.5 6 8.5-6"/>',
    calendario: '<rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    celular: '<rect x="6.5" y="2.5" width="11" height="19" rx="3"/><path d="M10.5 18.5h3"/>',
    cadeado: '<rect x="5" y="10.5" width="14" height="10" rx="3"/><path d="M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3"/>',
    mais3: '<circle cx="6" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="18" cy="12" r="1.4" fill="currentColor"/>',
    conversar: '<path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h8A2.5 2.5 0 0 1 17 6.5v5a2.5 2.5 0 0 1-2.5 2.5H10l-4 3v-3h0A2.5 2.5 0 0 1 4 11.5z"/><path d="M17 9h.5A2.5 2.5 0 0 1 20 11.5v4a2.5 2.5 0 0 1-2.5 2.5H17v2.5L14 18h-2.5"/>',
    funcoes: '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
    ilha: '<path d="M6 4h12v3.5a3.5 3.5 0 0 1-3.5 3.5h-5A3.5 3.5 0 0 1 6 7.5z"/><path d="M4 15h16M4 19.5h10"/>',
  };
  function icone(nome, cls) {
    return `<svg class="ic ${cls || ""}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[nome] || ""}</svg>`;
  }

  const bytes = (b) => {
    if (!b) return "0 MB";
    const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
    while (b >= 1024 && i < 4) { b /= 1024; i++; }
    return (b >= 10 || i < 2 ? Math.round(b) : b.toFixed(1)).toString().replace(".", ",") + " " + u[i];
  };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ---------- cores ----------
  const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  const luz = (c) => c.map((v) => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((t, v, i) => t + v * [.2126, .7152, .0722][i], 0);
  const contraste = (a, b) => { const x = luz(a), y = luz(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  // no tema claro a cor dos olhos quase some no branco: mesma cor, mais escura, até dar para ler (4,8 para 1)
  function escurecer(cor, fundo) {
    const c = rgb(cor), alto = Math.max(...c), baixo = Math.min(...c), meio = (alto + baixo) / 2;
    const viva = (alto - baixo) / (255 - Math.abs(alto + baixo - 255) || 1);      // o quanto a cor é viva, para não virar cinza
    for (let l = meio; l > 0; l -= 2) {
      const larg = viva * (255 - Math.abs(2 * l - 255)), nova = c.map((v) => l + (alto > baixo ? (v - meio) / (alto - baixo) * larg : 0));
      if (contraste(nova, fundo) >= 4.8) return nova;
    }
    return [0, 0, 0];
  }

  function aplicarTema(ajustes, mascote) {
    const r = document.documentElement;
    r.dataset.tema = (ajustes && ajustes.tema) || "escuro";
    if (mascote && mascote.olhos) {
      const c = r.dataset.tema === "claro" && !r.dataset.sempreEscuro ? escurecer(mascote.olhos, rgb("#EAEDF2")) : rgb(mascote.olhos);
      r.style.setProperty("--olhos", mascote.olhos);
      r.style.setProperty("--acento", `rgb(${c.map(Math.round).join(" ")})`);
      r.style.setProperty("--sobre-acento", contraste(c, [255, 255, 255]) > 4.5 ? "#ffffff" : "#0b0c0f");
    }
  }

  window.J = { api, eventos, icone, bytes, esc, aplicarTema };
})();
