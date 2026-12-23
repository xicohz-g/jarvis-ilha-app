/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* O mapa das notas: cada bolinha é uma nota, cada linha uma ligação. Assenta e para: parado não gasta nada.
   Mapa.montar(palco, {nos, ligas}, {cor(pasta), abrir(id), claro()}) -> {acender(ids|null), escolher(id), sair()} */
window.Mapa = (() => {
  function montar(palco, d, ops) {
    const cv = document.createElement("canvas"); palco.appendChild(cv);
    const ctx = cv.getContext("2d"), calmo = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const grau = new Array(d.nos.length).fill(0); d.ligas.forEach(([a, b]) => { grau[a]++; grau[b]++; });
    const pastas = [...new Set(d.nos.map((n) => n.pasta))], G = pastas.length;
    const nos = d.nos.map((n, i) => {          // começa perto das notas da mesma pasta: assenta mais rápido e fica legível
      const a = pastas.indexOf(n.pasta) / G * Math.PI * 2, r = 130 + (i * 37 % 90), k = i * 2.399;
      return { ...n, i, g: grau[i], r: 3 + Math.min(9, Math.sqrt(grau[i]) * 1.7), cor: ops.cor(n.pasta), x: Math.cos(a) * r + Math.cos(k) * 40, y: Math.sin(a) * r * .8 + Math.sin(k) * 40, vx: 0, vy: 0 };
    });
    const por = new Map(nos.map((n) => [n.id, n])), viz = nos.map(() => new Set()); d.ligas.forEach(([a, b]) => { viz[a].add(b); viz[b].add(a); });
    const nomeados = new Set(nos.slice().sort((a, b) => b.g - a.g).slice(0, 14).map((n) => n.i));
    let alfa = 1, z = 1, cx = 0, cy = 0, W = 0, H = 0, luz = null, sel = null, sobre = null, pega = null, anda = null, livre = true, vivo = true, pedido = 0;

    function passo() {
      const cel = 110, grade = new Map();
      for (const n of nos) { const k = Math.floor(n.x / cel) + "," + Math.floor(n.y / cel); (grade.get(k) || grade.set(k, []).get(k)).push(n); }
      for (const n of nos) {
        const gx = Math.floor(n.x / cel), gy = Math.floor(n.y / cel);
        for (let x = gx - 1; x <= gx + 1; x++) for (let y = gy - 1; y <= gy + 1; y++) for (const m of grade.get(x + "," + y) || []) {
          if (m === n) continue; const dx = n.x - m.x || .1, dy = n.y - m.y || .1, q = dx * dx + dy * dy + 30; if (q > 14000) continue;
          const f = 420 * alfa / q; n.vx += dx * f * .16; n.vy += dy * f * .16;
        }
        n.vx -= n.x * .012 * alfa; n.vy -= n.y * .017 * alfa;
      }
      for (const [a, b] of d.ligas) {
        const p = nos[a], q = nos[b], dx = q.x - p.x, dy = q.y - p.y, l = Math.hypot(dx, dy) || 1, f = (l - 46) / l * .055 * alfa;
        const wa = 1 / Math.max(1, Math.sqrt(p.g)), wb = 1 / Math.max(1, Math.sqrt(q.g));
        p.vx += dx * f * wa; p.vy += dy * f * wa; q.vx -= dx * f * wb; q.vy -= dy * f * wb;
      }
      for (const n of nos) { if (n === pega) { n.vx = n.vy = 0; continue; } n.vx *= .82; n.vy *= .82; n.x += n.vx; n.y += n.vy; }
      alfa *= .985;
    }
    function medir() { const e = window.devicePixelRatio || 1; W = palco.clientWidth; H = palco.clientHeight; cv.width = W * e; cv.height = H * e; ctx.setTransform(e, 0, 0, e, 0, 0); if (livre) enquadrar(); pinta(); }
    function enquadrar(quais = nos) {
      if (!quais.length) return; let a = 1e9, b = -1e9, c = 1e9, e = -1e9; for (const n of quais) { a = Math.min(a, n.x); b = Math.max(b, n.x); c = Math.min(c, n.y); e = Math.max(e, n.y); }
      z = Math.max(.25, Math.min(quais === nos ? 1.5 : 1.9, (W - 90) / (b - a + 40), (H - 90) / (e - c + 40))); cx = (a + b) / 2; cy = (c + e) / 2;
    }
    const tela = (n) => [(n.x - cx) * z + W / 2, (n.y - cy) * z + H / 2];
    function desenho() {
      const claro = ops.claro(), foco = sobre || sel, perto = foco ? viz[foco.i] : null;
      const forte = (n) => foco ? n === foco || perto.has(n.i) : luz ? luz.has(n.id) : true;
      ctx.clearRect(0, 0, W, H); ctx.lineWidth = 1;
      ctx.strokeStyle = claro ? "rgba(30,40,70,.13)" : "rgba(190,205,235,.12)"; ctx.globalAlpha = foco || luz ? .45 : 1; ctx.beginPath();
      for (const [a, b] of d.ligas) { const [x, y] = tela(nos[a]), [u, v] = tela(nos[b]); ctx.moveTo(x, y); ctx.lineTo(u, v); }
      ctx.stroke(); ctx.globalAlpha = 1;
      if (foco) { ctx.strokeStyle = foco.cor; ctx.globalAlpha = .7; ctx.beginPath(); for (const j of perto) { const [x, y] = tela(foco), [u, v] = tela(nos[j]); ctx.moveTo(x, y); ctx.lineTo(u, v); } ctx.stroke(); ctx.globalAlpha = 1; }
      for (const n of nos) {
        const [x, y] = tela(n); if (x < -20 || y < -20 || x > W + 20 || y > H + 20) continue; const f = forte(n), r = n.r * Math.max(.75, Math.min(1.7, z)) * (n === foco ? 1.35 : 1);
        ctx.globalAlpha = f ? 1 : .16; ctx.fillStyle = n.cor; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
        if (n === sel) { ctx.strokeStyle = claro ? "#15171C" : "#fff"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(x, y, r + 4, 0, 7); ctx.stroke(); }
      }
      ctx.globalAlpha = 1; ctx.font = '600 12px Bahnschrift, "Segoe UI", sans-serif'; ctx.textAlign = "center"; ctx.lineJoin = "round";
      const postos = [], fila = nos.filter((n) => foco ? forte(n) : luz ? luz.has(n.id) : nomeados.has(n.i) || z > 1.7).sort((a, b) => (b === foco) - (a === foco) || b.g - a.g);
      for (const n of fila) {
        const [x, y] = tela(n), t = n.nome.length > 30 ? n.nome.slice(0, 29) + "…" : n.nome, w = ctx.measureText(t).width / 2 + 4, ty = y + n.r * Math.max(.75, Math.min(1.7, z)) + 14;
        if (x - w < 0 || x + w > W || ty > H - 4 || postos.some((p) => Math.abs(p[0] - x) < p[2] + w && Math.abs(p[1] - ty) < 14)) continue; postos.push([x, ty, w]);
        ctx.strokeStyle = claro ? "rgba(255,255,255,.92)" : "rgba(12,12,14,.9)"; ctx.lineWidth = 4; ctx.strokeText(t, x, ty); ctx.fillStyle = claro ? "#15171C" : "#ECEDF0"; ctx.fillText(t, x, ty);
      }
    }
    function pinta() { if (!pedido && vivo) pedido = requestAnimationFrame(quadro); }
    function quadro() { pedido = 0; if (!vivo || !cv.isConnected) return sair(); if (alfa > .02) { passo(); if (livre) { if (luz && luz.size) enquadrar(nos.filter((n) => luz.has(n.id))); else enquadrar(); } pinta(); } desenho(); }

    const onde = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const achar = ([x, y]) => { let m = null, dist = 14; for (const n of nos) { const [u, v] = tela(n), k = Math.hypot(u - x, v - y) - n.r; if (k < dist) { dist = k; m = n; } } return m; };
    cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); const p = onde(e), n = achar(p); anda = { p, cx, cy, mexeu: false }; pega = n; };
    cv.onpointermove = (e) => {
      const p = onde(e);
      if (anda) {
        const dx = p[0] - anda.p[0], dy = p[1] - anda.p[1]; if (!anda.mexeu && Math.hypot(dx, dy) < 4) return; anda.mexeu = true; livre = false;
        if (pega) { pega.x = (p[0] - W / 2) / z + cx; pega.y = (p[1] - H / 2) / z + cy; alfa = Math.max(alfa, .25); } else { cx = anda.cx - dx / z; cy = anda.cy - dy / z; }
        return pinta();
      }
      const n = achar(p); if (n !== sobre) { sobre = n; cv.style.cursor = n ? "pointer" : "grab"; pinta(); }
    };
    cv.onpointerup = () => { const n = pega, foi = anda && !anda.mexeu; anda = pega = null; if (foi && n) ops.abrir(n.id); else if (foi) ops.abrir(null); };
    cv.onpointerleave = () => { if (!anda && sobre) { sobre = null; pinta(); } };
    cv.onwheel = (e) => { e.preventDefault(); livre = false; const [x, y] = onde(e), wx = (x - W / 2) / z + cx, wy = (y - H / 2) / z + cy; z = Math.max(.2, Math.min(5, z * Math.exp(-e.deltaY * .0013))); cx = wx - (x - W / 2) / z; cy = wy - (y - H / 2) / z; pinta(); };
    const ro = new ResizeObserver(medir); ro.observe(palco);
    function sair() { vivo = false; ro.disconnect(); cancelAnimationFrame(pedido); }
    for (let i = 0; i < (calmo ? 320 : 60); i++) passo(); if (calmo) alfa = 0;
    medir();
    return { sair, acender(ids) { luz = ids ? new Set(ids) : null; livre = true; const l = luz && nos.filter((n) => luz.has(n.id)); enquadrar(l && l.length ? l : nos); pinta(); },
      escolher(id) { sel = id ? por.get(id) || null : null; pinta(); }, quem: (nome) => nos.find((n) => n.nome.toLowerCase() === nome.toLowerCase())?.id };
  }
  return { montar };
})();
