/* App do Jarvis: a janela que sai da ilha. As Configurações ficam em outra janela (config.html). */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const ic = J.icone, h = J.esc;
  const noQt = !/QtWebEngine/.test(navigator.userAgent);
  if (noQt) document.body.classList.add("navegador");

  const S = { d: null, pagina: "inicio", ilha: { modo: "repouso" }, musica: {}, pc: { etapa: -1, pct: 0, arquivo: "" }, grav: {}, mics: null, resumo: {}, desbloqueio: 0 };

  const PAGINAS = [
    { id: "inicio", nome: "Início", icone: "casa" },
    { id: "conversa", nome: "Conversa", icone: "chat", desc: "Escreva ou fale. Eu respondo aqui, na ilha e no celular.", fala: "qual a previsão pra amanhã?" },
    { id: "trabalhos", nome: "Trabalhos", icone: "foguete", desc: "Tudo que está sendo feito por mim ou por outra IA: andamento, perguntas, aprovações e entregas.", fala: "faz um site pra uma pizzaria, escuro e com WhatsApp" },
    { id: "cofre", nome: "Cofre", icone: "cadeado", desc: "Suas senhas ficam no Windows. Eu preencho no site, mas nunca vejo nem repito.", fala: "entra no meu Instagram e vê se tem mensagem" },
    { id: "memoria", nome: "Memória", icone: "rede", desc: "O que eu sei sobre você, ligado como um mapa.", fala: "lembra que meu treino é às 18h" },
    { id: "tarefas", nome: "Tarefas", icone: "lista", desc: "Toque no círculo para concluir.", fala: "cria a tarefa comprar óculos de natação" },
    { id: "lembretes", nome: "Lembretes", icone: "sino", desc: "Eu aviso na ilha e falo na hora certa.", fala: "me lembra de beber água em 20 minutos" },
    { id: "habitos", nome: "Hábitos", icone: "gota", desc: "Pequenas vitórias de hoje.", fala: "marquei mais um copo de água" },
    { id: "timers", nome: "Timers", icone: "relogio", desc: "Conto o tempo e aviso quando acabar.", fala: "põe um timer de 25 minutos" },
    { id: "musica", nome: "Música", icone: "nota", desc: "Controle o que está tocando no Spotify.", fala: "toca uma música / próxima" },
    { id: "copiados", nome: "Copiados", icone: "prancheta", desc: "Sua gaveta de arquivos e tudo que você copiou.", fala: "abre o que eu copiei" },
    { id: "rotinas", nome: "Rotinas", icone: "raio", desc: "Uma frase ou um horário e eu faço várias coisas de uma vez.", fala: "bom dia (roda a rotina)" },
    { id: "meupc", nome: "Meu PC", icone: "monitor", desc: "Vejo o que pesa no seu PC e limpo o que sobra.", fala: "meu PC tá lento, dá uma olhada" },
    { id: "gravar", nome: "Gravar tela", icone: "video", desc: "Grava o que aparece no monitor, direto em Vídeos.", fala: "abre a gravação de tela" },
  ];
  const P = Object.fromEntries(PAGINAS.map((p) => [p.id, p]));

  // ---------------- utilidades ----------------
  const hojeStr = () => new Date().toLocaleDateString("sv-SE");
  const hora = (ts) => new Date(ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  function quandoTxt(ts) {
    const d = new Date(ts * 1000), agora = new Date();
    const min = Math.round((d - agora) / 60000);
    if (min >= 0 && min < 60) return min <= 0 ? "agora" : `em ${min} min`;
    const amanha = new Date(agora); amanha.setDate(agora.getDate() + 1);
    if (d.toDateString() === agora.toDateString()) return "hoje, " + hora(ts);
    if (d.toDateString() === amanha.toDateString()) return "amanhã, " + hora(ts);
    return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }) + ", " + hora(ts);
  }
  const nivelDe = (xp) => { const n = Math.floor(Math.sqrt(xp / 25)) + 1; const a = 25 * (n - 1) ** 2, b = 25 * n ** 2; return { n, frac: (xp - a) / (b - a) }; };
  const abertas = () => S.d.tarefas.filter((t) => !t.feita);
  function voarXP(el, txt) {
    const r = el.getBoundingClientRect(); const s = document.createElement("div");
    s.className = "xp-voa"; s.textContent = txt; s.style.left = r.left + "px"; s.style.top = r.top - 4 + "px";
    document.body.appendChild(s); setTimeout(() => s.remove(), 1000);
  }
  function confirmar(titulo, texto, botao, perigo = true) {
    return new Promise((ok) => {
      const f = document.createElement("div"); f.className = "dialogo-fundo";
      f.innerHTML = `<div class="dialogo" role="dialog"><h3>${h(titulo)}</h3><div class="sub">${texto}</div>
        <div class="botoes"><button class="botao sec" data-r="0">Cancelar</button><button class="botao ${perigo ? "perigo" : ""}" data-r="1">${h(botao)}</button></div></div>`;
      $("#janela").appendChild(f);
      f.addEventListener("click", (e) => { const b = e.target.closest("[data-r]"); if (b || e.target === f) { f.remove(); ok(b && b.dataset.r === "1"); } });
    });
  }
  async function recarregar() { S.d = await J.api.get("/api/estado"); }
  const atalhoTxt = () => ({ "ctrl+space": "Ctrl+Espaço", "ctrl+alt+j": "Ctrl+Alt+J", f9: "F9", pagedown: "PageDown" }[S.d.ajustes.atalho] || "Ctrl+Espaço");
  const abrirConfig = (pagina) => { if (noQt) window.open("config.html" + (pagina ? "?p=" + pagina : ""), "_blank"); else J.api.post("/api/host", { cmd: "abrir_config", pagina: pagina || "" }); };

  // ---------------- janela: abrir e guardar na ilha ----------------
  const janela = $("#janela");
  function origemIlha() {
    const r = janela.getBoundingClientRect();
    return `${(screen.width / 2) - (window.screenX || 0) - r.left}px ${17 - (window.screenY || 0) - r.top}px`;
  }
  let animando = null;
  window.abrirJanela = (pagina) => {
    if (pagina && pagina !== S.pagina) ir(pagina);
    if (animando) animando.cancel();
    janela.style.transformOrigin = origemIlha();
    janela.classList.add("aberta");
    animando = janela.animate([
      { transform: "scale(.11, .045)", opacity: 0, borderRadius: "70px", filter: "blur(12px)" },
      { opacity: 1, offset: .3 },
      { transform: "scale(1)", opacity: 1, borderRadius: "20px", filter: "blur(0)" },
    ], { duration: 640, easing: "cubic-bezier(.18,1.12,.32,1)" });
    $$(".item").forEach((el, i) => el.animate([{ opacity: 0, transform: "translateX(-8px)" }, { opacity: 1, transform: "none" }],
      { duration: 380, delay: 140 + i * 18, easing: "cubic-bezier(.2,.8,.2,1)", fill: "backwards" }));
    setTimeout(posicionarMarcador, 60);
    travaRosto();
    const foco = $(".pergunta input", $("#pagina")); if (foco) setTimeout(() => foco.focus(), 300);
  };
  function guardarNaIlha() {
    if (animando) animando.cancel();
    janela.style.transformOrigin = origemIlha();
    animando = janela.animate([
      { transform: "scale(1)", opacity: 1, borderRadius: "20px", filter: "blur(0)" },
      { opacity: 1, offset: .55 },
      { transform: "scale(.1, .04)", opacity: 0, borderRadius: "70px", filter: "blur(10px)" },
    ], { duration: 360, easing: "cubic-bezier(.55,0,.75,.2)" });
    animando.onfinish = () => { janela.classList.remove("aberta"); J.api.post("/api/host", { cmd: "esconder" }); };
  }
  $("#bt-max").innerHTML = ic("janela"); $("#bt-fechar").innerHTML = ic("minimizar");
  $("#bt-fechar").onclick = guardarNaIlha;
  $("#bt-max").onclick = () => { document.body.classList.toggle("max"); J.api.post("/api/host", { cmd: "maximizar", max: document.body.classList.contains("max") }); };
  $("#arrastar").addEventListener("mousedown", (e) => { if (e.button === 0) J.api.post("/api/host", { cmd: "arrastar" }); });
  $("#arrastar").addEventListener("dblclick", () => $("#bt-max").click());

  // ---------------- proteção com rosto ----------------
  async function travaRosto() {
    if (!S.d || !S.d.rosto || !S.d.rosto.ligado) return;
    if (Date.now() - S.desbloqueio < 15 * 60 * 1000) return;   // vale 15 min
    let f = $("#trava");
    if (!f) {
      f = document.createElement("div"); f.id = "trava"; f.className = "trava";
      janela.appendChild(f);
    }
    f.innerHTML = `<div class="trava-m">${Mascote.svg(S.d.mascote, "ouvindo")}</div><h2>Olhe para a câmera</h2><p class="sub" id="trava-txt">Conferindo se é você…</p>`;
    const r = await J.api.post("/api/rosto", { acao: "desbloquear" });
    if (r.ok) { S.desbloqueio = Date.now(); f.classList.add("saindo"); setTimeout(() => f.remove(), 450); return; }
    f.innerHTML = `<div class="trava-m">${Mascote.svg(S.d.mascote, "triste")}</div><h2>${h(r.motivo || "Não reconheci você")}</h2>
      <p class="sub">O app fica trancado. A ilha continua funcionando.</p><div style="display:flex;gap:8px;margin-top:14px"><button class="botao" id="trava-de-novo">Tentar de novo</button><button class="botao sec" id="trava-fechar">Fechar</button></div>`;
    $("#trava-de-novo").onclick = travaRosto; $("#trava-fechar").onclick = guardarNaIlha;
  }

  // ---------------- lado ----------------
  const ativa = (id) => !S.d.funcoes || S.d.funcoes[id] !== false;
  function montarNav() {
    let html = '<div class="marcador" id="marcador"></div>';
    for (const p of PAGINAS) {
      if (!ativa(p.id)) continue;
      html += `<button class="item" data-p="${p.id}">${ic(p.icone)}<span>${h(p.nome)}</span><b class="contador" data-cont="${p.id}" hidden></b></button>`;
    }
    $("#nav").innerHTML = html;
    $$(".item", $("#nav")).forEach((b) => b.onclick = () => ir(b.dataset.p));
    $("#rodape-nav").innerHTML = `<button class="item" id="ir-config">${ic("engrenagem")}<span>Configurações</span></button>`;
    $("#ir-config").onclick = () => abrirConfig();
    $$(".item").forEach((b) => b.classList.toggle("ativo", b.dataset.p === S.pagina));
    setTimeout(posicionarMarcador, 0);
  }
  function posicionarMarcador() {
    const at = $(`.item[data-p="${S.pagina}"]`), m = $("#marcador");
    if (!at || !m) return;
    m.style.transform = `translateY(${at.offsetTop}px)`; m.style.height = at.offsetHeight + "px";
  }
  function atualizarLado() {
    const d = S.d;
    $("#eu-nome").textContent = d.perfil.assistente || "Jarvis";
    const nv = nivelDe(d.perfil.xp || 0);
    $("#nivel-n").textContent = "Nv " + nv.n; $("#nivel-barra").style.width = Math.round(nv.frac * 100) + "%";
    const cont = { tarefas: abertas().length, lembretes: d.lembretes.filter((l) => !l.avisado).length, timers: d.timers.length,
      habitos: d.habitos.filter((x) => (x.feitos[hojeStr()] || 0) >= x.meta).length + "/" + d.habitos.length };
    $$("[data-cont]").forEach((el) => { const v = cont[el.dataset.cont]; el.hidden = !v || v === 0; el.textContent = v; });
    $("#dica").innerHTML = `Dica: <kbd>${atalhoTxt()}</kbd> para falar com o ${h(d.perfil.assistente || "Jarvis")}`;
  }
  let euMascote;
  function atualizarStatus() {
    const m = S.ilha.modo, st = $("#eu-status");
    const nomes = { ouvindo: "Ouvindo", pensando: "Pensando", falando: "Falando", trabalhando: "Trabalhando", gravando: "Gravando", confirmar: "Esperando você" };
    st.className = "eu-status " + (m === "ouvindo" || m === "gravando" ? "ouvindo" : nomes[m] ? "ocupado" : "");
    $("span", st).textContent = nomes[m] || "Pronto";
    if (euMascote) euMascote.cara({ ouvindo: "ouvindo", pensando: "pensando", falando: "falando" }[m] || "repouso");
    $$(".mic-bt").forEach((b) => b.classList.toggle("ouvindo", m === "ouvindo"));
  }

  // ---------------- navegação ----------------
  let paginaAtual = null;
  function ir(id, extra = {}) {
    if (!P[id] || !ativa(id)) id = "inicio";
    S.pagina = id;
    $$(".item").forEach((b) => b.classList.toggle("ativo", b.dataset.p === id));
    posicionarMarcador();
    if (paginaAtual && paginaAtual.sair) paginaAtual.sair();
    const el = $("#pagina");
    el.className = "pagina entrando" + (PG[id].cheia ? " cheia" : "");
    el.scrollTop = 0;
    paginaAtual = PG[id];
    el.innerHTML = (id === "inicio" ? "" : cab(P[id], PG[id].acoes ? PG[id].acoes() : "")) + PG[id].html(extra);
    PG[id].montar && PG[id].montar(el, extra);
    setTimeout(() => el.classList.remove("entrando"), 340);
  }
  const cab = (p, acoes) => `<div class="cab"><div><h1>${h(p.nome)}</h1><p>${h(p.desc || "")}</p>${p.fala ? `<div class="diga">${ic("mic")}<span>Diga: <b>“${h(p.fala)}”</b></span></div>` : ""}</div><div class="acoes">${acoes || ""}</div></div>`;
  function redesenhar(parte) {
    atualizarLado();
    const pg = paginaAtual; if (!pg) return;
    if (pg.atualizar) return pg.atualizar(parte);
    if (pg.partes && !pg.partes.includes(parte)) return;
    if (document.activeElement && $("#pagina").contains(document.activeElement) && document.activeElement.matches("input,textarea,select")) return;
    const el = $("#pagina"); const y = el.scrollTop;
    el.innerHTML = (S.pagina === "inicio" ? "" : cab(P[S.pagina], pg.acoes ? pg.acoes() : "")) + pg.html({});
    pg.montar && pg.montar(el, {}); el.scrollTop = y;
  }

  // caixa de pergunta (Início e Conversa)
  const caixaPergunta = (ph) => `<form class="pergunta" data-pergunta><input placeholder="${h(ph)}" autocomplete="off" aria-label="Mensagem">
    <button type="button" class="mic-bt ${S.ilha.modo === "ouvindo" ? "ouvindo" : ""}" data-mic title="Falar">${ic("mic")}</button>
    <button class="enviar-bt" title="Enviar">${ic("enviar")}</button></form>`;
  function ligarPergunta(el) {
    $$("[data-pergunta]", el).forEach((f) => {
      f.addEventListener("submit", (e) => {
        e.preventDefault(); const i = $("input", f); const t = i.value.trim(); if (!t) return;
        i.value = ""; J.api.post("/api/falar", { texto: t });
        if (S.pagina === "conversa") PG.conversa.pendente(t);
      });
      $("[data-mic]", f).onclick = () => J.api.post("/api/ouvir", { acao: "comecar" });
    });
  }

  // envios esperando confirmação (WhatsApp / e-mail)
  function pendentesHtml() {
    const ps = (S.d._.pendentes || []);
    const cor = (p) => p.tipo === "whatsapp" ? ["#4BE38B", "#13A04A"] : ["senha", "pagar"].includes(p.qual) ? ["#FFD27A", "#E08A1A"] : p.tipo === "nucleo" ? ["#B9A6FF", "#6E55E0"] : p.tipo === "maos" ? ["#FF9A9D", "#D83A40"] : ["#66D4FF", "#1A8FE0"];
    return ps.map((p) => `<div class="pendente" data-pid="${p.id}"><span class="tile" style="--c1:${cor(p)[0]};--c2:${cor(p)[1]}">${ic(p.icone || (p.tipo === "whatsapp" ? "chat" : p.tipo === "nucleo" ? "foguete" : "email"))}</span>
      <div class="t"><b>${h(p.titulo)}</b><div class="sub">${h(p.resumo)}</div></div>
      <button class="botao sec" data-pend="0">${h(p.nao || "Cancelar")}</button>${p.sempre ? `<button class="botao sec" data-pend="1" data-sempre title="Nunca mais perguntar para este login">Sempre</button>` : ""}<button class="botao verde" data-pend="1">${h(p.sim || "Mandar")}</button></div>`).join("");
  }
  function ligarPendentes(el) {
    el.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-pend]"); if (!b) return;
      const p = b.closest("[data-pid]"); b.disabled = true;
      await J.api.post("/api/pendente", { id: p.dataset.pid, mandar: b.dataset.pend === "1", sempre: "sempre" in b.dataset });
    });
  }
  function atualizarPendentes() { $$("[data-pendentes]").forEach((x) => x.innerHTML = pendentesHtml()); }

  // ================= PÁGINAS =================
  const PG = {};

  // ---------- Início ----------
  PG.inicio = {
    html() {
      const d = S.d, ult = d.conversa.slice(-6);
      return `
      <div class="ola2"><div><h1>Olá, ${h(d.perfil.nome)}!</h1><p>Escreva, fale ou aperte ${atalhoTxt()} para falar com o ${h(d.perfil.assistente)}</p></div>
        <div class="clima-chip" id="clima" hidden></div></div>
      ${d._.tem_chave ? "" : `<div class="aviso-chave">${ic("alerta")} Não achei a chave do Gemini. Coloque a chave grátis (aistudio.google.com/apikey) em <b>dados/chave.txt</b> e eu passo a responder.</div>`}
      ${caixaPergunta(`Escreva ou fale com o ${d.perfil.assistente}…`)}
      <div data-pendentes>${pendentesHtml()}</div>
      <div class="inicio-grade">
        <div class="cartao conv-mini" data-ir="conversa">
          ${ult.length ? `<div class="bolhas">${ult.map((m) => `<div class="bolha ${m.de === "eu" ? "eu" : ""}">${h(m.texto)}</div>`).join("")}</div>`
            : `<div class="vazio">Pergunte qualquer coisa. Por exemplo: “quem me mandou mensagem hoje?” ou “me lembra de beber água em 20 minutos”.</div>`}</div>
        <div class="cartao" id="inicio-musica">${PG.musica.player(true)}</div>
      </div>
      <div class="mini-grade" id="mini-cards">${this.cards()}</div>`;
    },
    cards() {
      const d = S.d, r = S.resumo || {};
      const prox = d.lembretes.filter((l) => !l.avisado).sort((a, b) => a.quando - b.quando);
      const ab = abertas(), feitosH = d.habitos.filter((x) => (x.feitos[hojeStr()] || 0) >= x.meta).length;
      const c = (ir_, cor, icone, n, rot, sub) => `<button class="mini-card" ${ir_}><span class="mini-ic" style="--c:${cor}">${ic(icone)}</span><b class="num">${n}</b><span>${rot}</span>${sub ? `<small>${sub}</small>` : ""}</button>`;
      let html = c('data-ir="lembretes"', "#FF5D62", "sino", prox.length, prox.length === 1 ? "lembrete" : "lembretes", prox[0] ? h(prox[0].texto) + " · " + quandoTxt(prox[0].quando) : "");
      html += c('data-ir="tarefas"', "#FFC44D", "lista", ab.length, ab.length === 1 ? "tarefa" : "tarefas", ab[0] ? h(ab[0].texto) : "");
      html += c('data-ir="habitos"', "#66D4FF", "gota", `${feitosH}/${d.habitos.length}`, "hábitos hoje", "");
      if (r.email) html += c('data-config="conexoes"', "#7AA2FF", "email", r.email.erro ? "!" : r.email.n, "e-mails não lidos", r.email.itens && r.email.itens[0] ? h(r.email.itens[0].de + ": " + r.email.itens[0].assunto) : "");
      if (r.whatsapp && r.whatsapp.instalado) html += c('data-config="conexoes"', "#4BE38B", "chat", r.whatsapp.rodando ? "on" : "off", "WhatsApp", r.whatsapp.esperando ? h(r.whatsapp.esperando.split("\n")[0]) : r.whatsapp.rodando ? "conectado" : "toque para ligar");
      if (r.agenda) html += c('data-config="celular"', "#D58BFF", "calendario", r.agenda.length, "na agenda", r.agenda[0] ? h(r.agenda[0].titulo) + " · " + quandoTxt(r.agenda[0].inicio) : "");
      if (d._.pc) html += c('data-ir="meupc"', "#8D9BFF", "monitor", d._.pc.nota, "saúde do PC", "");
      return html;
    },
    async carregarResumo() {
      try { S.resumo = await J.api.get("/api/resumo"); } catch (_) { return; }
      if (S.pagina !== "inicio") return;
      const m = $("#mini-cards"); if (m) m.innerHTML = this.cards();
      const cl = S.resumo.clima, el = $("#clima");
      if (el && cl && !cl.erro) { el.hidden = false; el.innerHTML = `${ic("sol")}<b class="num">${cl.temp}°</b><span>${h(cl.cidade)} · ${h(cl.ceu)}</span>`; }
    },
    montar(el) {
      ligarPergunta(el); PG.musica.ligar(el); ligarPendentes(el);
      el.addEventListener("click", (e) => {
        const b = e.target.closest("[data-ir]"); if (b) return ir(b.dataset.ir);
        const c = e.target.closest("[data-config]"); if (c) abrirConfig(c.dataset.config);
      });
      const m = $("#mini-cards"); if (m && S.resumo) m.innerHTML = this.cards();
      this.carregarResumo();
    },
    atualizar(parte) {
      if (["tarefas", "habitos", "lembretes", "conversa"].includes(parte)) {
        if (document.activeElement && document.activeElement.matches(".pergunta input")) { const m = $("#mini-cards"); if (m) m.innerHTML = this.cards(); return; }
        const el = $("#pagina"); el.innerHTML = this.html(); this.montar(el);
      }
    },
  };

  // ---------- Rotinas ----------
  const PASSOS = { resumo_dia: "Resumo do dia (tempo, agenda, tarefas, e-mails)", falar: "Falar um texto", abrir: "Abrir app ou site",
    musica: "Música", timer: "Timer", clima: "Dizer o tempo", lembrete: "Criar lembrete" };
  const DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];
  PG.rotinas = {
    acoes: () => `<button class="botao" id="rot-nova">${ic("mais")} Nova rotina</button>`,
    html() { return `<div class="rotinas" id="rotinas"></div>`; },
    gatilhoTxt(r) {
      const g = r.gatilho || {};
      if (g.tipo === "hora") { const d = g.dias || []; const quais = d.length === 7 ? "todo dia" : d.join() === "0,1,2,3,4" ? "dias úteis" : d.map((i) => DIAS[i]).join(", "); return `Às ${g.hora}, ${quais}`; }
      return `Quando você pedir: “${h(S.d.perfil.assistente)}, ${h(r.nome.toLowerCase())}”`;
    },
    passoTxt(p) {
      if (p.tipo === "falar") return `Falar “${h(p.texto || "")}”`;
      if (p.tipo === "abrir") return `Abrir ${h(p.alvo || "")}`;
      if (p.tipo === "musica") return p.cmd === "pausar" ? "Pausar a música" : "Tocar música";
      if (p.tipo === "timer") return `Timer de ${p.minutos || 25} min`;
      if (p.tipo === "lembrete") return `Lembrete: ${h(p.texto || "")}`;
      return PASSOS[p.tipo] || p.tipo;
    },
    preencher() {
      const el = $("#rotinas"); if (!el) return;
      el.innerHTML = S.d.rotinas.map((r) => this.editando === r.id ? this.editor(r) : `<div class="cartao rotina" data-id="${r.id}">
        <div class="rot-topo"><div><b>${h(r.nome)}</b><div class="mini-t">${this.gatilhoTxt(r)}${r.ultima ? " · última vez " + h(r.ultima) : ""}</div></div>
          <button class="alternar ${r.ligada ? "on" : ""}" data-ligar aria-label="Ligar rotina"></button></div>
        <div class="chips" style="margin:12px 0">${(r.passos || []).map((p) => `<span class="chip">${this.passoTxt(p)}</span>`).join("") || '<span class="mini-t">Sem passos ainda.</span>'}</div>
        <div style="display:flex;gap:8px"><button class="botao" data-rodar>${ic("play")} Rodar agora</button><button class="botao sec" data-editar>Editar</button>
          <button class="icone-bt" data-apagar title="Apagar" style="margin-left:auto">${ic("lixo")}</button></div></div>`).join("")
        + (this.editando === "nova" ? this.editor({ id: "", nome: "", ligada: true, gatilho: { tipo: "manual" }, passos: [{ tipo: "falar", texto: "" }] }) : "");
    },
    editor(r) {
      const g = r.gatilho || { tipo: "manual" };
      this.rasc = JSON.parse(JSON.stringify(r));
      return `<div class="cartao rotina editando" data-ed="${r.id || "nova"}">
        <input class="campo" data-f="nome" placeholder="Nome (ex.: Bom dia, Hora de estudar)" value="${h(r.nome)}">
        <div class="linha-campo" style="margin-top:10px;flex-wrap:wrap"><div class="chips"><button class="chip ${g.tipo !== "hora" ? "on" : ""}" data-gat="manual">Quando eu pedir</button><button class="chip ${g.tipo === "hora" ? "on" : ""}" data-gat="hora">Num horário</button></div>
          <span ${g.tipo === "hora" ? "" : "hidden"} data-hora-box style="display:flex;gap:8px;align-items:center"><input class="campo" type="time" data-f="hora" value="${h(g.hora || "07:30")}" style="width:120px">
          <span class="chips">${DIAS.map((d, i) => `<button class="chip ${(g.dias || [0, 1, 2, 3, 4]).includes(i) ? "on" : ""}" data-dia="${i}">${d}</button>`).join("")}</span></span></div>
        <div class="passos-ed" style="margin-top:14px">${(r.passos || []).map((p, i) => this.passoEd(p, i)).join("")}</div>
        <div class="linha-campo" style="margin-top:10px"><select class="campo" data-novo-passo style="max-width:330px"><option value="">+ Adicionar passo…</option>${Object.entries(PASSOS).map(([k, n]) => `<option value="${k}">${n}</option>`).join("")}</select>
          <span style="flex:1"></span><button class="botao sec" data-cancelar>Cancelar</button><button class="botao" data-salvar>Salvar</button></div></div>`;
    },
    passoEd(p, i) {
      let campo = "";
      if (p.tipo === "falar") campo = `<input class="campo" data-p="${i}" data-k="texto" placeholder="O que eu falo" value="${h(p.texto || "")}">`;
      if (p.tipo === "abrir") campo = `<input class="campo" data-p="${i}" data-k="alvo" placeholder="spotify, youtube, whatsapp ou um site" value="${h(p.alvo || "")}">`;
      if (p.tipo === "musica") campo = `<select class="campo" data-p="${i}" data-k="cmd"><option value="tocar" ${p.cmd !== "pausar" ? "selected" : ""}>Tocar</option><option value="pausar" ${p.cmd === "pausar" ? "selected" : ""}>Pausar</option></select>`;
      if (p.tipo === "timer") campo = `<input class="campo" type="number" min="1" data-p="${i}" data-k="minutos" value="${p.minutos || 25}" style="width:100px"><span class="mini-t">minutos</span>`;
      if (p.tipo === "lembrete") campo = `<input class="campo" data-p="${i}" data-k="texto" placeholder="Lembrete" value="${h(p.texto || "")}"><input class="campo" type="number" data-p="${i}" data-k="minutos" value="${p.minutos || 30}" style="width:90px"><span class="mini-t">min</span>`;
      return `<div class="passo-ed"><span class="num mini-t">${i + 1}</span><b>${PASSOS[p.tipo] || p.tipo}</b>${campo}<button class="icone-bt" data-tirar="${i}" title="Tirar">${ic("x")}</button></div>`;
    },
    montar(el) {
      this.preencher();
      $("#rot-nova").onclick = () => { this.editando = "nova"; this.preencher(); };
      el.addEventListener("input", (e) => {
        const t = e.target, r = this.rasc; if (!r) return;
        if (t.dataset.f === "nome") r.nome = t.value;
        if (t.dataset.f === "hora") r.gatilho.hora = t.value;
        if (t.dataset.p) r.passos[+t.dataset.p][t.dataset.k] = t.value;
      });
      el.addEventListener("change", (e) => {
        const t = e.target, r = this.rasc;
        if (t.matches("[data-novo-passo]") && t.value && r) { r.passos.push({ tipo: t.value }); this.reabrir(); }
        if (t.dataset.p && r) r.passos[+t.dataset.p][t.dataset.k] = t.value;
      });
      el.addEventListener("click", async (e) => {
        const t = e.target, card = t.closest("[data-id]"), ed = t.closest("[data-ed]"), r = this.rasc;
        if (card) {
          const id = card.dataset.id, rot = S.d.rotinas.find((x) => x.id === id);
          if (t.closest("[data-rodar]")) { const b = t.closest("[data-rodar]"); b.disabled = true; J.api.post("/api/rotinas", { acao: "rodar", id }); setTimeout(() => b.disabled = false, 2000); }
          if (t.closest("[data-editar]")) { this.editando = id; this.preencher(); }
          if (t.closest("[data-ligar]")) J.api.post("/api/rotinas", { acao: "salvar", rotina: { ...rot, ligada: !rot.ligada } });
          if (t.closest("[data-apagar]") && await confirmar("Apagar esta rotina?", h(rot.nome), "Apagar")) J.api.post("/api/rotinas", { acao: "apagar", id });
        }
        if (ed && r) {
          if (t.closest("[data-gat]")) { r.gatilho.tipo = t.closest("[data-gat]").dataset.gat; if (r.gatilho.tipo === "hora") { r.gatilho.hora = r.gatilho.hora || "07:30"; r.gatilho.dias = r.gatilho.dias || [0, 1, 2, 3, 4]; } this.reabrir(); }
          if (t.closest("[data-dia]")) { const i = +t.closest("[data-dia]").dataset.dia; const ds = new Set(r.gatilho.dias || []); ds.has(i) ? ds.delete(i) : ds.add(i); r.gatilho.dias = [...ds].sort(); this.reabrir(); }
          if (t.closest("[data-tirar]")) { r.passos.splice(+t.closest("[data-tirar]").dataset.tirar, 1); this.reabrir(); }
          if (t.closest("[data-cancelar]")) { this.editando = null; this.rasc = null; this.preencher(); }
          if (t.closest("[data-salvar]")) {
            if (!r.nome.trim()) return $("[data-f=nome]", ed).focus();
            const rot = { ...r }; if (!rot.id) delete rot.id;
            this.editando = null; this.rasc = null;
            await J.api.post("/api/rotinas", { acao: "salvar", rotina: rot });
          }
        }
      });
    },
    reabrir() {
      const r = this.rasc, ed = $("[data-ed]"); if (!ed) return;
      const tmp = document.createElement("div"); tmp.innerHTML = this.editor(r); this.rasc = r;
      ed.replaceWith(tmp.firstElementChild);
    },
    atualizar(parte) { if (parte === "rotinas" && !this.rasc) this.preencher(); },
  };

  // ---------- Conversa ----------
  PG.conversa = {
    cheia: true,
    acoes: () => `<button class="botao sec" id="limpar-conv">${ic("lixo")} Limpar</button>`,
    html() {
      return `<div class="conversa" style="height:calc(100% - 92px)"><div class="rolo" id="rolo"></div><div data-pendentes>${pendentesHtml()}</div>${caixaPergunta("Mensagem para o " + S.d.perfil.assistente + "…")}</div>`;
    },
    bolhas() {
      const rolo = $("#rolo"); if (!rolo) return;
      const c = S.d.conversa;
      if (!c.length) { rolo.innerHTML = `<div class="conversa-vazia"><div class="m">${Mascote.svg(S.d.mascote, "feliz")}</div>Oi, ${h(S.d.perfil.nome)}! Fale comigo por aqui ou pelo microfone.</div>`; return; }
      rolo.innerHTML = c.slice(-80).map((m) => `<div class="bolha ${m.de === "eu" ? "eu" : ""}" title="${hora(m.t)}">${h(m.texto)}</div>`).join("");
      rolo.scrollTop = rolo.scrollHeight;
    },
    pendente(t) {
      const rolo = $("#rolo"); if (!rolo) return;
      $(".conversa-vazia", rolo)?.remove();
      rolo.insertAdjacentHTML("beforeend", `<div class="bolha eu">${h(t)}</div><div class="bolha" id="digitando"><span class="mini-t">pensando…</span></div>`);
      rolo.scrollTop = rolo.scrollHeight;
    },
    montar(el) {
      this.bolhas(); ligarPergunta(el); ligarPendentes(el); setTimeout(() => $(".pergunta input", el)?.focus(), 50);
      $("#limpar-conv").onclick = async () => { if (await confirmar("Limpar a conversa?", "Apaga as mensagens desta tela. O que eu guardei na Memória continua.", "Limpar")) J.api.post("/api/conversa", { acao: "limpar" }); };
    },
    atualizar(parte) { if (parte === "conversa") this.bolhas(); },
  };

  // ---------- Trabalhos (gerente do Claude) ----------
  const ESTADO_TR = { nova: ["Começando", "#A3A5AD"], perguntando: ["Esperando sua resposta", "#FFC44D"], aguardando_sim: ["Esperando seu sim", "#FFC44D"],
    na_fila: ["Na fila", "#A3A5AD"], rodando: ["Trabalhando", "#5CE1FF"], esperando_resposta: ["Tem uma pergunta para você", "#FFC44D"],
    pronta: ["Pronto", "#4BE38B"], falhou: ["Parou com erro", "#FF5D62"], cancelada: ["Cancelado", "#6E7078"] };
  PG.trabalhos = {
    sel: null, est: null, det: null, verPrompt: false, ias: null, quem: "auto",
    nomeQuem(q) { return !q || q === "claude_code" ? "Claude Code" : q === "pc" ? "Eu mesmo, no PC" : q === "auto" ? "Eu escolho quem faz" : ((this.ias || []).find((i) => i.id === q) || {}).nome || q; },
    opcoesQuem() {
      const ids = ["auto", "claude_code", "pc", ...(this.ias || []).filter((i) => i.tipo !== "cli").map((i) => i.id)];
      return ids.map((i) => `<option value="${h(i)}" ${i === this.quem ? "selected" : ""}>${h(this.nomeQuem(i))}</option>`).join("");
    },
    acoes: () => `<button class="botao perigo" id="tr-parar" title="Para tudo que está rodando ou na fila">${ic("x")} Parar tudo</button> <button class="botao sec" id="tr-bat" title="Olhar a fila agora"><button class="botao sec" id="tr-bat" title="Olhar a fila agora">${ic("raio")} Olhar a fila</button>`,
    html() {
      return `<div class="cartao" style="padding:10px 18px"><form id="tr-nova" class="linha-campo" style="padding:4px 0">
        <input class="campo" placeholder="O que é para fazer? (Enter)" maxlength="3000"><select class="campo" id="tr-quem" aria-label="Quem faz" style="width:auto;flex:none">${this.opcoesQuem()}</select><button class="botao">${ic("foguete")} Mandar</button></form></div>
        <div data-pendentes style="margin-top:8px">${pendentesHtml()}</div>
        <div class="tr-grade"><div class="cartao tr-lista" id="tr-lista"><div class="vazio">Carregando…</div></div><div class="cartao tr-det" id="tr-det"></div></div>
        <div class="tr-rodape" id="tr-rodape"></div>`;
    },
    async carregar() {
      try { this.est = await J.api.get("/api/nucleo/estado"); } catch (_) { this.est = null; }
      if (this.est && this.est.erro) this.est = null;
      if (this.sel) { try { this.det = await J.api.get("/api/nucleo/tarefa/" + this.sel); } catch (_) { this.det = null; } }
      if (S.pagina === "trabalhos") this.preencher();
    },
    linha(t) {
      const [rot, cor] = ESTADO_TR[t.estado] || [t.estado, "#A3A5AD"];
      const pct = t.estado === "rodando" ? `<div class="tr-barra"><i style="width:${t.progresso || 0}%"></i></div>` : "";
      return `<button class="tr-item ${this.sel === t.id ? "on" : ""}" data-tr="${t.id}"><span class="tr-ponto" style="--c:${cor}"></span>
        <span class="t"><b>${h(t.titulo || t.ideia)}</b><small>${h(rot)}${t.estado === "rodando" ? " · " + (t.progresso || 0) + "% · " + h(t.passo || "") : ""}${t.quem && t.quem !== "claude_code" ? " · " + h(this.nomeQuem(t.quem)) : ""}${t.origem === "celular" ? " · do celular" : ""}</small>${pct}</span></button>`;
    },
    detalhe(t) {
      if (!t) return `<div class="vazio">Escolha um trabalho na lista. Os trabalhos novos chegam por voz, por aqui ou pelo celular.</div>`;
      const [rot, cor] = ESTADO_TR[t.estado] || [t.estado, "#A3A5AD"];
      const e = t.entrega || {};
      let html = `<div class="tr-cab"><span class="tr-ponto" style="--c:${cor}"></span><div><h3>${h(t.titulo || "")}</h3><small>${h(rot)} · ${h(this.nomeQuem(t.quem))} · ${quandoTxt(t.criada)}${t.custo ? ` · US$ ${t.custo.toFixed(2)}` : ""}</small></div></div>`;
      html += `<p class="tr-ideia">“${h(t.ideia || "")}”</p>`;
      if (t.estado === "rodando") html += `<div class="tr-barra grande"><i style="width:${t.progresso || 0}%"></i></div><p class="mini-t">${h(t.passo || "")}</p>`;
      if ((t.todos || []).length) html += `<ul class="tr-todos">${t.todos.map((x) => `<li class="${x.estado}">${h(x.texto)}</li>`).join("")}</ul>`;
      const perg = t.estado === "perguntando" ? (t.perguntas || []).join(" ") : t.estado === "esperando_resposta" ? t.pergunta_claude : "";
      if (perg) html += `<form class="tr-resp" data-resp="${t.id}"><b>${t.estado === "perguntando" ? "Antes de mandar:" : t.quem && t.quem !== "claude_code" ? "Preciso saber:" : "O Claude perguntou:"}</b> ${h(perg)}
        <div class="linha-campo" style="margin-top:8px"><input class="campo" placeholder="Sua resposta…"><button class="botao">${ic("enviar")} Responder</button></div></form>`;
      if (t.erro) html += `<div class="aviso-chave">${ic("alerta")} ${h(t.erro)}</div>`;
      if (t.estado === "pronta") {
        html += `<div class="tr-entrega">${e.resumo ? `<pre>${h(e.resumo)}</pre>` : ""}<div class="tr-bts">
          ${e.previa ? `<button class="botao" data-abrir="${h(e.previa)}">${ic("olho")} Ver prévia</button>` : ""}
          ${(e.links || []).map((l) => `<button class="botao" data-abrir="${h(l)}">${ic("link")} ${h(l.replace(/^https?:\/\//, "").slice(0, 38))}</button>`).join("")}
          ${e.pasta ? `<button class="botao sec" data-abrir="${h(e.pasta)}">${ic("pasta")} Abrir pasta</button>` : ""}
          ${e.zip ? `<button class="botao sec" data-abrir="${h(e.zip)}">${ic("baixar")} Zip (${e.arquivos} arquivos)</button>` : ""}</div></div>`;
      }
      const bts = [];
      if (["rodando", "na_fila", "aguardando_sim", "perguntando", "esperando_resposta", "nova"].includes(t.estado)) bts.push(`<button class="botao sec" data-cancelar="${t.id}">${ic("x")} Cancelar</button>`);
      if (["falhou", "cancelada", "pronta"].includes(t.estado)) bts.push(`<button class="botao sec" data-retomar="${t.id}">${ic("voltar")} ${t.estado === "pronta" ? "Continuar" : "Tentar de novo"}</button>`);
      if (t.prompt) bts.push(`<button class="botao sec" data-prompt>${ic("arquivo")} ${this.verPrompt ? "Esconder" : "Ver"} o prompt</button>`);
      html += `<div class="tr-bts">${bts.join("")}</div>`;
      if (this.verPrompt && t.prompt) html += `<pre class="tr-prompt">${h(t.prompt)}</pre>${(t.suposicoes || []).length ? `<p class="mini-t">Supus: ${h(t.suposicoes.join("; "))}</p>` : ""}`;
      if ((t.registro || []).length) html += `<details class="tr-reg"><summary>Registro deste trabalho</summary>${t.registro.slice(0, 30).map((l) => `<div><small>${hora(l.ts)}</small> ${h(l.tipo)} — ${h(l.texto || "")}</div>`).join("")}</details>`;
      return html;
    },
    preencher() {
      const L = $("#tr-lista"), D = $("#tr-det"), R = $("#tr-rodape"); if (!L) return;
      if (!this.est) { L.innerHTML = `<div class="vazio">O núcleo do Jarvis está desligando ou ligando. Tento de novo em alguns segundos.</div>`; D.innerHTML = ""; return; }
      const ts = this.est.tarefas || [];
      L.innerHTML = ts.length ? ts.map((t) => this.linha(t)).join("") : `<div class="vazio">Nenhum trabalho ainda. Diga “Jarvis, faz um site…” ou escreva acima.</div>`;
      const t = this.det && this.det.id === this.sel ? this.det : ts.find((x) => x.id === this.sel);
      D.innerHTML = this.detalhe(t);
      const o = this.est.orcamento || {};
      R.innerHTML = `<span>${ic("chip")} Orçamento de ${h(o.mes || "")}: <b>US$ ${(o.gasto || 0).toFixed(2)}</b> de US$ ${(o.limite || 0).toFixed(2)} (${o.pct || 0}%)</span>
        <span>Limite: <input class="campo" id="tr-limite" type="number" min="0" step="1" value="${o.limite || 0}" style="width:80px"> US$</span>
        <label class="tr-chk"><input type="checkbox" id="tr-confirmar" ${this.est.config && this.est.config.confirmar_inicio ? "checked" : ""}> Pedir meu sim antes de começar</label>
        <span class="mini-t">Projetos novos em ${h(this.est.pasta_projetos || "")}</span>`;
    },
    montar(el) {
      ligarPendentes(el);
      this.carregar();
      this.t = setInterval(() => this.carregar(), 4000);
      $("#tr-nova").onsubmit = async (e) => {
        e.preventDefault(); const i = $("input", e.target); const v = i.value.trim(); if (!v) return;
        i.value = ""; const r = await J.api.post("/api/nucleo/portao", { texto: v, origem: "pc", quem: this.quem });
        if (r.tarefa) { this.sel = r.tarefa.id; this.carregar(); }
      };
      const q = $("#tr-quem"); q.onchange = () => { this.quem = q.value; };
      if (!this.ias) J.api.get("/api/nucleo/ias").then((r) => { this.ias = r.ias || []; const s = $("#tr-quem"); if (s) s.innerHTML = this.opcoesQuem(); this.preencher(); }).catch(() => {});
      $("#tr-parar").onclick = async () => { if (await confirmar("Parar tudo agora?", "Tudo que está rodando ou na fila é cancelado. Dá para tentar de novo depois.", "Parar tudo")) { await J.api.post("/api/nucleo/parar", {}); this.carregar(); } };
      $("#tr-bat").onclick = () => J.api.post("/api/nucleo/batimento", {}).then(() => this.carregar());
      el.addEventListener("click", async (e) => {
        const it = e.target.closest("[data-tr]"); if (it) { this.sel = it.dataset.tr; this.verPrompt = false; this.det = null; this.preencher(); return this.carregar(); }
        const ab = e.target.closest("[data-abrir]"); if (ab) return J.api.post("/api/nucleo/abrir", { alvo: ab.dataset.abrir });
        const c = e.target.closest("[data-cancelar]"); if (c && await confirmar("Cancelar este trabalho?", "Se já estiver em andamento, eu paro agora.", "Cancelar")) { await J.api.post(`/api/nucleo/tarefa/${c.dataset.cancelar}/cancelar`, {}); return this.carregar(); }
        const rt = e.target.closest("[data-retomar]"); if (rt) { await J.api.post(`/api/nucleo/tarefa/${rt.dataset.retomar}/retomar`, {}); return this.carregar(); }
        if (e.target.closest("[data-prompt]")) { this.verPrompt = !this.verPrompt; this.preencher(); }
      });
      el.addEventListener("submit", async (e) => {
        const f = e.target.closest("[data-resp]"); if (!f) return; e.preventDefault();
        const i = $("input", f); if (!i.value.trim()) return;
        await J.api.post(`/api/nucleo/tarefa/${f.dataset.resp}/responder`, { texto: i.value.trim() }); i.value = ""; this.carregar();
      });
      el.addEventListener("change", (e) => {
        if (e.target.id === "tr-limite") J.api.post("/api/nucleo/orcamento", { limite: Number(e.target.value) || 0 }).then(() => this.carregar());
        if (e.target.id === "tr-confirmar") J.api.post("/api/nucleo/config", { confirmar_inicio: e.target.checked }).then(() => this.carregar());
      });
    },
    sair() { clearInterval(this.t); },
    atualizar(parte) { if (parte === "nucleo") this.carregar(); },
  };

  // ---------- Cofre ----------
  const NIVEIS = { perguntar: ["Perguntar sempre", "Peço o seu sim a cada trabalho."], uma_vez: ["Permitir uma vez", "O próximo trabalho entra direto; depois volto a perguntar."], regra: ["Regra", "Entro sem perguntar."] };
  PG.cofre = {
    d: null, ias: [], aba: "logins", msg: "",
    acoes: () => `<button class="botao sec" id="cf-revogar" title="Todos os logins voltam a perguntar">${ic("cadeado")} Voltar tudo a perguntar</button>`,
    html() {
      return `<div class="chips" style="margin-bottom:10px">${[["logins", "Logins"], ["ias", "IAs e contas"], ["usos", "Onde usei"]].map(([i, n]) => `<button class="chip ${this.aba === i ? "on" : ""}" data-cf-aba="${i}">${n}</button>`).join("")}</div>
        <div data-pendentes>${pendentesHtml()}</div><div id="cf-corpo"></div>`;
    },
    login(l) {
      const pag = l.categoria === "pagamento";
      return `<div class="linha cf-login" data-login="${l.id}"><span class="tile" style="--c1:${pag ? "#FFD27A" : "#8FE8FF"};--c2:${pag ? "#E08A1A" : "#1A8FE0"}">${ic("cadeado")}</span>
        <div class="t"><div>${h(l.nome)}</div><div class="mini-t">${h(l.usuario)} · ${h(l.site)}${l.usado ? " · usei " + quandoTxt(l.usado) : ""}</div></div>
        ${pag ? `<span class="mini-t" style="max-width:190px;text-align:right">Envolve dinheiro: pergunto toda vez, sem exceção.</span>`
          : `<select class="campo" data-nivel aria-label="Quando posso usar" style="width:auto">${Object.entries(NIVEIS).map(([k, v]) => `<option value="${k}" title="${h(v[1])}" ${l.nivel === k ? "selected" : ""}>${v[0]}</option>`).join("")}</select>`}
        <button class="icone-bt" data-cf-apagar title="Apagar do cofre">${ic("lixo")}</button></div>`;
    },
    corpo() {
      const d = this.d;
      if (!d) return `<div class="vazio">O núcleo está ligando. Tento de novo em alguns segundos.</div>`;
      if (this.aba === "logins") return `<div class="cartao" style="padding:12px 18px"><form id="cf-form" class="cf-form" autocomplete="off">
          <input class="campo" name="site" placeholder="Site (instagram.com)" required><input class="campo" name="usuario" placeholder="E-mail ou usuário" autocomplete="off" required>
          <input class="campo" name="senha" type="password" placeholder="Senha" autocomplete="new-password" required>
          <label class="tr-chk"><input type="checkbox" name="dinheiro"> Envolve dinheiro</label><button class="botao">${ic("mais")} Guardar</button></form>
          <div class="mini-t" id="cf-msg">${h(this.msg || "A senha vai direto para o Gerenciador de Credenciais do Windows. Não aparece aqui, no celular nem para a IA.")}</div></div>
        <div class="cartao lista" style="margin-top:10px;padding:4px 18px">${d.logins.length ? d.logins.map((l) => this.login(l)).join("") : `<div class="vazio">Nenhum login guardado. Também dá para só entrar na conta uma vez, em “IAs e contas”: eu continuo logado.</div>`}</div>`;
      if (this.aba === "usos") return `<div class="cartao lista" style="padding:4px 18px">${d.usos.length ? d.usos.map((u) => `<div class="linha"><div class="t"><div>${h(u.nome)}</div><div class="mini-t">${h(u.usuario)}${u.para ? " · para: " + h(u.para) : ""}</div></div><span class="mini-t">${quandoTxt(u.ts)}</span></div>`).join("") : `<div class="vazio">Ainda não usei nenhuma senha.</div>`}</div>`;
      return `<div class="cartao" style="padding:12px 18px"><form id="cf-entrar" class="linha-campo"><input class="campo" name="url" placeholder="Site para entrar uma vez (ex.: notion.so)" required><button class="botao">${ic("link")} Abrir para eu entrar</button></form>
          <div class="mini-t" style="margin-top:6px">Abre um Chrome só do Jarvis. Você entra na conta, fecha a janela e eu fico logado.</div></div>
        <div class="cartao lista" style="margin-top:10px;padding:4px 18px">${this.ias.map((i) => `<div class="linha"><div class="t"><div>${h(i.nome)}</div><div class="mini-t">${h(i.bom_para)}</div></div>${i.tipo === "web" ? `<button class="botao sec" data-ia="${h(i.id)}">Entrar na conta</button>` : `<span class="mini-t">no PC</span>`}</div>`).join("")}</div>
        <div class="cartao" style="margin-top:10px;padding:12px 18px"><b>Ensinar outra IA</b><form id="cf-ia" class="cf-form" style="margin-top:8px"><input class="campo" name="nome" placeholder="Nome (Kimi)" required><input class="campo" name="endereco" placeholder="Endereço (kimi.com)" required><input class="campo" name="bom_para" placeholder="Boa para… (textos longos)"><button class="botao">${ic("mais")} Ensinar</button></form></div>
        <div class="mini-t" style="margin-top:8px">${h(this.msg)}</div>`;
    },
    preencher() { const c = $("#cf-corpo"); if (c && !(c.contains(document.activeElement) && /INPUT/.test(document.activeElement.tagName))) c.innerHTML = this.corpo(); },
    async carregar(forca) {
      try { const [d, i] = await Promise.all([J.api.get("/api/nucleo/cofre"), J.api.get("/api/nucleo/ias")]); this.d = d.logins ? d : null; this.ias = i.ias || []; } catch (_) { this.d = null; }
      if (S.pagina !== "cofre") return;
      if (forca && $("#cf-corpo")) $("#cf-corpo").innerHTML = this.corpo(); else this.preencher();
    },
    async mandar(rota, corpo, ok) {
      const r = await J.api.post("/api/nucleo/" + rota, corpo);
      this.msg = r.ok ? (r.texto || ok || "") : (r.erro || "Não deu certo."); await this.carregar(true); return r;
    },
    montar(el) {
      this.msg = ""; this.preencher(); this.carregar(); ligarPendentes(el);
      $("#cf-revogar").onclick = () => this.mandar("cofre", { acao: "revogar" }, "Pronto: volto a perguntar em todos.");
      el.addEventListener("click", async (e) => {
        const a = e.target.closest("[data-cf-aba]"); if (a) { this.aba = a.dataset.cfAba; this.msg = ""; $$("[data-cf-aba]", el).forEach((x) => x.classList.toggle("on", x === a)); $("#cf-corpo").innerHTML = this.corpo(); return; }
        const x = e.target.closest("[data-cf-apagar]"); if (x && await confirmar("Apagar este login?", "A senha sai do Windows. Não dá para desfazer.", "Apagar")) return this.mandar("cofre", { acao: "apagar", id: x.closest("[data-login]").dataset.login }, "Apagado.");
        const i = e.target.closest("[data-ia]"); if (i) return this.mandar("ias", { acao: "entrar", id: i.dataset.ia });
      });
      el.addEventListener("change", (e) => { const s = e.target.closest("[data-nivel]"); if (s) this.mandar("cofre", { acao: "nivel", id: s.closest("[data-login]").dataset.login, nivel: s.value }, NIVEIS[s.value][1]); });
      el.addEventListener("submit", (e) => {
        const f = e.target; if (!/^cf-/.test(f.id)) return; e.preventDefault();
        const v = Object.fromEntries(new FormData(f)); f.reset(); document.activeElement.blur();
        if (f.id === "cf-form") this.mandar("cofre", { acao: "guardar", site: v.site, usuario: v.usuario, senha: v.senha, categoria: v.dinheiro ? "pagamento" : "comum" }, "Guardado no Windows.");
        if (f.id === "cf-entrar") this.mandar("ias", { acao: "entrar", url: v.url });
        if (f.id === "cf-ia") this.mandar("ias", { acao: "aprender", ...v }, "Aprendi. Já dá para mandar trabalho para ela.");
      });
    },
    atualizar(parte) { if (parte === "nucleo") this.carregar(); },
  };

  // ---------- Tarefas ----------
  PG.tarefas = {
    acoes: () => `<button class="botao sec" id="limpar-feitas">${ic("lixo")} Tirar concluídas</button>`,
    html() {
      return `<div class="cartao" style="padding:10px 18px 8px"><form id="nova-tarefa" class="linha-campo" style="padding:6px 0 10px">
        <input class="campo" placeholder="Nova tarefa… (Enter para adicionar)" maxlength="200"><button class="botao">${ic("mais")} Adicionar</button></form>
        <div class="lista" id="lista-t"></div></div>
        <button class="recolher" id="ver-feitas"></button><div class="cartao" id="lista-feitas" hidden style="padding:6px 18px;margin-top:8px"></div>`;
    },
    linha(t) {
      const velho = !t.feita && t.criada && (Date.now() / 1000 - t.criada) > 7 * 86400;
      return `<div class="linha ${t.feita ? "feita" : ""}" data-id="${t.id}">
        <button class="circ ${t.feita ? "on" : ""}" data-alt aria-label="Concluir"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></button>
        <div class="t"><div>${h(t.texto)}</div><div class="mini-t ${velho ? "atrasado" : ""}">${velho ? "parada há mais de uma semana" : "criada " + quandoTxt(t.criada).replace("em ", "")}</div></div>
        <div class="acoes-l"><button class="icone-bt" data-apagar title="Apagar">${ic("lixo")}</button></div></div>`;
    },
    preencher() {
      const ab = abertas(), fe = S.d.tarefas.filter((t) => t.feita);
      $("#lista-t").innerHTML = ab.length ? ab.map(this.linha).join("") : `<div class="vazio">Tudo feito. Escreva acima ou diga “Jarvis, anota comprar pão”.</div>`;
      $("#ver-feitas").innerHTML = fe.length ? `${ic(this.verFeitas ? "menos" : "mais")} Concluídas (${fe.length})` : "";
      $("#lista-feitas").hidden = !this.verFeitas || !fe.length;
      $("#lista-feitas").innerHTML = fe.slice(0, 50).map(this.linha).join("");
    },
    montar(el) {
      this.preencher();
      $("#nova-tarefa").onsubmit = (e) => { e.preventDefault(); const i = $("input", e.target); if (i.value.trim()) J.api.post("/api/tarefas", { acao: "nova", texto: i.value.trim() }); i.value = ""; };
      $("#ver-feitas").onclick = () => { this.verFeitas = !this.verFeitas; this.preencher(); };
      $("#limpar-feitas").onclick = () => J.api.post("/api/tarefas", { acao: "limpar_feitas" });
      el.addEventListener("click", (e) => {
        const l = e.target.closest(".linha"); if (!l) return;
        if (e.target.closest("[data-alt]")) {
          const b = e.target.closest("[data-alt]"); const vira = !b.classList.contains("on");
          b.classList.toggle("on", vira); l.classList.toggle("feita", vira);
          if (vira) voarXP(b, "+10 XP");
          setTimeout(() => J.api.post("/api/tarefas", { acao: "alternar", id: l.dataset.id }), vira ? 420 : 0);
        }
        if (e.target.closest("[data-apagar]")) { l.style.opacity = .3; J.api.post("/api/tarefas", { acao: "apagar", id: l.dataset.id }); }
      });
    },
    atualizar(parte) { if (parte === "tarefas") this.preencher(); },
  };

  // ---------- Lembretes ----------
  PG.lembretes = {
    html() {
      const rapidos = [["Em 10 min", 10], ["Em 30 min", 30], ["Em 1 hora", 60], ["Hoje 20h", "20"], ["Amanhã 9h", "a9"]];
      return `<div class="cartao"><form id="novo-lemb" class="grade">
        <div class="linha-campo"><input class="campo" id="lemb-txt" placeholder="Do que eu te lembro? (ex.: tomar o remédio)" maxlength="160">
          <input class="campo" id="lemb-quando" type="datetime-local" style="width:230px"></div>
        <div class="linha-campo" style="justify-content:space-between"><div class="chips">${rapidos.map(([n, v]) => `<button type="button" class="chip" data-r="${v}">${n}</button>`).join("")}</div>
          <button class="botao">${ic("sino")} Lembrar</button></div></form></div>
        <h3 style="font:600 14px var(--titulo);margin:22px 0 6px">Próximos</h3><div class="lista" id="lemb-prox"></div>
        <h3 style="font:600 14px var(--titulo);margin:22px 0 6px;color:var(--texto-3)">Já avisados</h3><div class="lista" id="lemb-velhos"></div>`;
    },
    preencher() {
      const ls = S.d.lembretes.slice().sort((a, b) => a.quando - b.quando);
      const linha = (l) => `<div class="linha" data-id="${l.id}"><span class="tile" style="--c1:${l.avisado ? "#5d6370" : "#FF7FA0"};--c2:${l.avisado ? "#3a3f48" : "#E0245E"}">${ic("sino")}</span>
        <div class="t"><div>${h(l.texto)}</div><div class="mini-t">${quandoTxt(l.quando)}</div></div>
        <div class="acoes-l"><button class="icone-bt" data-apagar title="Apagar">${ic("lixo")}</button></div></div>`;
      const prox = ls.filter((l) => !l.avisado), velhos = ls.filter((l) => l.avisado).reverse().slice(0, 20);
      $("#lemb-prox").innerHTML = prox.map(linha).join("") || `<div class="vazio">Nenhum lembrete marcado.</div>`;
      $("#lemb-velhos").innerHTML = velhos.map(linha).join("") || `<div class="vazio">—</div>`;
    },
    montar(el) {
      this.preencher();
      let escolhido = null;
      $$("[data-r]", el).forEach((b) => b.onclick = () => {
        $$("[data-r]", el).forEach((x) => x.classList.toggle("on", x === b));
        const v = b.dataset.r, d = new Date();
        if (v === "20") d.setHours(20, 0, 0, 0); else if (v === "a9") { d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); } else d.setMinutes(d.getMinutes() + Number(v));
        escolhido = d; const loc = new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); $("#lemb-quando").value = loc;
      });
      $("#novo-lemb").onsubmit = (e) => {
        e.preventDefault(); const t = $("#lemb-txt").value.trim(); if (!t) return $("#lemb-txt").focus();
        const v = $("#lemb-quando").value; const q = v ? new Date(v) : escolhido || new Date(Date.now() + 600000);
        J.api.post("/api/lembretes", { acao: "novo", texto: t, quando: q.getTime() / 1000 });
        $("#lemb-txt").value = ""; $("#lemb-quando").value = ""; $$("[data-r]", el).forEach((x) => x.classList.remove("on"));
      };
      el.addEventListener("click", (e) => { const b = e.target.closest("[data-apagar]"); if (b) J.api.post("/api/lembretes", { acao: "apagar", id: b.closest(".linha").dataset.id }); });
      clearInterval(this.t); this.t = setInterval(() => this.preencher(), 30000);
    },
    sair() { clearInterval(this.t); },
    atualizar(parte) { if (parte === "lembretes") this.preencher(); },
  };

  // ---------- Hábitos ----------
  const CORES_H = { gota: "#66D4FF", livro: "#FFC44D", raio: "#B8F060", estrela: "#D58BFF", alvo: "#FF7FA0", nota: "#4BE38B" };
  PG.habitos = {
    html() {
      return `<div class="habitos" id="habitos"></div>
      <div class="cartao" style="margin-top:14px"><h3>${ic("mais")} Novo hábito</h3><form id="novo-hab" class="linha-campo">
        <input class="campo" id="hab-nome" placeholder="Nome (ex.: Alongar)" maxlength="40">
        <input class="campo" id="hab-meta" type="number" min="1" max="50" value="1" style="width:90px" title="Quantas vezes por dia">
        <input class="campo" id="hab-un" placeholder="vez" style="width:110px" maxlength="16">
        <select class="campo" id="hab-ic" style="width:130px" title="Ícone do hábito">${Object.keys(CORES_H).map((k) => `<option value="${k}">${({ gota: "Água", livro: "Leitura", raio: "Energia", estrela: "Meta", alvo: "Foco", sol: "Manhã", lua: "Sono", nota: "Música", ok: "Feito" })[k] || k}</option>`).join("")}</select>
        <button class="botao">Criar</button></form></div>`;
    },
    preencher() {
      const hoje = new Date();
      $("#habitos").innerHTML = S.d.habitos.map((x) => {
        const f = x.feitos[hojeStr()] || 0, frac = Math.min(1, f / x.meta), C = 2 * Math.PI * 46, cor = CORES_H[x.icone] || "var(--acento)";
        const semana = [...Array(7)].map((_, i) => { const d = new Date(hoje); d.setDate(hoje.getDate() - 6 + i); const k = d.toLocaleDateString("sv-SE"); return `<i class="${(x.feitos[k] || 0) >= x.meta ? "on" : ""}" title="${d.toLocaleDateString("pt-BR", { weekday: "short" })}"></i>`; }).join("");
        return `<div class="cartao habito" data-id="${x.id}" style="--cor:${cor}">
          <button class="icone-bt" data-apagar title="Apagar hábito" style="position:absolute;right:10px;top:10px">${ic("lixo")}</button>
          <div class="anel"><svg viewBox="0 0 112 112"><circle class="fundo-a" cx="56" cy="56" r="46"/><circle class="frente" cx="56" cy="56" r="46" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - frac)}"/></svg>
            <div class="centro"><div><b>${f}</b><div class="mini-t">de ${x.meta}</div></div></div></div>
          <div style="font:600 15px var(--titulo);display:flex;gap:6px;align-items:center">${ic(x.icone)} ${h(x.nome)}</div>
          <div class="mini-t">${frac >= 1 ? "Feito hoje!" : `${x.meta - f} ${h(x.unidade)} faltando`}</div>
          <div class="semana">${semana}</div>
          <div class="passos"><button class="icone-bt" data-menos title="Tirar um" style="background:var(--cartao-2)">${ic("menos")}</button>
            <button class="botao" data-mais style="background:${cor};color:#0b0c0f">${ic("mais")} Marcar</button></div></div>`;
      }).join("");
    },
    montar(el) {
      this.preencher();
      el.addEventListener("click", (e) => {
        const c = e.target.closest(".habito"); if (!c) return;
        if (e.target.closest("[data-mais]")) { voarXP(e.target.closest("[data-mais]"), "+1"); J.api.post("/api/habitos", { acao: "mais", id: c.dataset.id }); }
        if (e.target.closest("[data-menos]")) J.api.post("/api/habitos", { acao: "menos", id: c.dataset.id });
        if (e.target.closest("[data-apagar]")) confirmar("Apagar este hábito?", "O histórico dele some junto.", "Apagar").then((ok) => ok && J.api.post("/api/habitos", { acao: "apagar", id: c.dataset.id }));
      });
      $("#novo-hab").onsubmit = (e) => {
        e.preventDefault(); const n = $("#hab-nome").value.trim(); if (!n) return $("#hab-nome").focus();
        J.api.post("/api/habitos", { acao: "novo", nome: n, meta: $("#hab-meta").value, unidade: $("#hab-un").value.trim() || "vez", icone: $("#hab-ic").value });
        $("#hab-nome").value = "";
      };
    },
    atualizar(parte) { if (parte === "habitos") this.preencher(); },
  };

  // ---------- Timers ----------
  PG.timers = {
    html() {
      return `<div class="cartao"><div class="linha-campo" style="flex-wrap:wrap">
        <div class="chips">${[1, 5, 10, 15, 25, 45].map((m) => `<button class="chip" data-min="${m}">${m} min</button>`).join("")}</div>
        <span style="flex:1"></span><input class="campo" id="t-nome" placeholder="Nome (opcional)" style="width:170px">
        <input class="campo" id="t-min" type="number" min="1" max="600" placeholder="min" style="width:80px"><button class="botao" id="t-ir">${ic("play")} Começar</button></div></div>
        <div class="timers" id="timers" style="margin-top:14px"></div>`;
    },
    preencher() {
      const ts = S.d.timers;
      $("#timers").innerHTML = ts.length ? ts.map((t) => `<div class="cartao" data-id="${t.id}" style="display:flex;gap:16px;align-items:center">
        <div class="anel" style="width:84px;height:84px;margin:0"><svg viewBox="0 0 112 112"><circle class="fundo-a" cx="56" cy="56" r="46"/><circle class="frente" data-anel cx="56" cy="56" r="46" stroke-dasharray="${2 * Math.PI * 46}" style="--cor:#FF9A70;transition:none"/></svg></div>
        <div style="flex:1"><div class="mini-t">${h(t.nome)}</div><div class="timer-n" data-n>--:--</div></div>
        <div style="display:flex;flex-direction:column;gap:4px"><button class="icone-bt" data-pausa title="${t.pausado == null ? "Pausar" : "Continuar"}">${ic(t.pausado == null ? "pausa" : "play")}</button>
        <button class="icone-bt" data-apagar title="Cancelar">${ic("x")}</button></div></div>`).join("")
        : `<div class="vazio">Nenhum timer rodando. Escolha um tempo acima ou diga “Jarvis, timer de 10 minutos”.</div>`;
      this.tique();
    },
    tique() {
      const C = 2 * Math.PI * 46;
      for (const t of S.d.timers) {
        const el = $(`[data-id="${t.id}"]`, $("#timers")); if (!el) continue;
        const resta = t.pausado != null ? t.pausado : Math.max(0, t.fim - Date.now() / 1000);
        const s = Math.ceil(resta); const hh = Math.floor(s / 3600), mm = Math.floor(s % 3600 / 60), ss = s % 60;
        $("[data-n]", el).textContent = (hh ? hh + ":" + String(mm).padStart(2, "0") : String(mm).padStart(2, "0")) + ":" + String(ss).padStart(2, "0");
        $("[data-anel]", el).style.strokeDashoffset = C * (1 - resta / t.total);
      }
    },
    montar(el) {
      this.preencher();
      const ir_ = (min) => J.api.post("/api/timers", { acao: "novo", segundos: Math.round(min * 60), nome: $("#t-nome").value.trim() || `${min} min` });
      $$("[data-min]", el).forEach((b) => b.onclick = () => ir_(Number(b.dataset.min)));
      $("#t-ir").onclick = () => { const m = Number($("#t-min").value); if (m > 0) ir_(m); else $("#t-min").focus(); };
      el.addEventListener("click", (e) => {
        const c = e.target.closest("[data-id]"); if (!c) return;
        const t = S.d.timers.find((x) => x.id === c.dataset.id);
        if (e.target.closest("[data-pausa]")) J.api.post("/api/timers", { acao: t && t.pausado == null ? "pausar" : "retomar", id: c.dataset.id });
        if (e.target.closest("[data-apagar]")) J.api.post("/api/timers", { acao: "apagar", id: c.dataset.id });
      });
      clearInterval(this.t); this.t = setInterval(() => this.tique(), 250);
    },
    sair() { clearInterval(this.t); },
    atualizar(parte) { if (parte === "timers") this.preencher(); },
  };

  // ---------- Memória (mapa) ----------
  const GRUPOS = { pessoas: ["Pessoas", "#FF7FA0"], gostos: ["Gostos", "#FFC44D"], trabalho: ["Trabalho", "#66D4FF"], saude: ["Saúde", "#4BE38B"], outras: ["Outras coisas", "#B9A6FF"] };
  PG.memoria = {
    acoes: () => `<div class="chips"><button class="chip ${PG.memoria.lista ? "" : "on"}" data-vis="mapa">Mapa</button><button class="chip ${PG.memoria.lista ? "on" : ""}" data-vis="lista">Lista</button></div>`,
    html() {
      const n = S.d.memorias.length;
      return `${this.lista ? `<div class="cartao" style="padding:6px 18px"><div class="lista" id="mem-lista"></div></div>`
        : `<div class="mem-palco" id="mem-palco"><canvas id="mem-canvas"></canvas><div class="mem-dica" id="mem-dica"></div>
          <div class="mem-legenda">${Object.values(GRUPOS).map(([n, c]) => `<span><i style="background:${c}"></i>${n}</span>`).join("")}</div>
          <div class="mini-t" style="position:absolute;right:14px;top:12px">${n} ${n === 1 ? "lembrança" : "lembranças"}</div></div>`}
        <form class="mem-guardar" id="mem-form"><input class="campo" id="mem-txt" placeholder="Guardar algo importante (ex.: minha namorada se chama Ana)" maxlength="200">
          <select class="campo" id="mem-grupo" style="width:160px">${Object.entries(GRUPOS).map(([k, [n]]) => `<option value="${k}">${n}</option>`).join("")}</select>
          <button class="botao">Guardar</button></form>`;
    },
    montar(el) {
      $$("[data-vis]", el).forEach((b) => b.onclick = () => { this.lista = b.dataset.vis === "lista"; ir("memoria"); });
      $("#mem-form").onsubmit = (e) => {
        e.preventDefault(); const t = $("#mem-txt").value.trim(); if (!t) return;
        J.api.post("/api/memorias", { acao: "nova", texto: t, grupo: $("#mem-grupo").value }); $("#mem-txt").value = "";
      };
      if (this.lista) this.preencherLista(); else this.mapa();
      el.addEventListener("click", (e) => { const b = e.target.closest("[data-apagar]"); if (b) J.api.post("/api/memorias", { acao: "apagar", id: b.dataset.apagar }); });
    },
    preencherLista() {
      const ms = S.d.memorias.slice().reverse();
      $("#mem-lista").innerHTML = ms.map((m) => `<div class="linha"><i style="width:9px;height:9px;border-radius:50%;background:${(GRUPOS[m.grupo] || GRUPOS.outras)[1]};flex:none"></i>
        <div class="t"><div>${h(m.texto)}</div><div class="mini-t">${(GRUPOS[m.grupo] || GRUPOS.outras)[0]}</div></div>
        <div class="acoes-l"><button class="icone-bt" data-apagar="${m.id}" title="Esquecer">${ic("lixo")}</button></div></div>`).join("") || `<div class="vazio">Ainda não sei nada sobre você. Conte algo abaixo.</div>`;
    },
    mapa() {
      const cv = $("#mem-canvas"), ctx = cv.getContext("2d"), dica = $("#mem-dica");
      const nos = [], laços = [];
      const W = () => cv.clientWidth, H = () => cv.clientHeight;
      const dpr = window.devicePixelRatio || 1;
      const ajustar = () => { cv.width = W() * dpr; cv.height = H() * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
      ajustar();
      const centro = { id: "eu", rot: S.d.perfil.nome, r: 15, cor: "#ffffff", x: W() / 2, y: H() / 2, vx: 0, vy: 0, fixo: false, tipo: "eu" };
      nos.push(centro);
      const hubs = {};
      Object.entries(GRUPOS).forEach(([k, [n, cor]], i) => {
        const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
        const no = { id: k, rot: n, r: 9, cor, x: W() / 2 + Math.cos(a) * 130, y: H() / 2 + Math.sin(a) * 110, vx: 0, vy: 0, tipo: "hub" };
        hubs[k] = no; nos.push(no); laços.push([centro, no, 125]);
      });
      const porId = {};
      const sincronizar = () => {
        for (const m of S.d.memorias) {
          if (porId[m.id]) continue;
          const hub = hubs[m.grupo] || hubs.outras;
          const no = { id: m.id, rot: m.texto, r: 5.5, cor: hub.cor, x: hub.x + (Math.random() - .5) * 30, y: hub.y + (Math.random() - .5) * 30, vx: 0, vy: 0, tipo: "folha", nasce: performance.now() };
          porId[m.id] = no; nos.push(no); laços.push([hub, no, 58]);
        }
        const vivos = new Set(S.d.memorias.map((m) => m.id));
        for (let i = nos.length - 1; i >= 0; i--) if (nos[i].tipo === "folha" && !vivos.has(nos[i].id)) { delete porId[nos[i].id]; nos.splice(i, 1); }
        for (let i = laços.length - 1; i >= 0; i--) if (!nos.includes(laços[i][1])) laços.splice(i, 1);
      };
      sincronizar();
      this.sincronizar = sincronizar;
      let arrastando = null, sobre = null, t0 = performance.now();
      const pos = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
      const achar = (x, y) => nos.slice().reverse().find((n) => (n.x - x) ** 2 + (n.y - y) ** 2 < (n.r + 6) ** 2);
      cv.onmousedown = (e) => { const [x, y] = pos(e); arrastando = achar(x, y); if (arrastando) cv.style.cursor = "grabbing"; };
      window.addEventListener("mouseup", () => { arrastando = null; cv.style.cursor = "grab"; });
      cv.onmousemove = (e) => {
        const [x, y] = pos(e);
        if (arrastando) { arrastando.x = x; arrastando.y = y; arrastando.vx = arrastando.vy = 0; }
        sobre = achar(x, y);
        if (sobre && sobre.tipo === "folha") { dica.textContent = sobre.rot; dica.style.left = sobre.x + "px"; dica.style.top = sobre.y + "px"; dica.style.opacity = 1; }
        else dica.style.opacity = 0;
      };
      cv.onmouseleave = () => { sobre = null; dica.style.opacity = 0; };
      const passo = (agora) => {
        if (!document.body.contains(cv)) return;
        if (cv.width !== Math.round(W() * dpr)) ajustar();
        const t = (agora - t0) / 1000;
        // forças
        for (let i = 0; i < nos.length; i++) for (let j = i + 1; j < nos.length; j++) {
          const a = nos[i], b = nos[j]; let dx = b.x - a.x, dy = b.y - a.y; let d2 = dx * dx + dy * dy + .01;
          if (d2 > 90000) continue; const f = (a.tipo === "folha" || b.tipo === "folha" ? 340 : 1700) / d2; const d = Math.sqrt(d2);
          dx /= d; dy /= d; a.vx -= dx * f; a.vy -= dy * f; b.vx += dx * f; b.vy += dy * f;
        }
        for (const [a, b, L] of laços) {
          const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - L) * (b.tipo === "folha" ? .03 : .012);
          a.vx += dx / d * f; a.vy += dy / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f;
        }
        for (const n of nos) {
          n.vx += (W() / 2 - n.x) * .0009; n.vy += (H() / 2 - n.y) * .0009;
          n.vx += Math.sin(t * .7 + n.x * .01) * .012; n.vy += Math.cos(t * .6 + n.y * .01) * .012; // flutuar
          if (n === arrastando) continue;
          n.vx *= .86; n.vy *= .86; n.x += n.vx; n.y += n.vy;
          n.x = Math.max(n.r + 4, Math.min(W() - n.r - 4, n.x)); n.y = Math.max(n.r + 4, Math.min(H() - n.r - 30, n.y));
        }
        // desenho
        ctx.clearRect(0, 0, W(), H());
        for (const [a, b] of laços) {
          const g = ctx.createLinearGradient(a.x, a.y, b.x, b.y); g.addColorStop(0, a.cor + "55"); g.addColorStop(1, b.cor + "55");
          ctx.strokeStyle = g; ctx.lineWidth = a.tipo === "eu" ? 1.6 : 1; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        }
        const claro = document.documentElement.dataset.tema === "claro";
        for (const n of nos) {
          let r = n.r; if (n.nasce) { const k = Math.min(1, (agora - n.nasce) / 600); r *= 1 + Math.sin(k * Math.PI) * .9; if (k >= 1) n.nasce = 0; }
          if (n === sobre) r *= 1.35;
          ctx.save(); ctx.shadowColor = n.cor; ctx.shadowBlur = n.tipo === "folha" ? 10 : 22;
          ctx.fillStyle = n.tipo === "eu" && claro ? "#20232b" : n.cor; ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, Math.PI * 2); ctx.fill(); ctx.restore();
          if (n.tipo !== "folha") {
            ctx.font = `600 ${n.tipo === "eu" ? 13 : 11.5}px Bahnschrift, Segoe UI`; ctx.textAlign = "center";
            ctx.fillStyle = claro ? "#20232b" : "#e9eaee"; ctx.fillText(n.rot, n.x, n.y + r + 15);
          }
        }
        requestAnimationFrame(passo);
      };
      requestAnimationFrame(passo);
    },
    atualizar(parte) {
      if (parte !== "memorias") return;
      if (this.lista) this.preencherLista(); else if (this.sincronizar) this.sincronizar();
      const c = $(".mem-palco .mini-t"); if (c) { const n = S.d.memorias.length; c.textContent = `${n} ${n === 1 ? "lembrança" : "lembranças"}`; }
    },
  };

  // ---------- Copiados ----------
  PG.copiados = {
    acoes: () => `<span class="sub" style="display:flex;align-items:center;gap:10px">Guardar o que eu copiar <button class="alternar ${S.d.ajustes.copiados ? "on" : ""}" id="cop-on" aria-label="Guardar o que eu copiar"></button></span>`,
    html() {
      return `<div class="gaveta" id="gaveta"><div class="ic-g">${ic("baixar")}</div><b>Solte aqui o que quiser guardar</b>
        <div class="sub" style="max-width:520px;margin:6px auto 0">Arraste arquivos do PC, imagens de sites ou links do YouTube e do Instagram. Depois é só abrir ou baixar daqui.</div>
        <div class="tipos"><span>${ic("pasta")} Arquivos e pastas</span><span>${ic("imagem")} Imagens de sites</span><span>${ic("youtube")} YouTube: vídeo ou música</span><span>${ic("video")} Reels do Instagram</span></div></div>
        <div class="lista" id="gaveta-lista" style="margin-top:8px"></div>
        <div class="cab" style="margin:26px 0 8px"><div><h1 style="font-size:17px">Textos copiados</h1><p>Clique para copiar de novo. Senhas e chaves eu não guardo.</p></div>
          <div class="acoes"><button class="botao sec" id="cop-limpar">${ic("lixo")} Limpar</button></div></div>
        <div class="cartao" style="padding:6px 12px"><div class="lista" id="cop-lista"></div></div>`;
    },
    preencher() {
      const g = S.d.gaveta;
      const icG = { arquivo: "arquivo", youtube: "youtube", instagram: "video", link: "link" };
      $("#gaveta-lista").innerHTML = g.map((x) => `<div class="linha" data-id="${x.id}"><span class="tile" style="--c1:#9BB1D6;--c2:#4F6A9A">${ic(icG[x.tipo] || "arquivo")}</span>
        <div class="t"><div>${h(x.nome)}</div><div class="mini-t">${x.tipo === "arquivo" ? J.bytes(x.bytes) : x.tipo === "youtube" ? "YouTube" : x.tipo === "instagram" ? "Instagram" : "Link"} · ${quandoTxt(x.t)}</div></div>
        <div class="acoes-l" style="opacity:1">${x.tipo === "youtube" || x.tipo === "instagram" ? `<button class="chip" data-baixar="video">Baixar vídeo</button><button class="chip" data-baixar="musica">Baixar música</button>` : ""}
          <button class="icone-bt" data-abrir title="Abrir">${ic(x.tipo === "arquivo" ? "pasta" : "link")}</button><button class="icone-bt" data-apagar title="Tirar da gaveta">${ic("lixo")}</button></div></div>`).join("");
      const c = S.d.copiados;
      $("#cop-lista").innerHTML = c.map((x) => `<div class="linha copiado ${x.fixo ? "fixo" : ""}" data-id="${x.id}"><div class="t" style="flex:1"><div>${h(x.texto.slice(0, 180))}</div><div class="mini-t">${quandoTxt(x.t)}${x.texto.length > 180 ? ` · ${x.texto.length} letras` : ""}</div></div>
        <div class="acoes-l"><button class="icone-bt ${x.fixo ? "pin-on" : ""}" data-fixar title="Fixar">${ic("pino")}</button><button class="icone-bt" data-apagar title="Apagar">${ic("lixo")}</button></div></div>`).join("")
        || `<div class="vazio">Copie algum texto (Ctrl+C) e ele aparece aqui.</div>`;
    },
    montar(el) {
      this.preencher();
      $("#cop-on").onclick = (e) => { const on = !e.currentTarget.classList.contains("on"); e.currentTarget.classList.toggle("on", on); J.api.post("/api/ajustes", { copiados: on }); };
      $("#cop-limpar").onclick = () => J.api.post("/api/copiados", { acao: "limpar" });
      const gv = $("#gaveta");
      ["dragenter", "dragover"].forEach((ev) => gv.addEventListener(ev, (e) => { e.preventDefault(); gv.classList.add("sobre"); }));
      ["dragleave", "drop"].forEach((ev) => gv.addEventListener(ev, () => gv.classList.remove("sobre")));
      gv.addEventListener("drop", async (e) => {
        e.preventDefault();
        const fs = [...(e.dataTransfer.files || [])];
        for (const f of fs) {
          if (f.size > 300 * 1024 * 1024) continue;
          const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.readAsDataURL(f); });
          await J.api.post("/api/gaveta", { acao: "arquivo", nome: f.name, b64 });
        }
        if (!fs.length) {
          const url = e.dataTransfer.getData("text/uri-list") || e.dataTransfer.getData("text/plain");
          if (url && /^https?:\/\//.test(url.trim())) J.api.post("/api/gaveta", { acao: "link", url: url.trim().split("\n")[0] });
        }
      });
      el.addEventListener("click", (e) => {
        const l = e.target.closest(".linha"); if (!l) return; const id = l.dataset.id;
        if (l.closest("#gaveta-lista")) {
          if (e.target.closest("[data-baixar]")) { const b = e.target.closest("[data-baixar]"); b.textContent = "Baixando…"; J.api.post("/api/gaveta", { acao: "baixar", id, como: b.dataset.baixar }); }
          if (e.target.closest("[data-abrir]")) J.api.post("/api/gaveta", { acao: "abrir", id });
          if (e.target.closest("[data-apagar]")) J.api.post("/api/gaveta", { acao: "apagar", id });
          return;
        }
        if (e.target.closest("[data-fixar]")) return J.api.post("/api/copiados", { acao: "fixar", id });
        if (e.target.closest("[data-apagar]")) return J.api.post("/api/copiados", { acao: "apagar", id });
        const x = S.d.copiados.find((c) => c.id === id); if (!x) return;
        if (S.d._.host) J.api.post("/api/copiados", { acao: "copiar", texto: x.texto }); else navigator.clipboard?.writeText(x.texto);
        const m = $(".mini-t", l); const antes = m.textContent; m.textContent = "Copiado!"; m.classList.add("confirmou");
        setTimeout(() => { m.textContent = antes; m.classList.remove("confirmou"); }, 1200);
      });
    },
    atualizar(parte) { if (parte === "copiados" || parte === "gaveta") this.preencher(); },
  };

  // ---------- Música ----------
  PG.musica = {
    player(compacto) {
      const m = S.musica;
      if (!m.app) return `${compacto ? `<h3>${ic("nota")} Tocando agora</h3>` : ""}<div class="player"><div class="capa" style="filter:grayscale(1);opacity:.5">${ic("nota")}</div>
        <div><div class="t">O Spotify está fechado</div><div class="sub">Abra e eu controlo daqui e por voz.</div>
        <div class="controles"><button class="botao sec" data-abrir="spotify">Abrir Spotify</button></div></div></div>`;
      return `${compacto ? `<h3>${ic("nota")} Tocando agora</h3>` : ""}<div class="player"><div class="capa">${ic("nota")}</div>
        <div style="min-width:0"><div class="t">${m.tocando ? h(m.titulo) : "Pausado"}</div><div class="sub">${m.tocando ? h(m.artista) : "Spotify"}</div>
        <div class="controles"><button class="icone-bt" data-m="anterior" title="Anterior">${ic("ant")}</button>
          <button class="play" data-m="alternar" title="Tocar ou pausar">${ic(m.tocando ? "pausa" : "play")}</button>
          <button class="icone-bt" data-m="proxima" title="Próxima">${ic("prox")}</button>
          ${compacto ? "" : `<span style="width:14px"></span><button class="icone-bt" data-m="mais_baixo" title="Mais baixo">${ic("menos")}</button><button class="icone-bt" data-m="mais_alto" title="Mais alto">${ic("mais")}</button>`}</div></div></div>`;
    },
    html() {
      return `<div class="cartao" id="musica-grande" style="padding:26px">${this.player(false)}</div>
        <div class="cartao" style="margin-top:14px"><h3>Também abro</h3><div class="chips"><button class="chip" data-abrir="spotify">Spotify</button><button class="chip" data-abrir="youtube">YouTube</button></div>
        <p class="sub" style="margin:14px 0 0">Por voz: “toca”, “pausa”, “próxima”, “volta a anterior”, “aumenta o volume”.</p></div>`;
    },
    ligar(el) {
      el.addEventListener("click", (e) => {
        const b = e.target.closest("[data-m]"); if (b) { J.api.post("/api/musica", { acao: b.dataset.m }); setTimeout(atualizarMusica, 700); }
        const a = e.target.closest("[data-abrir]"); if (a) J.api.post("/api/abrir", { alvo: a.dataset.abrir });
      });
    },
    montar(el) { this.ligar(el); },
  };
  async function atualizarMusica() {
    try { S.musica = await J.api.get("/api/musica"); } catch (_) { return; }
    const a = $("#inicio-musica"), b = $("#musica-grande");
    if (a) a.innerHTML = PG.musica.player(true);
    if (b) b.innerHTML = PG.musica.player(false);
  }

  // ---------- Meu PC ----------
  const ETAPAS = ["Olhando a memória", "Vendo quem usa o processador", "Programas que abrem com o PC", "Procurando arquivos temporários", "Medindo o disco", "Conferindo a lixeira"];
  PG.meupc = {
    html() { return `<div id="pc"></div>`; },
    desenhar() {
      const el = $("#pc"); if (!el) return;
      const rel = S.d._.pc, rodando = S.d._.pc_rodando || S.pc.rodando;
      if (rodando) {
        el.innerHTML = `<div class="cartao pc-hero"><div class="pc-anel girando" id="pc-anel" style="--p:${S.pc.pct}"><div class="m">${Mascote.svg(S.d.mascote, "pensando", { lupa: true, acessorio: "nenhum" })}</div><div class="pctn" id="pc-pct">${S.pc.pct}%</div></div>
          <div><h2>Verificando seu PC…</h2><ul class="etapas" id="etapas">${ETAPAS.map((t) => `<li>${ic("ok")}<span>${t}</span></li>`).join("")}</ul>
          <div class="varrendo">${ic("arquivo")}<span id="pc-arq"></span></div><div class="barrinha"><i id="pc-barra" style="width:0"></i></div></div></div>`;
        this.progresso(); return;
      }
      if (!rel) {
        el.innerHTML = `<div class="cartao pc-hero"><div class="pc-anel" style="--p:0"><div class="m">${Mascote.svg(S.d.mascote, "feliz", { lupa: true })}</div></div>
          <div><h2>Vamos dar uma olhada no seu PC?</h2><p class="sub" style="max-width:440px">Vejo a memória, quem está pesando no processador, o que abre junto com o Windows, os arquivos temporários, o disco e a lixeira. Nada é apagado sem você mandar.</p>
          <button class="botao grande" data-verificar style="margin-top:14px">${ic("lupa")} Verificar agora</button></div></div>`; return;
      }
      const mem = rel.memoria, cpu = rel.cpu, nivel = (p) => (p > 90 ? "critico" : p > 75 ? "alto" : "");
      const cara = rel.nota >= 80 ? "conseguiu" : rel.nota >= 55 ? "feliz" : "surpreso";
      const frase = rel.nota >= 80 ? "Seu PC está tranquilo." : rel.nota >= 55 ? "Dá para dar uma aliviada." : "Seu PC está pedindo uma limpeza.";
      el.innerHTML = `<div class="cartao pc-hero"><div class="pc-anel" style="--p:${rel.nota}"><div class="m">${Mascote.svg(S.d.mascote, cara)}</div></div>
        <div><div class="nota">${rel.nota}<span class="mini-t" style="font-size:18px">/100</span></div><h2 style="margin-top:6px">${frase}</h2>
        <div style="display:flex;gap:8px;margin-top:8px"><button class="botao sec" data-verificar>${ic("lupa")} Verificar de novo</button></div></div></div>
        <div class="pc-grade">
          <div class="cartao"><h3>${ic("memoria")} Memória</h3><div class="num" style="font-size:22px">${Math.round(mem.pct)}%</div>
            <div class="medidor"><i class="${nivel(mem.pct)}" style="width:${mem.pct}%"></i></div><div class="mini-t">${J.bytes(mem.usada)} de ${J.bytes(mem.total)}</div>
            <div class="top-lista">${mem.top.slice(0, 4).map((p) => `<div><span>${h(p.nome)}</span><span>${J.bytes(p.bytes)}</span></div>`).join("")}</div></div>
          <div class="cartao"><h3>${ic("chip")} Processador</h3><div class="num" style="font-size:22px">${Math.round(cpu.pct)}%</div>
            <div class="medidor"><i class="${nivel(cpu.pct)}" style="width:${cpu.pct}%"></i></div><div class="mini-t">${cpu.nucleos} núcleos</div>
            <div class="top-lista">${cpu.top.slice(0, 4).map((p) => `<div><span>${h(p.nome)}</span><span>${String(p.pct).replace(".", ",")}%</span></div>`).join("")}</div></div>
          <div class="cartao"><h3>${ic("disco")} Disco</h3>${rel.discos.map((d) => `<div style="margin-bottom:10px"><div style="display:flex;justify-content:space-between"><b class="num">${h(d.letra)}</b><span class="mini-t">${J.bytes(d.livre)} livres</span></div>
            <div class="medidor"><i class="${nivel(d.pct)}" style="width:${d.pct}%"></i></div></div>`).join("")}</div>
          <div class="cartao"><h3>${ic("arquivo")} Temporários</h3><div class="num" style="font-size:22px">${J.bytes(rel.temp.bytes)}</div>
            <div class="mini-t">${rel.temp.arquivos} arquivos com mais de 1 dia</div>
            <button class="botao" style="margin-top:14px" data-limpar ${rel.temp.arquivos ? "" : "disabled"}>${ic("raio")} Limpar temporários</button></div>
          <div class="cartao"><h3>${ic("lixo")} Lixeira</h3><div class="num" style="font-size:22px">${J.bytes(rel.lixeira.bytes)}</div>
            <div class="mini-t">${rel.lixeira.itens} itens</div>
            <button class="botao perigo" style="margin-top:14px" data-lixeira ${rel.lixeira.itens ? "" : "disabled"}>Esvaziar lixeira</button></div>
          <div class="cartao"><h3>${ic("foguete")} Abrem com o PC</h3><div class="num" style="font-size:22px">${rel.inicio.length}</div>
            <div class="top-lista">${rel.inicio.slice(0, 5).map((p) => `<div><span>${h(p.nome)}</span><span class="mini-t">${h(p.origem)}</span></div>`).join("")}</div>
            <button class="botao sec" style="margin-top:12px" data-inicializacao>Escolher no Windows</button></div>
        </div>`;
    },
    progresso() {
      const a = $("#pc-anel"); if (!a) return;
      a.style.setProperty("--p", S.pc.pct); $("#pc-pct").textContent = S.pc.pct + "%"; $("#pc-barra").style.width = S.pc.pct + "%";
      $("#pc-arq").textContent = S.pc.arquivo || "";
      $$("#etapas li").forEach((li, i) => {
        li.className = i < S.pc.etapa ? "feita" : i === S.pc.etapa ? "agora" : "";
        const icEl = li.firstElementChild;
        if (i === S.pc.etapa && !icEl.classList.contains("gira")) icEl.outerHTML = '<i class="gira"></i>';
        if (i < S.pc.etapa && icEl.classList.contains("gira")) icEl.outerHTML = ic("ok");
      });
    },
    montar(el, extra) {
      this.desenhar();
      el.addEventListener("click", async (e) => {
        if (e.target.closest("[data-verificar]")) { S.pc = { rodando: true, etapa: 0, pct: 0, arquivo: "" }; this.desenhar(); J.api.post("/api/meupc", { acao: "verificar" }); }
        if (e.target.closest("[data-limpar]")) {
          const b = e.target.closest("[data-limpar]"); b.disabled = true; b.textContent = "Limpando…";
          const r = await J.api.post("/api/meupc", { acao: "limpar_temp" });
          b.textContent = `${J.bytes(r.liberado)} liberados`; voarXP(b, "+15 XP");
        }
        if (e.target.closest("[data-lixeira]")) {
          const rel = S.d._.pc;
          if (await confirmar("Esvaziar a lixeira?", `São ${rel.lixeira.itens} itens (${J.bytes(rel.lixeira.bytes)}). Depois de esvaziar não tem como recuperar.`, "Esvaziar")) {
            const b = e.target.closest("[data-lixeira]"); b.disabled = true;
            await J.api.post("/api/meupc", { acao: "esvaziar_lixeira" }); b.textContent = "Lixeira vazia";
          }
        }
        if (e.target.closest("[data-inicializacao]")) J.api.post("/api/meupc", { acao: "abrir_inicializacao" });
      });
      if (extra.verificar && !S.d._.pc_rodando) $("[data-verificar]", el)?.click();
    },
  };

  // ---------- Gravar tela ----------
  PG.gravar = {
    opc: { area: "tudo", fps: 30, formato: "mp4", microfone: "", esconder: true },
    html() {
      const o = this.opc, g = S.grav;
      return `<div class="modos-grav">
          <button class="modo-grav ${o.area === "tudo" ? "on" : ""}" data-area="tudo"><span class="tela"></span><span><b>Tela toda</b><div class="mini-t">tudo que aparece nos monitores</div></span></button>
          <button class="modo-grav ${o.area === "principal" ? "on" : ""}" data-area="principal"><span class="tela area"></span><span><b>Monitor principal</b><div class="mini-t">só a tela onde fica a ilha</div></span></button></div>
        <div class="cartao" style="margin-top:14px"><div class="opcoes-grav">
          <span class="sub">Microfone</span><select class="campo" id="g-mic" style="max-width:360px"><option value="">Sem som</option>${(S.mics || []).map((m) => `<option ${o.microfone === m ? "selected" : ""}>${h(m)}</option>`).join("")}</select>
          <span class="sub">Quadros por segundo</span><div class="chips">${[24, 30, 60].map((f) => `<button class="chip ${o.fps === f ? "on" : ""}" data-fps="${f}">${f} FPS</button>`).join("")}</div>
          <span class="sub">Formato</span><div class="chips">${["mp4", "webm"].map((f) => `<button class="chip ${o.formato === f ? "on" : ""}" data-fmt="${f}">${f.toUpperCase()}</button>`).join("")}</div>
          <span class="sub">Guardar o Jarvis na ilha</span><button class="alternar ${o.esconder ? "on" : ""}" id="g-esconder" aria-label="Guardar o Jarvis ao começar"></button></div>
          ${g.tem_ffmpeg === false ? `<div class="aviso-chave" style="margin:14px 0 0">${ic("alerta")} Falta o ffmpeg no PC para gravar.</div>` : ""}
          <button class="gravar-bt ${g.gravando ? "gravando" : ""}" id="g-bt"><i></i><span id="g-txt">${g.gravando ? "Parar gravação" : "Gravar " + (o.area === "tudo" ? "a tela toda" : "o monitor principal")}</span></button></div>
        <div class="cab" style="margin:26px 0 8px"><div><h1 style="font-size:17px">Últimas gravações</h1><p>Ficam em Vídeos\\Jarvis.</p></div><div class="acoes"><button class="botao sec" id="g-pasta">${ic("pasta")} Abrir pasta</button></div></div>
        <div class="cartao" style="padding:6px 18px"><div class="lista">${(g.ultimas || []).map((v) => `<div class="linha" data-v="${h(v.caminho)}" style="cursor:pointer"><span class="tile" style="--c1:#FF6B6B;--c2:#D7263D">${ic("play")}</span>
          <div class="t"><div>${h(v.nome)}</div><div class="mini-t">${J.bytes(v.bytes)} · ${quandoTxt(v.quando)}</div></div></div>`).join("") || `<div class="vazio">Nenhuma gravação ainda.</div>`}</div></div>`;
    },
    async carregar() {
      S.grav = await J.api.get("/api/gravar");
      if (!S.mics) S.mics = (await J.api.get("/api/microfones")).lista || [];
      if (S.pagina === "gravar") redesenhar("gravar");
    },
    montar(el) {
      if (!this.carregou) { this.carregou = true; this.carregar(); }
      el.onclick = async (e) => {
        const o = this.opc, t = e.target;
        if (t.closest("[data-area]")) { o.area = t.closest("[data-area]").dataset.area; redesenhar("gravar"); }
        if (t.closest("[data-fps]")) { o.fps = Number(t.closest("[data-fps]").dataset.fps); redesenhar("gravar"); }
        if (t.closest("[data-fmt]")) { o.formato = t.closest("[data-fmt]").dataset.fmt; redesenhar("gravar"); }
        if (t.closest("#g-esconder")) { o.esconder = !o.esconder; redesenhar("gravar"); }
        if (t.closest("#g-pasta")) J.api.post("/api/gravar", { acao: "abrir_pasta" });
        if (t.closest("[data-v]")) J.api.post("/api/gravar", { acao: "abrir", caminho: t.closest("[data-v]").dataset.v });
        if (t.closest("#g-bt")) {
          if (S.grav.gravando) await J.api.post("/api/gravar", { acao: "parar" });
          else { const r = await J.api.post("/api/gravar", { acao: "comecar", ...o, microfone: $("#g-mic").value }); if (!r.ok) alert(r.erro || "Não deu para gravar."); }
          this.carregar();
        }
      };
      $("#g-mic")?.addEventListener("change", (e) => { this.opc.microfone = e.target.value; });
    },
    atualizar(parte) { if (parte === "gravar") { const el = $("#pagina"); el.innerHTML = cab(P.gravar) + this.html(); this.montar(el); } },
  };


  // ---------------- busca (Ctrl K): páginas e, pelas Configurações, os ajustes ----------------
  const INDICE = () => [
    ...PAGINAS.filter((p) => ativa(p.id)).map((p) => ({ nome: p.nome, onde: "Página", p: p.id, ic: p.icone, chave: p.nome + " " + (p.desc || "") })),
    ...[["Cérebro (IA)", "cerebro", "chip", "ia gemini modelo"], ["Voz", "voz", "som", "voz falar antonio"], ["Personalizar o mascote", "personalizar", "pincel", "mascote cor olhos gorro"],
      ["Conexões: WhatsApp e e-mail", "conexoes", "link", "whatsapp email gmail conectar"], ["Celular e agendas", "celular", "celular", "celular app agenda google qr"],
      ["Proteção com rosto", "rosto", "olho", "rosto camera trancar"], ["Atalhos", "atalhos", "teclado", "tecla atalho"], ["Entalho (a ilha)", "entalho", "ilha", "ilha entalho topo"]]
      .map(([nome, cfg, icone, chave]) => ({ nome, onde: "Configurações", cfg, ic: icone, chave: chave + " " + nome })),
  ];
  const sem = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  let selBusca = 0, achados = [];
  function abrirBusca() { $("#busca").classList.add("on"); const c = $("#busca-campo"); c.value = ""; filtrarBusca(); setTimeout(() => c.focus(), 30); }
  function fecharBusca() { $("#busca").classList.remove("on"); }
  function filtrarBusca() {
    const q = sem($("#busca-campo").value.trim());
    achados = INDICE().filter((x) => !q || sem(x.chave + " " + x.nome).includes(q)).slice(0, 10);
    selBusca = 0; pintarBusca();
  }
  function pintarBusca() {
    $("#busca-res").innerHTML = achados.map((x, i) => `<button class="${i === selBusca ? "sel" : ""}" data-i="${i}">${ic(x.ic)}<span>${h(x.nome)}</span><span class="mini-t">${h(x.onde)}</span></button>`).join("") || `<div class="vazio" style="padding:14px">Nada com esse nome.</div>`;
  }
  function escolherBusca(i) { const x = achados[i]; if (!x) return; fecharBusca(); if (x.cfg) abrirConfig(x.cfg); else ir(x.p); }
  $("#busca-campo").addEventListener("input", filtrarBusca);
  $("#busca-res").addEventListener("click", (e) => { const b = e.target.closest("[data-i]"); if (b) escolherBusca(Number(b.dataset.i)); });
  $("#busca").addEventListener("click", (e) => { if (e.target.id === "busca") fecharBusca(); });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); abrirBusca(); return; }
    if ($("#busca").classList.contains("on")) {
      if (e.key === "Escape") fecharBusca();
      if (e.key === "ArrowDown") { selBusca = Math.min(achados.length - 1, selBusca + 1); pintarBusca(); e.preventDefault(); }
      if (e.key === "ArrowUp") { selBusca = Math.max(0, selBusca - 1); pintarBusca(); e.preventDefault(); }
      if (e.key === "Enter") escolherBusca(selBusca);
      return;
    }
    if (e.key === "Escape" && !$(".dialogo-fundo")) guardarNaIlha();
  });

  // ---------------- eventos ao vivo ----------------
  J.eventos(async (ev) => {
    if (!S.d) return;
    if (ev.tipo === "ilha") {
      S.ilha = ev; atualizarStatus();
      if (ev.modo === "repouso" && S.pagina === "conversa") $("#digitando")?.remove();
    } else if (ev.tipo === "dados" || ev.tipo === "conversa") {
      await recarregar(); redesenhar(ev.tipo === "conversa" ? "conversa" : ev.parte);
    } else if (ev.tipo === "mascote") {
      S.d.mascote = ev; J.aplicarTema(S.d.ajustes, S.d.mascote); euMascote.config(ev);
    } else if (ev.tipo === "ajustes") {
      S.d.ajustes = ev; J.aplicarTema(ev, S.d.mascote); atualizarLado();
    } else if (ev.tipo === "perfil") {
      S.d.perfil = ev; atualizarLado();
    } else if (ev.tipo === "config") {
      S.d[ev.secao] = ev.valores;
      if (ev.secao === "funcoes") { montarNav(); if (!ativa(S.pagina)) ir("inicio"); }
    } else if (ev.tipo === "nucleo") {
      if (S.pagina === "trabalhos" && ev.evento !== "registro") PG.trabalhos.carregar();
    } else if (ev.tipo === "pendentes") {
      S.d._.pendentes = ev.lista; atualizarPendentes();
    } else if (ev.tipo === "pc") {
      if (ev.fim) { S.pc.rodando = false; S.d._.pc = ev.relatorio; S.d._.pc_rodando = false; await recarregar(); if (S.pagina === "meupc") PG.meupc.desenhar(); atualizarLado(); }
      else if (ev.erro) { S.pc.rodando = false; S.d._.pc_rodando = false; if (S.pagina === "meupc") PG.meupc.desenhar(); }
      else { S.pc = { rodando: true, etapa: ev.etapa, pct: ev.pct, arquivo: ev.arquivo || S.pc.arquivo }; if (S.pagina === "meupc") { if (!$("#pc-anel.girando")) PG.meupc.desenhar(); else PG.meupc.progresso(); } }
    } else if (ev.tipo === "ir") {
      ir(ev.pagina, ev);
    } else if (ev.tipo === "humor") {
      euMascote.cara(ev.expressao); setTimeout(() => atualizarStatus(), 4000);
    } else if (ev.tipo === "gravar") {
      PG.gravar.carregar();
    } else if (ev.tipo === "erro") {
      $("#digitando")?.remove();
    }
  });

  // ---------------- começo ----------------
  (async () => {
    await recarregar();
    J.aplicarTema(S.d.ajustes, S.d.mascote);
    S.ilha = S.d._.ilha;
    montarNav();
    euMascote = Mascote.montar($("#eu-mascote"), S.d.mascote, "repouso");
    atualizarLado(); atualizarStatus();
    ir(new URLSearchParams(location.search).get("p") || "inicio");
    atualizarMusica(); setInterval(() => { if (S.pagina === "inicio" || S.pagina === "musica") atualizarMusica(); }, 5000);
    setInterval(() => { if (S.pagina === "inicio") PG.inicio.carregarResumo(); }, 90000);
    if (noQt) abrirJanela();
    window.addEventListener("resize", posicionarMarcador);
  })();
})();
