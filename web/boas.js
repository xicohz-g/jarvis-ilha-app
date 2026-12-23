/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Boas-vindas: a primeira conversa. Cada passo faz o dia andar na ilha e deixa nela um marco do que a pessoa acabou de ligar. */
(function () {
  const $ = (s, el = document) => el.querySelector(s), h = J.esc, ic = J.icone;
  const TECLAS = { "ctrl+space": ["Ctrl", "Espaço"], "ctrl+alt+j": ["Ctrl", "Alt", "J"], f9: ["F9"], pagedown: ["Page Down"] };
  const MARCOS = { chave: ["bx", "raio", "#8B7BFF"], voz: ["bv", "som", "#FF6B8A"], ilha: ["bi", "casa", "#3FA9F5"], celular: ["bc", "celular", "#2FB86A"] };
  const PEDIDOS = ["abre o YouTube", "me lembra de beber água em 20 minutos", "cria uma função para o meu treino", "o que tem na minha tela?", "o que você sabe fazer?"];
  let aberta = null;

  function abrir({ dados: d, janela, denovo = false, aoSair, aoMudar }) {
    if (aberta) return;
    const nome = () => (d.perfil.nome === "Você" ? "" : d.perfil.nome), assist = d.perfil.assistente || "Jarvis", teclas = TECLAS[d.ajustes.atalho] || TECLAS["ctrl+space"];
    let temChave = !!d._.tem_chave, i = 0, passo = null, mudo = false, feitos = [];
    const dizer = (t) => { if (!mudo) J.api.post("/api/dizer", { texto: t }); };

    const PASSOS = [
      { id: "oi", hora: 6.3, cara: "feliz", fala: `Oi! Eu sou o ${assist}. Moro no topo da sua tela e faço as coisas no computador quando você pede. Como eu te chamo?`,
        html: () => `<h1>Oi, eu sou o ${h(assist)}</h1><p>Moro no topo da sua tela. Você fala, eu faço no computador.</p>
          <form><label for="b-nome">Como eu te chamo?</label><input class="campo" id="b-nome" maxlength="40" autocomplete="off" value="${h(nome())}" placeholder="Seu nome"></form><p class="b-criador">${h(d._.criador)}. Grátis, com venda proibida.</p>`,
        ligar(el) { const c = $("#b-nome", el); setTimeout(() => c.focus(), 700); $("form", el).onsubmit = (e) => { e.preventDefault(); proximo(); }; },
        async antes(el) { const n = $("#b-nome", el).value.trim(); if (n) { await J.api.post("/api/comecar", { nome: n }); d.perfil.nome = n; } return true; } },

      { id: "chave", hora: 8, fala: () => temChave ? "Meu cérebro já está ligado. Pode continuar." : `Prazer${nome() ? ", " + nome() : ""}! Para pensar eu uso o Gemini, do Google, que é de graça. Abra o site, crie a chave e copie. Eu pego sozinho.`,
        html: () => temChave ? `<h1>Meu cérebro já está ligado</h1><p>Eu penso com o Gemini, do Google, e a sua chave já está guardada neste PC.</p>` :
          `<h1>Ligue o meu cérebro</h1><p>Eu penso com o Gemini, do Google. É grátis e não pede cartão.</p>
          <ol class="b-passos"><li><b>Abra o site do Google</b><button class="botao" data-site>${ic("link")} Abrir o site</button></li>
            <li><b>Clique em “Criar chave de API”</b><span>Entre com a sua conta Google, se ele pedir.</span></li>
            <li><b>Copie a chave</b><span>Assim que você copiar, eu pego daqui.</span></li></ol>
          <div class="b-pega" role="status"><i></i><span>Esperando você copiar a chave</span></div>
          <details><summary>Prefiro colar</summary><form class="linha-campo"><input class="campo" type="password" placeholder="Cole a chave aqui" aria-label="Chave do Gemini" autocomplete="off"><button class="botao sec">Usar</button></form></details>`,
        livre: () => temChave, pular: "Fazer isso depois",
        ligar(el) {
          if (temChave) return;
          J.api.post("/api/host", { cmd: "vigiar_chave", on: true });
          $("[data-site]", el).onclick = () => J.api.post("/api/abrir", { alvo: "https://aistudio.google.com/apikey" });
          $("form", el).onsubmit = (e) => { e.preventDefault(); const c = $("input", e.target); if (c.value.trim()) this.usar(el, { chave: c.value }); };
        },
        async usar(el, corpo) {
          const p = $(".b-pega", el); if (!p || p.classList.contains("indo")) return;
          p.className = "b-pega indo"; $("span", p).textContent = "Achei! Conferindo com o Google…";
          const r = await J.api.post("/api/comecar", corpo).catch(() => ({}));
          if (!r.ok) { p.className = "b-pega ruim"; $("span", p).textContent = r.erro || "Não consegui guardar. Tente de novo."; return; }
          temChave = true; p.className = "b-pega bom"; $("span", p).textContent = "Funcionou. Meu cérebro está ligado."; $("details", el).hidden = true;
          feito("chave"); dizer("Boa! Agora eu consigo pensar."); setTimeout(() => passo && passo.id === "chave" && proximo(), 2600);
        },
        evento(ev, el) { if (ev.tipo === "chave_copiada" && !temChave) this.usar(el, { copiada: true }); },
        sair() { J.api.post("/api/host", { cmd: "vigiar_chave", on: false }); } },

      { id: "voz", hora: 11, so: () => temChave, cara: "ouvindo", fala: `Agora fala comigo. Aperte ${teclas.join(" e ").replace("Ctrl", "control")}, e pergunte: que horas são?`,
        html: () => `<h1>Agora, fale comigo</h1><p>Aperte estas teclas em qualquer programa e fale normal. Quando você para, eu respondo.</p>
          <div class="b-teclas">${teclas.map((t) => `<kbd>${t}</kbd>`).join("<span>+</span>")}</div>
          <div class="b-ouve"><div class="b-ondas">${"<i></i>".repeat(15)}</div><p data-diz>Experimente: “que horas são?”</p></div>`,
        pular: "Agora não",
        evento(ev, el) {
          const cx = $(".b-ouve", el), t = $("[data-diz]", el);
          if (ev.tipo === "nivel") $(".b-ondas", el).style.setProperty("--n", Math.min(1, ev.v || 0));
          if (ev.tipo !== "ilha") return;
          cx.dataset.m = ev.modo;
          if (ev.modo === "ouvindo") t.textContent = "Estou ouvindo…";
          if (ev.modo === "pensando") t.textContent = ev.texto && ev.texto !== "…" ? `“${ev.texto}”` : "Pensando…";
          if (ev.modo === "falando") { t.textContent = ev.texto; feito("voz"); }
          cena.cara({ ouvindo: "ouvindo", pensando: "pensando", falando: "falando" }[ev.modo] || "feliz");
        } },

      { id: "ilha", hora: 15, fala: "Está vendo eu ali em cima, no meio da tela? Clique em mim e eu guardo esta janela. Clique de novo e eu volto.",
        html: () => `<h1>Eu fico ali em cima</h1><p>No meio do topo da tela. Um clique em mim guarda esta janela, outro clique abre de novo.</p>
          <div class="b-tela"><div class="b-seta">${ic("seta")}</div><div class="b-ilha"><div>${Mascote.svg(d.mascote, "repouso")}</div><i></i></div><div class="b-jan"></div></div>
          <div class="b-pega" role="status"><i></i><span>Clique em mim, lá no topo</span></div>`,
        pular: "Já entendi",
        ligar() { const c = () => J.api.post("/api/ilha", { acao: "cutucar" }); c(); this.t = setInterval(c, 3200); },
        evento(ev, el) {
          if (ev.tipo !== "app") return; const p = $(".b-pega", el);
          if (!ev.aberto) { this.foi = true; clearInterval(this.t); return; }
          if (this.foi) { p.className = "b-pega bom"; $("span", p).textContent = "Isso! É assim que você me chama."; feito("ilha"); }
        },
        sair() { clearInterval(this.t); } },

      { id: "celular", hora: 17.9, cara: "feliz", fala: "Quer me levar no bolso? Aponte a câmera do celular para o código que o app instala.",
        html: () => `<h1>Me leve no celular</h1><div id="b-lig"></div>`, pular: "Depois eu ligo",
        ligar(el) { this.lig = Ligar.montar($("#b-lig", el), { aoLigar: () => { feito("celular"); dizer("Conectado! Agora eu vou com você."); } }); },
        sair() { this.lig && this.lig.sair(); } },

      { id: "fim", hora: null, cara: "conseguiu", fala: () => `Tudo pronto${nome() ? ", " + nome() : ""}. É só pedir.`,
        html: () => `<h1>Tudo pronto${nome() ? ", " + h(nome()) : ""}</h1><p>Você não precisa decorar nada. Peça do seu jeito. Quer começar por uma destas?</p>
          <div class="b-pedidos">${PEDIDOS.map((p) => `<button data-pede="${h(p)}" ${temChave ? "" : "disabled"}>${ic("mic")}<span>${h(p)}</span></button>`).join("")}</div>
          ${temChave ? "" : `<p class="b-falta">Falta só a chave do Gemini para a gente conversar. Você liga quando quiser, no Início.</p>`}`,
        ligar(el) { el.onclick = (e) => { const b = e.target.closest("[data-pede]"); if (b) { fechar(); J.api.post("/api/falar", { texto: b.dataset.pede }); } }; },
        sair() { $(".b-corpo", f).onclick = null; } },
    ];

    const f = document.createElement("div"); f.id = "comeco";
    f.innerHTML = `<div class="b-cena"></div><section class="b-painel" aria-live="polite"><header><div class="b-dia"></div><button class="icone-bt" data-mudo title="Falar em voz alta" aria-pressed="true">${ic("som")}</button></header><div class="b-corpo"></div>
      <footer><button class="link" data-pular></button><span></span><button class="botao sec" data-volta>Voltar</button><button class="botao grande" data-vai>Continuar</button></footer></section>`;
    janela.appendChild(f);
    const corpo = $(".b-corpo", f), vai = $("[data-vai]", f), pular = $("[data-pular]", f), volta = $("[data-volta]", f);
    const cena = Cena.montar($(".b-cena", f), {});
    const visiveis = () => PASSOS.filter((p) => !p.so || p.so());
    const marcos = (nasce) => {
      cena.dados({ funcoes: feitos.map((k) => ({ id: MARCOS[k][0], nome: k, icone: MARCOS[k][1], cor: MARCOS[k][2], meta: { pct: 100 } })) });
      if (nasce) $(`.marco[data-f="${MARCOS[nasce][0]}"]`, f)?.classList.add("nasce");
    };
    function feito(k) { if (!feitos.includes(k)) { feitos.push(k); marcos(k); cena.cara("conseguiu"); setTimeout(() => passo && passo.id === k && cena.cara("feliz"), 1800); } vai.classList.remove("sec"); vai.disabled = false; pular.hidden = true; }

    let relHora;
    function andarHora(ate) {          // o sol anda até a hora do passo novo
      clearInterval(relHora); const de = cena._h ?? 5.4, fim = ate ?? (() => { const a = new Date(); return a.getHours() + a.getMinutes() / 60; })(), t0 = performance.now();
      const reduz = matchMedia("(prefers-reduced-motion: reduce)").matches;
      relHora = setInterval(() => { const k = reduz ? 1 : Math.min(1, (performance.now() - t0) / 1600), e = 1 - (1 - k) ** 3; cena._h = de + (fim - de) * e; cena.dados({ hora: cena._h }); if (k === 1) clearInterval(relHora); }, 40);
    }
    function mostrar(n, lado = 1) {
      if (passo && passo.sair) passo.sair();
      const vs = visiveis(); i = Math.max(0, Math.min(vs.length - 1, n)); passo = vs[i];
      const ult = i === vs.length - 1;
      corpo.innerHTML = passo.html(); corpo.scrollTop = 0; corpo.dataset.passo = passo.id;
      [...corpo.children].forEach((x, k) => x.animate([{ opacity: 0, transform: `translateX(${lado * 26}px)` }, { opacity: 1, transform: "none" }], { duration: 460, delay: 60 + k * 70, easing: "cubic-bezier(.2,.9,.25,1)", fill: "backwards" }));
      const ok = feitos.includes(passo.id) || (passo.livre && passo.livre());
      pular.hidden = !passo.pular || ok; pular.textContent = passo.pular || ""; volta.hidden = i === 0 || ult;
      vai.textContent = ult ? "Ir para o início" : "Continuar"; vai.disabled = passo.id === "chave" && !ok; vai.classList.toggle("sec", !!passo.pular && !ok);
      $(".b-dia", f).innerHTML = vs.map((_, k) => `<i class="${k < i ? "foi" : k === i ? "aqui" : ""}"></i>`).join(""); $(".b-dia", f).setAttribute("aria-label", `Passo ${i + 1} de ${vs.length}`);
      andarHora(passo.hora); cena.cara(passo.cara || "repouso");
      passo.ligar && passo.ligar(corpo);
      dizer(typeof passo.fala === "function" ? passo.fala() : passo.fala);
      if (!denovo) J.api.post("/api/boas", { passo: PASSOS.indexOf(passo), visto: ult });
    }
    async function proximo() {
      if (vai.dataset.indo) return; vai.dataset.indo = 1;
      try { if (passo.antes) await passo.antes(corpo); } finally { delete vai.dataset.indo; }
      if (passo.id === "chave" && temChave && !feitos.includes("chave")) { feitos.push("chave"); marcos("chave"); }
      if (i >= visiveis().length - 1) return fechar();
      aoMudar && aoMudar(); mostrar(i + 1);
    }
    function fechar() {
      if (!aberta) return; if (passo && passo.sair) passo.sair(); clearInterval(relHora); aberta = null;
      J.api.post("/api/boas", { passo: 0, visto: true });
      f.classList.add("saindo"); setTimeout(() => f.remove(), 620); aoSair && aoSair();
    }
    vai.onclick = () => proximo(); volta.onclick = () => mostrar(i - 1, -1);
    pular.onclick = () => proximo();
    $("[data-mudo]", f).onclick = (e) => { mudo = !mudo; const b = e.currentTarget; b.setAttribute("aria-pressed", !mudo); b.classList.toggle("mudo", mudo); if (mudo) J.api.post("/api/host", { cmd: "parar_som" }); };

    cena.dados({ x: .5, chao: .66, largura: 1.02, barcoY: .3, icone: Partes.icone, mascote: d.mascote, clima: {}, hora: 5.4 });
    if (temChave && !denovo) feitos.push("chave"), marcos();
    aberta = { evento: (ev) => passo && passo.evento && passo.evento(ev, corpo), fechar };
    $(".cena-mascote", f).classList.add("chega");
    const inicio = denovo ? 0 : visiveis().indexOf(PASSOS[(d.boas || {}).passo || 0]);
    mostrar(Math.max(0, inicio));
  }
  window.Boas = { abrir, evento: (ev) => aberta && aberta.evento(ev), get aberta() { return !!aberta; } };
})();
