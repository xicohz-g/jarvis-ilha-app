/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* A ilha como lugar: céu na hora e no tempo de verdade, um marco para cada função criada, um barco para cada trabalho andando.
   Usada igual no PC e no celular (test_telas.py exige as duas cópias iguais). */
(function () {
  // hora, topo do céu, meio, horizonte, mar perto do horizonte, mar embaixo
  const CEU = [
    [0, "#070B1F", "#101A3C", "#22335E", "#12224A", "#060C1C"], [4.6, "#0A1028", "#1A2450", "#3A4478", "#182850", "#080F22"],
    [5.7, "#1D2B5C", "#7A5C8E", "#F2A07B", "#4A5680", "#141C3A"], [6.8, "#6DB1DC", "#B9DCE8", "#FCE7C4", "#4E9DB8", "#1C5F80"],
    [9, "#7CC4EA", "#BFE5F2", "#EAF7F4", "#3E9FBF", "#176488"], [16, "#74BDE4", "#C4E4EC", "#F6EFD8", "#3E9ABA", "#185F82"],
    [17.6, "#3E5C9E", "#C98AA0", "#FFC27A", "#5C6E9E", "#263A66"], [18.6, "#1F2A5E", "#6E4E8C", "#F0825E", "#3E4678", "#131B3C"],
    [20, "#0B1230", "#182450", "#33477A", "#14244C", "#070E22"], [24, "#070B1F", "#101A3C", "#22335E", "#12224A", "#060C1C"]];
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, k) => { const x = rgb(a), y = rgb(b); return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, "0")).join(""); };
  const luz = (h) => { const l = rgb(h).map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * l[0] + .7152 * l[1] + .0722 * l[2]; };
  const hm = (s, p) => { const m = /(\d\d):(\d\d)/.exec(s || ""); return m ? +m[1] + m[2] / 60 : p; };
  // estica o dia para o sol nascer e se pôr na hora da cidade dele
  function horaDoCeu(h, c) {
    const n = hm(c.nasce, 6), p = hm(c.poe, 18.2);
    return h < n ? h / n * 6 : h < p ? 6 + (h - n) / (p - n) * 12.2 : 18.2 + (h - p) / (24 - p) * 5.8;
  }
  function cores(h) { let i = 0; while (h >= CEU[i + 1][0]) i++; const a = CEU[i], b = CEU[i + 1], k = (h - a[0]) / (b[0] - a[0]); return a.slice(1).map((c, j) => mix(c, b[j + 1], k)); }
  const chao = (x) => .34 * Math.max(0, 1 - (x / .9) ** 2) ** .62;                       // altura da grama em cada ponto
  const curva = (f, a, b, X, Y, y0) => { let d = `M${X(a)} ${y0}`; for (let i = 0; i <= 36; i++) { const x = a + (b - a) * i / 36; d += `L${X(x).toFixed(1)} ${Y(f(x)).toFixed(1)}`; } return d + `L${X(b)} ${y0}Z`; };
  // de cima até a barriga de baixo, para a grama terminar redonda na areia
  const lente = (f, a, b, X, Y, base, fundo) => { let d = ""; for (let i = 0; i <= 36; i++) { const x = a + (b - a) * i / 36; d += `${i ? "L" : "M"}${X(x).toFixed(1)} ${Y(Math.max(base, f(x))).toFixed(1)}`; } return d + `Q${X((a + b) / 2)} ${Y(base - fundo * 2)} ${X(a)} ${Y(base)}Z`; };
  const LUGARES = [[.37, .16], [-.53, .16], [.61, .09], [-.71, .09], [.25, .35], [.49, .33], [-.61, .31], [.73, .24], [-.8, .24], [.1, .5]];

  function montar(el, ao = {}) {
    el.classList.add("cena"); el.innerHTML = `<div class="cena-fundo"></div><div class="cena-coisas"></div><button class="cena-mascote" type="button" aria-label="Falar com o Jarvis"></button>`;
    const fundo = el.children[0], coisas = el.children[1], bt = el.children[2];
    const D = { funcoes: [], barcos: [], clima: {}, mascote: {}, x: .5, chao: .74, largura: .96, hora: null, icone: () => "" };
    const boneco = Mascote.montar(bt, {}, "repouso"); let antes = "";
    bt.onclick = () => ao.falar && ao.falar();
    coisas.onclick = (e) => { const b = e.target.closest("button"); if (!b) return; b.dataset.f ? ao.funcao && ao.funcao(b.dataset.f) : ao.barco && ao.barco(b.dataset.b); };

    function pintar(forca) {
      const W = el.clientWidth, H = el.clientHeight; if (!W || !H) return;
      const ag = new Date(), h = horaDoCeu(D.hora ?? ag.getHours() + ag.getMinutes() / 60, D.clima), t = D.clima.ceu || "";
      const chuva = /chuva|garoa|temporal|trovoada/.test(t), nubl = chuva ? .62 : t === "nublado" ? .5 : /neblina/.test(t) ? .55 : /parcial/.test(t) ? .16 : 0;
      const chave = JSON.stringify([W, H, Math.round(h * 12), t, D.funcoes.map((f) => [f.id, f.icone, f.cor, f.meta?.pct]), D.barcos, D.x, D.chao, D.largura]);
      if (!forca && chave === antes) return; antes = chave;
      let c = cores(h); const noite = Math.min(1, Math.max(0, h < 12 ? (6.4 - h) / 1.6 : (h - 17.6) / 1.8));
      if (nubl) { const cinza = mix("#9FB0BC", "#1B2233", noite); c = c.map((x, i) => mix(x, i > 2 ? mix(cinza, "#1C3A4C", .5) : cinza, nubl)); }
      const terra = (x) => mix(mix(x, c[2], .1), "#0A1230", noite * .52 + nubl * .12);
      const hz = H * D.chao, cx = W * D.x, r = Math.min(W * D.largura, H * 1.5) / 2, X = (x) => cx + x * r, Y = (y) => hz - y * r, id = "c" + Math.round(W) + Math.round(D.x * 100);
      const dia = h > 5.6 && h < 18.7, k = dia ? (h - 5.6) / 13.1 : ((h + 24 - 18.7) % 24) / 10.9;       // caminho do sol e da lua
      const sx = W * (.1 + .8 * k), sy = hz - Math.sin(Math.PI * k) * hz * .8 + 14, sr = Math.max(15, Math.min(W, H) * .055);
      let z = 7; const ac = () => (z = z * 16807 % 2147483647) / 2147483647;
      const estrelas = noite > .15 && nubl < .4 ? Array.from({ length: Math.min(80, W * hz / 4200) }, () => `<circle cx="${(ac() * W).toFixed(0)}" cy="${(ac() * hz * .86).toFixed(0)}" r="${(.5 + ac() * .9).toFixed(1)}" opacity="${((.3 + ac() * .7) * noite).toFixed(2)}"/>`).join("") : "";
      const nuvem = (x, y, s, o) => `<path transform="translate(${x} ${y}) scale(${s})" opacity="${o}" d="M-46 12a14 14 0 0 1 4-27 22 22 0 0 1 42-7 17 17 0 0 1 27 10 12.500 12.500 0 0 1 4 24z"/>`;
      const nn = chuva ? 6 : nubl > .4 ? 5 : nubl ? 3 : /quase/.test(t) ? 2 : 1, corN = mix(mix("#FFFFFF", c[1], .22), "#26304C", noite * .8 + (chuva ? .25 : 0));
      const nuvens = Array.from({ length: nn }, (_, i) => nuvem((W * ((i * .37 + .16) % 1)).toFixed(0), (hz * (.14 + (i * .29 % .5))).toFixed(0), (.6 + (i * .43 % .7)).toFixed(2), .5 + .1 * (i % 4))).join("");
      const brilho = Array.from({ length: 13 }, () => { const y = hz + 5 + ac() * ac() * (H - hz) * .9, w = 8 + (y - hz) / (H - hz + 1) * 44; return `<path d="M${(ac() * W).toFixed(0)} ${y.toFixed(0)}h${w.toFixed(0)}"/>`; }).join("");
      const reflexo = Array.from({ length: 6 }, (_, i) => { const w = sr * (2 - i * .22), y = hz + 5 + i * i * 2.6 + i * 4; return `<path d="M${(sx - w / 2).toFixed(0)} ${y.toFixed(0)}h${w.toFixed(0)}"/>`; }).join("");
      const folhas = [[-150, 1], [-105, .92], [-62, .92], [-22, 1], [18, .82], [-188, .8]].map(([g, s]) => `<path transform="rotate(${g}) scale(${s})" d="M0 0Q.12 -.075 .27 .03Q.13 .015 0 0Z"/>`).join("");
      fundo.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true"><defs>
        <linearGradient id="${id}a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c[0]}"/><stop offset=".55" stop-color="${c[1]}"/><stop offset="1" stop-color="${c[2]}"/></linearGradient>
        <linearGradient id="${id}m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c[3]}"/><stop offset="1" stop-color="${c[4]}"/></linearGradient></defs>
        <rect width="${W}" height="${hz + 1}" fill="url(#${id}a)"/><g fill="#fff">${estrelas}</g>
        ${nubl > .4 ? "" : dia ? `<circle cx="${sx}" cy="${sy}" r="${sr}" fill="${mix("#FFE9A8", "#FF9A5C", Math.min(1, Math.abs(k - .5) * 2) ** 3)}"/>` : `<g transform="translate(${sx} ${sy})"><circle r="${sr * .8}" fill="#F1EFDF"/><circle cx="${sr * .22}" cy="${-sr * .16}" r="${sr * .15}" fill="#D8D5C2"/><circle cx="${-sr * .26}" cy="${sr * .2}" r="${sr * .2}" fill="#D8D5C2"/></g>`}
        <g class="cena-nuvens" fill="${corN}">${nuvens}</g>
        <rect y="${hz}" width="${W}" height="${H - hz}" fill="url(#${id}m)"/>
        <path d="${curva((x) => .52 * Math.exp(-(((x - .3) / .3) ** 2)) + .3 * Math.exp(-(((x + .5) / .24) ** 2)), -.84, .86, X, Y, hz)}" fill="${terra("#3F8466")}"/>
        <path d="${curva((x) => .12 * Math.max(0, 1 - x * x) ** .5, -1, 1, X, Y, hz)}" fill="${terra("#EAD3A0")}"/>
        <ellipse cx="${cx}" cy="${hz}" rx="${r}" ry="${r * .045}" fill="${terra("#D9BE86")}"/>
        <path d="${lente(chao, -.88, .88, X, Y, .04, .035)}" fill="${terra("#6DB56C")}"/>
        <path d="${lente((x) => .17 * Math.max(0, 1 - ((x - .05) / .76) ** 2) ** .8, -.71, .81, X, Y, .03, .024)}" fill="${terra("#83C878")}"/>
        <g transform="translate(${X(.86)} ${Y(.05)}) scale(${r})"><path d="M-.012 0Q.03 -.16 .085 -.33L.107 -.325Q.06 -.15 .022 0Z" fill="${terra("#8A6242")}"/><g transform="translate(.096 -.33)" fill="${terra("#3E9A5B")}">${folhas}</g></g>
        ${nubl > .4 ? "" : `<g stroke="${dia ? "#FFF3CF" : "#E9ECF6"}" stroke-width="2.4" stroke-linecap="round" opacity=".5" class="cena-brilho">${reflexo}</g>`}
        <g stroke="#fff" stroke-width="1.600" stroke-linecap="round" opacity="${.24 - noite * .12}" class="cena-brilho b">${brilho}</g></svg>${chuva ? '<div class="cena-chuva"></div>' : ""}`;

      const lado = Math.max(40, Math.min(58, r * .22)), n = D.funcoes.length;
      coisas.innerHTML = D.funcoes.slice(0, LUGARES.length).map((f, i) => { const [x, alt] = LUGARES[i], y = Y(chao(x)) + 5, a = Math.max(alt * r, lado * .7), p = Math.max(0, Math.min(100, f.meta?.pct || 0));
          return `<button type="button" class="marco" data-f="${f.id}" aria-label="${String(f.nome).replace(/[<>"&]/g, "")}" style="left:${X(x).toFixed(0)}px;top:${(y - a - lado / 2).toFixed(0)}px;--l:${lado.toFixed(0)}px;--h:${a.toFixed(0)}px;--fc:${f.cor};--p:${p};z-index:${alt > .24 ? 1 : 2}"><i></i><span>${D.icone(f.icone)}</span></button>`; }).join("")
        + D.barcos.slice(0, 3).map((b, i) => { const p = Math.max(4, Math.min(96, b.p || 4)), y = hz + (H - hz) * (D.barcoY ?? .3) + i * 37 - 26, x = 10 + (Math.max(60, X(.35) - 96) * p / 100);
          return `<button type="button" class="barco" data-b="${b.id}" style="left:${x.toFixed(0)}px;top:${y.toFixed(0)}px"><svg viewBox="0 0 44 40" width="44" height="40" aria-hidden="true"><path d="M21 4v22" stroke="#6B4A35" stroke-width="2.200"/><path d="M23 5q14 8 13 19H23z" fill="#fff"/><path d="M19 10q-10 6-11 14h11z" fill="var(--acento)"/><path d="M4 27h36l-6 9H10z" fill="#8C4F3A"/></svg><span>${b.p ? Math.round(b.p) + "%" : "saindo"}</span></button>`; }).join("");
      const m = r * (n > 6 ? .5 : .58), mx = X(-.13);
      Object.assign(bt.style, { width: m + "px", height: m + "px", left: mx - m / 2 + "px", top: Y(chao(-.13) - .1) - m + "px" });
      // o texto vai por cima do céu: escolhe a cor que mais aparece ali
      const meio = luz(mix(c[0], c[1], .55)), claro = (meio + .05) / (luz("#07202F") + .05) < 1.05 / (meio + .05);
      if (el.dataset.texto !== (claro ? "claro" : "escuro")) { el.dataset.texto = claro ? "claro" : "escuro"; ao.texto && ao.texto(claro); }
      ao.pronto && ao.pronto({ topo: Y(chao(-.13) - .1) - m });
    }
    const ro = new ResizeObserver(() => pintar()); ro.observe(el);
    const rel = setInterval(() => { if (!document.body.contains(el)) { clearInterval(rel); ro.disconnect(); } else if (!document.hidden) pintar(); }, 60000);
    return { dados(n) { Object.assign(D, n); if (n.mascote) boneco.config(n.mascote); pintar(); }, cara: boneco.cara, config: boneco.config, mascote: bt, pintar };
  }
  window.Cena = { montar };
})();
