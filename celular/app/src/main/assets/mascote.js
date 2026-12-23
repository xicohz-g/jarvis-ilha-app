/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Mascote do Jarvis: cabeça arredondada com orelhinhas, antena que brilha na cor
   dos olhos e um visor escuro. Tudo em SVG, gerado aqui. */
(function () {
  let uid = 0;

  const EXPRESSOES = [
    ["repouso", "Repouso"], ["ouvindo", "Ouvindo"], ["pensando", "Pensando"], ["falando", "Falando"],
    ["feliz", "Feliz"], ["rindo", "Rindo"], ["carinho", "Carinho"], ["descolado", "Descolado"],
    ["surpreso", "Surpreso"], ["bravo", "Bravo"], ["triste", "Chorando"], ["dormindo", "Dormindo"],
    ["conseguiu", "Conseguiu!"],
  ];
  const FORMATOS = [["redondos", "Redondos"], ["ovais", "Ovais"], ["pixel", "Pixel"], ["grandoes", "Grandões"], ["tracinho", "Tracinho"]];
  const ACESSORIOS = [["nenhum", "Nenhum"], ["gorro", "Gorro"], ["fone", "Fone"], ["coroa", "Coroa"], ["bone", "Boné"], ["oculos", "Óculos"]];

  const EX = [46, 74], EY = 70; // centro dos olhos

  function sombra(hex, f) { // escurece/clareia uma cor #rrggbb
    const n = parseInt(hex.slice(1), 16);
    let r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    const m = (c) => Math.max(0, Math.min(255, Math.round(f < 0 ? c * (1 + f) : c + (255 - c) * f)));
    return "#" + [m(r), m(g), m(b)].map((c) => c.toString(16).padStart(2, "0")).join("");
  }

  function olhoNormal(cx, formato) {
    switch (formato) {
      case "ovais": return `<ellipse cx="${cx}" cy="${EY}" rx="5.2" ry="8"/>`;
      case "pixel": return `<rect x="${cx - 5.5}" y="${EY - 5.5}" width="11" height="11" rx="1.5"/>`;
      case "grandoes": return `<circle cx="${cx}" cy="${EY}" r="9.5"/><circle cx="${cx + 3}" cy="${EY - 3.5}" r="2.6" fill="#fff" opacity=".85"/>`;
      case "tracinho": return `<rect x="${cx - 7}" y="${EY - 2}" width="14" height="4.4" rx="2.2"/>`;
      default: return `<circle cx="${cx}" cy="${EY}" r="7"/>`;
    }
  }

  function olhos(expr, formato, cor) {
    const traco = `fill="none" stroke="${cor}" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"`;
    const dois = (fn) => EX.map(fn).join("");
    switch (expr) {
      case "feliz": case "rindo":
        return dois((x) => `<path d="M${x - 7} ${EY + 3} Q${x} ${EY - 8} ${x + 7} ${EY + 3}" ${traco}/>`);
      case "carinho":
        return dois((x) => `<path transform="translate(${x} ${EY})" d="M0 6 C-9 -1 -6 -9 0 -4 C6 -9 9 -1 0 6Z" fill="${cor}"/>`);
      case "surpreso":
        return dois((x) => `<circle cx="${x}" cy="${EY}" r="7.5" fill="none" stroke="${cor}" stroke-width="3.6"/>`);
      case "dormindo":
        return dois((x) => `<path d="M${x - 7} ${EY + 1} Q${x} ${EY + 6} ${x + 7} ${EY + 1}" ${traco}/>`);
      case "triste":
        return dois((x) => `<path d="M${x - 7} ${EY - 1} Q${x} ${EY - 7} ${x + 7} ${EY - 1}" ${traco}/>`) +
          `<g class="lagrimas"><path d="M40 78 q-3 5 0 8 q3 -3 0 -8z" fill="#7cc8ff"/><path d="M80 78 q-3 5 0 8 q3 -3 0 -8z" fill="#7cc8ff"/></g>`;
      case "conseguiu":
        return dois((x) => `<path transform="translate(${x} ${EY})" d="M0 -8 L2.4 -2.4 L8.4 -2.2 L3.6 1.6 L5.2 7.6 L0 4.2 L-5.2 7.6 L-3.6 1.6 L-8.4 -2.2 L-2.4 -2.4Z" fill="${cor}"/>`);
      case "bravo":
        return `<g fill="${cor}">${dois((x) => olhoNormal(x, formato === "tracinho" ? "redondos" : formato))}</g>` +
          `<path d="M37 56 L53 61 M83 56 L67 61" stroke="${cor}" stroke-width="3.6" stroke-linecap="round"/>`;
      case "descolado":
        return `<g class="shades"><path d="M30 62 h26 a3 3 0 0 1 3 3 v4 a9 9 0 0 1 -9 9 h-8 a12 12 0 0 1 -12 -12 v-1 a3 3 0 0 1 3 -3z M90 62 h-26 a3 3 0 0 0 -3 3 v4 a9 9 0 0 0 9 9 h8 a12 12 0 0 0 12 -12 v-1 a3 3 0 0 0 -3 -3z" fill="#050608"/>
          <path d="M58 66 h4" stroke="#050608" stroke-width="3"/><path d="M34 66 l6 0" stroke="${cor}" stroke-width="2.4" stroke-linecap="round" opacity=".9"/><path d="M68 66 l6 0" stroke="${cor}" stroke-width="2.4" stroke-linecap="round" opacity=".9"/></g>`;
      default:
        return `<g class="olhos-piscam" fill="${cor}">${dois((x) => olhoNormal(x, formato))}</g>`;
    }
  }

  function boca(expr, cor) {
    switch (expr) {
      case "falando": return `<rect class="boca-fala" x="55" y="82" width="10" height="5" rx="2.5" fill="${cor}"/>`;
      case "rindo": return `<path d="M52 81 h16 a8 8 0 0 1 -16 0z" fill="${cor}"/>`;
      case "surpreso": return `<circle cx="60" cy="85" r="3.4" fill="none" stroke="${cor}" stroke-width="2.6"/>`;
      case "feliz": case "carinho": case "conseguiu":
        return `<path d="M55 82 Q60 87 65 82" fill="none" stroke="${cor}" stroke-width="2.6" stroke-linecap="round"/>`;
      case "triste": case "bravo":
        return `<path d="M55 86 Q60 81 65 86" fill="none" stroke="${cor}" stroke-width="2.6" stroke-linecap="round"/>`;
      default: return "";
    }
  }

  function acessorio(nome, cfg) {
    switch (nome) {
      case "gorro":
        return `<path d="M18 44 C22 18 52 4 78 8 C92 10 100 18 96 26 C104 32 104 40 102 44Z" fill="#E5383B"/>
          <path d="M78 8 C90 10 99 17 96 26" fill="none" stroke="#B71C25" stroke-width="2" opacity=".5"/>
          <rect x="10" y="36" width="100" height="15" rx="7.5" fill="#FAFAFA"/>
          <circle cx="99" cy="25" r="7.5" fill="#FAFAFA"/>`;
      case "fone":
        return `<path d="M12 66 C12 22 108 22 108 66" fill="none" stroke="#1d1f24" stroke-width="7" stroke-linecap="round"/>
          <rect x="1" y="54" width="16" height="32" rx="7" fill="#1d1f24"/><rect x="103" y="54" width="16" height="32" rx="7" fill="#1d1f24"/>
          <rect x="5" y="60" width="4" height="20" rx="2" fill="${cfg.olhos}"/><rect x="111" y="60" width="4" height="20" rx="2" fill="${cfg.olhos}"/>`;
      case "coroa":
        return `<path d="M34 36 L30 14 L45 25 L60 8 L75 25 L90 14 L86 36Z" fill="#FFC531" stroke="#E0A400" stroke-width="2" stroke-linejoin="round"/>
          <circle cx="60" cy="27" r="3.4" fill="#ff5d8f"/><circle cx="44" cy="30" r="2.4" fill="#5ce1ff"/><circle cx="76" cy="30" r="2.4" fill="#5ce1ff"/>`;
      case "bone":
        return `<path d="M20 44 C20 18 100 18 100 44Z" fill="#2E6BFF"/><path d="M60 22 v20" stroke="#1F4FCC" stroke-width="2"/>
          <path d="M92 40 C104 38 116 42 118 46 C108 48 96 47 88 45Z" fill="#1F4FCC"/><circle cx="60" cy="21" r="3" fill="#1F4FCC"/>`;
      case "oculos":
        return `<g fill="none" stroke="#1b1c20" stroke-width="2.6"><circle cx="46" cy="70" r="12"/><circle cx="74" cy="70" r="12"/><path d="M58 69 h4 M34 66 l-12 -4 M86 66 l12 -4"/></g>`;
      case "lupa":
        return `<g class="lupa"><circle cx="96" cy="94" r="12" fill="rgba(180,230,255,.25)" stroke="#2a2d34" stroke-width="4.5"/>
          <path d="M104 103 L115 114" stroke="#2a2d34" stroke-width="6" stroke-linecap="round"/></g>`;
      default: return "";
    }
  }

  function svg(cfg, expr = "repouso", opcoes = {}) {
    cfg = Object.assign({ corpo: "#F2F4F7", visor: "#14161A", olhos: "#5CE1FF", formato: "redondos", acessorio: "nenhum" }, cfg || {});
    const id = "m" + ++uid;
    const ac = opcoes.acessorio !== undefined ? opcoes.acessorio : cfg.acessorio;
    const cobreAntena = ["gorro", "bone", "coroa"].includes(ac);
    const corpoEsc = sombra(cfg.corpo, -0.16);
    const corpoClaro = sombra(cfg.corpo, 0.5);
    const blush = ["feliz", "rindo", "carinho", "conseguiu"].includes(expr) ? 0.9 : expr === "repouso" ? 0.35 : 0;
    const zz = expr === "dormindo" ? `<g class="zz" fill="${cfg.olhos}" font-family="Bahnschrift" font-weight="700"><text x="92" y="26" font-size="14">z</text><text x="102" y="14" font-size="10">z</text></g>` : "";
    const pens = expr === "pensando" ? `<g class="pens" fill="${cfg.olhos}"><circle cx="96" cy="22" r="2.6"/><circle cx="104" cy="14" r="3.4"/><circle cx="114" cy="5" r="4.2"/></g>` : "";
    return `<svg class="mascote ex-${expr}" viewBox="0 0 120 120" aria-hidden="true">
      <defs>
        <linearGradient id="${id}c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${corpoClaro}"/><stop offset=".55" stop-color="${cfg.corpo}"/><stop offset="1" stop-color="${corpoEsc}"/></linearGradient>
        <linearGradient id="${id}v" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${sombra(cfg.visor, 0.12)}"/><stop offset="1" stop-color="${cfg.visor}"/></linearGradient>
        <filter id="${id}g" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      </defs>
      <g class="m-corpo">
        ${cobreAntena ? "" : `<path d="M60 31 V19" stroke="${corpoEsc}" stroke-width="3.4" stroke-linecap="round"/><circle class="antena" cx="60" cy="15" r="4.6" fill="${cfg.olhos}" filter="url(#${id}g)"/>`}
        <rect x="4" y="58" width="11" height="26" rx="5.5" fill="${corpoEsc}"/><rect x="105" y="58" width="11" height="26" rx="5.5" fill="${corpoEsc}"/>
        <rect x="11" y="30" width="98" height="82" rx="36" fill="url(#${id}c)"/>
        <rect x="22" y="44" width="76" height="54" rx="23" fill="url(#${id}v)"/>
        <path d="M34 50 Q60 44 86 50" stroke="#fff" stroke-opacity=".07" stroke-width="5" fill="none" stroke-linecap="round"/>
        <g class="m-rosto" filter="url(#${id}g)">${olhos(expr, cfg.formato, cfg.olhos)}${boca(expr, cfg.olhos)}</g>
        <ellipse cx="31" cy="90" rx="6" ry="3.4" fill="#ff7aa8" opacity="${blush}"/><ellipse cx="89" cy="90" rx="6" ry="3.4" fill="#ff7aa8" opacity="${blush}"/>
        ${acessorio(ac, cfg)}${opcoes.lupa ? acessorio("lupa", cfg) : ""}${zz}${pens}
      </g>
    </svg>`;
  }

  /* Um mascote vivo num elemento: pisca, olha em volta e troca de cara. */
  function montar(el, cfg, expr) {
    const estado = { cfg, expr: expr || "repouso", opcoes: {} };
    const desenhar = () => { el.innerHTML = svg(estado.cfg, estado.expr, estado.opcoes); };
    desenhar();
    let olhar = 0;
    const vida = setInterval(() => {
      if (!document.body.contains(el)) return clearInterval(vida);
      const r = el.querySelector(".m-rosto");
      if (!r || estado.expr !== "repouso") return;
      olhar = (olhar + 1) % 5;
      const dx = [0, -3, 0, 3, 0][olhar], dy = [0, 0, -1.5, 0, 1][olhar];
      r.style.transform = `translate(${dx}px, ${dy}px)`;
    }, 2400);
    return {
      cara(e) { if (e !== estado.expr) { estado.expr = e; desenhar(); } },
      config(c) { estado.cfg = c; desenhar(); },
      opcoes(o) { estado.opcoes = o; desenhar(); },
      get expr() { return estado.expr; },
    };
  }

  window.Mascote = { svg, montar, EXPRESSOES, FORMATOS, ACESSORIOS, sombra };
})();
