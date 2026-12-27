/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* App do Jarvis: a janela que sai da ilha. As Configurações ficam em outra janela (config.html). */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const ic = J.icone, h = J.esc;
  const noQt = !/QtWebEngine/.test(navigator.userAgent);
  if (noQt) document.body.classList.add("navegador");

  const S = { d: null, pagina: "inicio", ilha: { modo: "repouso" }, trab: [], resumo: {}, desbloqueio: 0 };

  const PAGINAS = [
    { id: "inicio", nome: "Início", icone: "casa" },
    { id: "funcoes", nome: "Funções", icone: "funcoes", desc: "triatlo estudo treino dinheiro acompanhar criar função nova" },
    { id: "conversa", nome: "Conversa", icone: "chat", desc: "Escreva ou fale. Eu respondo aqui, na ilha e no celular.", fala: "qual a previsão pra amanhã?" },
    { id: "trabalhos", nome: "Trabalhos", icone: "foguete", desc: "Tudo que está sendo feito por mim ou por outra IA: andamento, perguntas, aprovações e entregas.", fala: "faz um site pra uma pizzaria, escuro e com WhatsApp" },
    { id: "cofre", nome: "Cofre", icone: "cadeado", desc: "Suas senhas ficam no Windows. Eu preencho no site, mas nunca vejo nem repito.", fala: "entra no meu Instagram e vê se tem mensagem" },
    { id: "memoria", nome: "Memória", icone: "rede", desc: "Suas notas do Obsidian e o que você me contou. É daqui que eu respondo sobre você.", fala: "o que eu anotei sobre a viagem?" },
    { id: "afazer", nome: "A fazer", icone: "lista", desc: "Suas tarefas e o que eu vou te lembrar.", fala: "me lembra de beber água em 20 minutos" },
    { id: "rotinas", nome: "Rotinas", icone: "raio", desc: "Uma frase ou um horário e eu faço várias coisas de uma vez.", fala: "bom dia (roda a rotina)" },
    { id: "celular", nome: "Celular", icone: "celular", desc: "Seu celular daqui: câmera, tela, mensagens e arquivos.", fala: "mostra a câmera do celular no PC" },
    { id: "eu", nome: "Tudo que eu faço", icone: "olho", desc: "O que você pode pedir, o que ainda falta ligar e o que falhou.", fala: "o que você sabe fazer?" },
  ];
  const P = Object.fromEntries(PAGINAS.map((p) => [p.id, p]));

  // ---------------- utilidades ----------------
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
  const FIM = ["pronta", "falhou", "cancelada"];
  const abertas = () => S.d.tarefas.filter((t) => !t.feita);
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
    if (pagina === "espelho") { pagina = "celular"; setTimeout(() => Espelho.abrir(), 500); }
    if (pagina === "camera" || pagina === "camera-frente") { const f = pagina !== "camera"; pagina = "celular"; setTimeout(() => Espelho.camera(f), 500); }
    if (pagina === "boas") { pagina = ""; setTimeout(() => boasVindas(true), 500); }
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
  const guardarNaIlha = window.guardarJanela = (daIlha) => {
    if (animando) animando.cancel();
    if (daIlha !== true) J.api.post("/api/host", { cmd: "guardando" });
    janela.style.transformOrigin = origemIlha();
    animando = janela.animate([
      { transform: "scale(1)", opacity: 1, borderRadius: "20px", filter: "blur(0)" },
      { opacity: 1, offset: .55 },
      { transform: "scale(.1, .04)", opacity: 0, borderRadius: "70px", filter: "blur(10px)" },
    ], { duration: 360, easing: "cubic-bezier(.55,0,.75,.2)" });
    animando.onfinish = () => { janela.classList.remove("aberta"); J.api.post("/api/host", { cmd: "esconder" }); };
  };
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
  const recado = (t) => { let x = $("#recado"); if (!x) { x = document.createElement("div"); x.id = "recado"; x.setAttribute("role", "status"); janela.appendChild(x); } x.textContent = t; x.classList.add("on"); clearTimeout(S.tr); S.tr = setTimeout(() => x.classList.remove("on"), 3200); };
  // sem nenhum celular ligado, o lado convida a instalar
  const semCelular = () => !(S.d._.uso || {}).celular;
  const nomeDe = (p) => (p.id === "celular" && semCelular() ? "Instalar no celular" : p.nome);
  // cada parte só aparece no lado quando tem uso; por voz e pela busca (Ctrl K) todas continuam abrindo
  const emUso = (id) => {
    const d = S.d, u = d._.uso || {};
    return { funcoes: (d._.funcoes || []).length, trabalhos: S.trab.some((t) => !FIM.includes(t.estado) || Date.now() / 1000 - (t.atualizada || 0) < 3 * 86400), cofre: u.cofre, memoria: u.notas || d.memorias.length,
      afazer: abertas().length || d.lembretes.some((l) => !l.avisado), rotinas: d.rotinas.some((r) => r.ligada && r.gatilho?.tipo !== "manual") }[id] ?? true;
  };
  const refazNav = () => { if (S.nav && PAGINAS.filter((p) => p.id !== "eu" && (emUso(p.id) || S.pagina === p.id)).map((p) => p.id).join() !== S.nav.join()) montarNav(); };
  function montarNav() {
    let html = '<div class="marcador" id="marcador"></div>';
    const novas = PAGINAS.filter((p) => p.id !== "eu" && (emUso(p.id) || S.pagina === p.id)), antes = S.nav; S.nav = novas.map((p) => p.id);
    for (const p of novas) {
      html += `<button class="item" data-p="${p.id}">${ic(p.icone)}<span>${h(nomeDe(p))}</span><b class="contador" data-cont="${p.id}" hidden></b></button>`;
    }
    $("#nav").innerHTML = html;
    if (antes) S.nav.filter((id) => !antes.includes(id)).forEach((id) => $(`.item[data-p="${id}"]`, $("#nav")).classList.add("chegou"));
    $$(".item", $("#nav")).forEach((b) => b.onclick = () => ir(b.dataset.p));
    $("#rodape-nav").innerHTML = `<button class="item" data-p="eu">${ic("olho")}<span>Tudo que eu faço</span></button><button class="item" id="ir-config">${ic("engrenagem")}<span>Configurações</span></button>`;
    $("#ir-config").onclick = () => abrirConfig(); $('.item[data-p="eu"]').onclick = () => ir("eu");
    $$(".item").forEach((b) => b.classList.toggle("ativo", b.dataset.p === S.pagina));
    setTimeout(posicionarMarcador, 0);
  }
  function posicionarMarcador() {
    const at = $(`.item[data-p="${S.pagina}"]`), m = $("#marcador");
    if (!m) return; m.style.opacity = at && at.closest("#nav") ? 1 : 0; if (!at) return;
    m.style.transform = `translateY(${at.offsetTop}px)`; m.style.height = at.offsetHeight + "px";
  }
  function atualizarLado() {
    const d = S.d; refazNav();
    const cel = $('.item[data-p="celular"] span', $("#nav")); if (cel) cel.textContent = nomeDe(P.celular);
    $("#eu-nome").textContent = d.perfil.assistente || "Jarvis";
    const cont = { afazer: abertas().length + d.lembretes.filter((l) => !l.avisado).length,
      trabalhos: S.trab.filter((t) => !FIM.includes(t.estado)).length };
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

  function atualizarIlha() { $("#ilha-liga").setAttribute("aria-checked", S.d.entalho.ligada !== false); }
  $("#ilha-liga").onclick = () => {
    const on = S.d.entalho.ligada === false;
    S.d.entalho.ligada = on; atualizarIlha(); J.api.post("/api/config", { secao: "entalho", valores: { ligada: on } });
  };

  // ---------------- navegação ----------------
  let paginaAtual = null;
  function ir(id, extra = {}) {
    if (id === "tarefas" || id === "lembretes") id = "afazer";
    if (!P[id]) id = "inicio";
    S.pagina = id; refazNav();
    $$(".item").forEach((b) => b.classList.toggle("ativo", b.dataset.p === id));
    posicionarMarcador();
    if (paginaAtual && paginaAtual.sair) paginaAtual.sair();
    const el = $("#pagina");
    el.className = "pagina entrando" + (PG[id].cheia ? " cheia" : ""); $(".miolo").classList.toggle("lugar", !!PG[id].lugar);
    el.scrollTop = 0;
    paginaAtual = PG[id];
    el.innerHTML = (id === "inicio" || PG[id].semCab ? "" : cab(parte(id), PG[id].acoes ? PG[id].acoes() : "")) + PG[id].html(extra);
    PG[id].montar && PG[id].montar(el, extra);
    setTimeout(() => el.classList.remove("entrando"), 340);
  }
  const parte = (id) => (id === "celular" && semCelular() ? { nome: "Instalar no celular", desc: "O app do Jarvis para Android já vem aqui dentro. É só apontar a câmera." } : P[id]);
  const cab = (p, acoes) => `<div class="cab"><div><h1>${h(p.nome)}</h1><p>${h(p.desc || "")}</p>${p.fala ? `<div class="diga">${ic("mic")}<span>Diga: <b>“${h(p.fala)}”</b></span></div>` : ""}</div><div class="acoes">${acoes || ""}</div></div>`;
  function redesenhar(parte) {
    atualizarLado();
    const pg = paginaAtual; if (!pg) return;
    if (pg.atualizar) return pg.atualizar(parte);
    if (pg.partes && !pg.partes.includes(parte)) return;
    if (document.activeElement && $("#pagina").contains(document.activeElement) && document.activeElement.matches("input,textarea,select")) return;
    const el = $("#pagina"); const y = el.scrollTop;
    el.innerHTML = (S.pagina === "inicio" ? "" : cab(parte(S.pagina), pg.acoes ? pg.acoes() : "")) + pg.html({});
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

  // ---------- Início: a ilha ----------
  PG.inicio = {
    cheia: true, lugar: true,
    html() {
      return `<div id="lugar"></div><div class="ceu"><h1 id="oi"></h1><p id="oi-2"></p></div>
        <div class="praia"><div data-pendentes>${pendentesHtml()}</div>${S.d._.tem_chave ? "" : `<div class="aviso-chave">${ic("alerta")} Ainda não tenho a chave do Gemini, então não consigo conversar. <button class="link" id="por-chave">Colocar agora</button></div>`}${caixaPergunta(`Peça qualquer coisa ou aperte ${atalhoTxt()}`)}</div>`;
    },
    montar(el) {
      ligarPergunta(el); ligarPendentes(el); const pc = $("#por-chave"); if (pc) pc.onclick = () => boasVindas();
      this.cena = Cena.montar($("#lugar"), { falar: () => J.api.post("/api/ouvir", { acao: S.ilha.modo === "ouvindo" ? "parar" : "comecar" }), funcao: (id) => ir("funcoes", { id }), barco: (id) => { PG.trabalhos.sel = id; ir("trabalhos"); },
        texto: (claro) => $("#pagina").classList.toggle("dia", !claro) });
      this.cena.dados({ x: .6, chao: .7, largura: .74, barcoY: .16, icone: Partes.icone, mascote: S.d.mascote });
      this.pintar(); this.verTrabalhos();
      $(".ceu", el).onclick = (e) => { const b = e.target.closest("[data-ir]"), c = e.target.closest("[data-config]"); if (b) ir(b.dataset.ir); else if (c) abrirConfig(c.dataset.config); };
      this.rel = setInterval(() => this.texto(), 30000); this.carregarResumo();
    },
    sair() { clearInterval(this.rel); this.cena = null; },
    texto() {
      const a = $("#oi"), b = $("#oi-2"); if (!a) return;
      const d = S.d, hr = new Date().getHours(), c = d._.clima || {}, r = S.resumo || {}, ult = d.conversa[d.conversa.length - 1], falou = ult && ult.de !== "eu" && Date.now() / 1000 - (ult.t || ult.quando || 0) < 240;
      const txt = falou ? ult.texto : `${hr < 5 ? "Boa noite" : hr < 12 ? "Bom dia" : hr < 18 ? "Boa tarde" : "Boa noite"}, ${d.perfil.nome}.`;
      a.textContent = txt; a.className = txt.length > 170 ? "longo" : txt.length > 60 ? "medio" : "";
      const prox = d.lembretes.filter((l) => !l.avisado).sort((x, y) => x.quando - y.quando)[0], ab = abertas().length, em = r.email && !r.email.erro ? r.email.n : 0, ag = (r.agenda || [])[0], f = [];
      if (c.temp != null) f.push(`${c.temp}° e ${h(c.ceu)} em ${h(c.cidade)}.`);
      if (prox) f.push(`<button data-ir="afazer">${h(prox.texto)}</button>, ${quandoTxt(prox.quando)}.`);
      if (ag) f.push(`Na agenda: ${h(ag.titulo)}, ${quandoTxt(ag.inicio)}.`);
      const tem = [ab && `<button data-ir="afazer">${ab} ${ab === 1 ? "coisa" : "coisas"} a fazer</button>`, em && `<button data-config="conexoes">${em} ${em === 1 ? "e-mail novo" : "e-mails novos"}</button>`].filter(Boolean);
      if (tem.length) f.push(`Você tem ${tem.join(" e ")}.`);
      b.innerHTML = falou ? "" : f.join(" ");
    },
    pintar() {
      this.texto(); if (!this.cena) return;
      this.cena.dados({ funcoes: S.d._.funcoes || [], clima: S.d._.clima || {}, barcos: S.trab.filter((t) => !FIM.includes(t.estado)).map((t) => ({ id: t.id, p: t.progresso })) });
      this.cena.cara({ ouvindo: "ouvindo", pensando: "pensando", falando: "falando" }[S.ilha.modo] || "repouso");
    },
    async verTrabalhos() { try { S.trab = (await J.api.get("/api/nucleo/estado")).tarefas || []; } catch (_) { return; } this.pintar(); atualizarLado(); },
    async carregarResumo() { try { S.resumo = await J.api.get("/api/resumo"); } catch (_) { return; } if (S.pagina === "inicio") this.texto(); },
    atualizar() { this.pintar(); },
  };

  // ---------- Funções que nasceram na conversa ----------
  PG.funcoes = {
    semCab: true, html: () => `<div id="fn"></div>`,
    ops: () => ({ pedir: async (d) => { const r = await J.api.post("/api/funcoes", d); if (!r.ok) throw Error(r.erro || "Não deu certo."); return r; }, aviso: recado, lista: () => S.d._.funcoes || [], abrir: (id) => ir("funcoes", { id }), confirmar: (a, b, c) => confirmar(a, h(b), c, false), saiu: () => ir("funcoes") }),
    montar(el, extra) {
      this.id = extra.id || null;
      $("#fn").innerHTML = this.id ? `<button class="volta" id="fn-volta">${ic("voltar")} Funções</button><div id="fn-corpo"></div>` : `<div class="cab"><div><h1>Funções</h1><p>Cada coisa que você acompanha ganha uma parte só dela, aqui, na ilha e no celular.</p></div></div><div id="fn-corpo"></div>`;
      if (this.id) $("#fn-volta").onclick = () => ir("funcoes");
      this.p = this.id ? Partes.funcao($("#fn-corpo"), this.id, this.ops()) : Partes.funcoes($("#fn-corpo"), this.ops());
    },
    sair() { this.p?.sair(); this.p = null; },
    atualizar(parte) { if (parte === "funcoes") this.p?.ver(); },
  };

  // ---------- Celular ----------
  const LIB = { camera: "Câmera", recados: "Ler mensagens", tela: "Mexer na tela", abrir: "Abrir apps sozinho", contatos: "Contatos e ligações", lugar: "Localização", agenda: "Agenda", silencio: "Não perturbe" };
  const MAO = [["lanterna", "raio", "Lanterna", { valor: "sim" }], ["achar", "sino", "Fazer tocar"], ["bateria", "relogio", "Bateria"], ["onde", "pino", "Onde está"], ["mensagens", "chat", "O que chegou", { valor: 180 }], ["agenda", "calendario", "Agenda dele", { valor: 3 }]];
  PG.celular = {
    html: () => `<div id="cel-corpo"><div class="vazio">Procurando o celular…</div></div>`,
    montar(el) {
      this.luz = false; this.ver(); this.rel = setInterval(() => this.ver(), 5000);
      el.onclick = async (e) => {
        if (e.target.closest("[data-ao-vivo]")) return Espelho.abrir();
        if (e.target.closest("[data-camera]")) return Espelho.camera();
        const b = e.target.closest("[data-mao],[data-foto],#cel-par,#cel-volta"); if (!b) return;
        if (b.id === "cel-volta") { this.largar(); return this.ver(); }
        if (b.id === "cel-par") { this.tem = null; this.outro = true; return this.ver(); }
        if (b.dataset.foto) return this.mostra(b.dataset.foto);
        if (b.disabled) return; b.disabled = true;
        const m = MAO[b.dataset.mao]; let v = m[3];
        if (m[0] === "lanterna") { this.luz = !this.luz; v = { valor: this.luz ? "sim" : "nao" }; }
        const r = await J.api.post("/api/celular_mao", { acao: m[0], ...v }).catch(() => ({}));
        b.disabled = false; if (!r.ok) return this.resp(r.erro || "O celular não respondeu.");
        this.resp(r.texto);
      };
      el.onsubmit = async (e) => {
        if (e.target.id !== "cel-manda") return; e.preventDefault(); const i = $("input", e.target), x = i.value.trim(); if (!x) return;
        const link = /^(https?:\/\/|www\.)\S+$/i.test(x), arq = /^[a-z]:\\|\.\w{2,5}$/i.test(x) && !link;
        const r = await J.api.post("/api/celular_mao", link ? { acao: "mandar_link", alvo: x } : arq ? { acao: "mandar_arquivo", alvo: x } : { acao: "mandar_texto", texto: x }).catch(() => ({}));
        if (r.ok) i.value = ""; this.resp(r.ok ? r.texto : r.erro || "O celular não respondeu.");
      };
      this.fotos(); document.addEventListener("foto-nova", this.nova = () => this.fotos());
    },
    largar() { this.lig?.sair(); this.lig = null; this.sf?.sair(); this.sf = null; this.outro = false; this.tem = null; },
    sair() { clearInterval(this.rel); document.removeEventListener("foto-nova", this.nova); this.largar(); Espelho.fechar(); const el = $("#pagina"); el.onclick = el.onsubmit = null; },
    resp(t) { const x = $("#cel-resp"); if (x) x.textContent = t || ""; },
    mostra(n) { const f = document.createElement("div"); f.className = "dialogo-fundo"; f.innerHTML = `<img class="foto-grande" src="/fotos/${encodeURIComponent(n)}" alt="Foto do celular">`; f.onclick = () => f.remove(); $("#janela").appendChild(f); },
    async fotos() { const r = await J.api.get("/api/fotos").catch(() => ({})), x = $("#cel-fotos"); this.fs = r.fotos || this.fs || []; if (x) x.innerHTML = this.fs.map((f) => `<button data-foto="${h(f.nome)}" aria-label="Abrir foto"><img loading="lazy" src="/fotos/${encodeURIComponent(f.nome)}" alt=""></button>`).join("") || `<p class="sub">As fotos do “Jarvis, olha isso” aparecem aqui. Elas ficam em Imagens\\Jarvis e nunca na galeria do celular.</p>`; },
    async ver() {
      if (localStorage.getItem("cel-outro")) { localStorage.removeItem("cel-outro"); this.outro = true; }      // veio das Configurações
      if (this.lig) return;
      const n = await J.api.get("/api/nucleo/celular").catch(() => null), el = $("#cel-corpo"); if (!el || !n) return;
      const a = (n.aparelhos || []).find((x) => x.online) || (n.aparelhos || [])[0], s = (a && a.sobre) || {}, falta = Object.keys(LIB).filter((k) => s.permissoes && s.permissoes[k] === false), pedir = falta.filter((k) => !(s.permissoes.direto && ["recados", "tela"].includes(k))), chave = JSON.stringify([a && a.id, a && a.online, s.bateria, s.carregando, falta]);
      if (this.lig) return;
      if (!a || this.outro) {
        el.innerHTML = `${a ? `<button class="volta" id="cel-volta">${ic("voltar")} ${h(a.nome || "Celular")}</button>` : ""}<div id="cel-lig"></div>`;
        this.lig = Ligar.montar($("#cel-lig"), { aoLigar: () => setTimeout(() => { if (S.pagina === "celular") { this.largar(); this.ver(); } }, 4200) }); return;
      }
      if (chave === this.tem) return; this.tem = chave;
      const era = $("#cel-manda input")?.value || "";
      el.innerHTML = `<div class="cel-topo"><div class="cel-tela ${a.online ? "on" : ""}"><b>${s.bateria != null && a.online ? s.bateria + "%" : "–"}</b><span>${a.online ? (s.carregando ? "carregando" : "de bateria") : "longe"}</span></div><div><h2>${h(a.nome || "Celular")}</h2><p class="sub">${a.online ? "Ligado comigo agora." : "Sem ligação agora. Abra o app no celular."}</p>
          <div class="chips" style="margin-top:12px"><button class="botao" data-camera ${a.online ? "" : "disabled"}>${ic("camera")} Câmera ao vivo</button><button class="botao sec" data-ao-vivo>${ic("celular")} Mexer nele daqui</button></div></div></div>
        <div class="chips" style="margin:20px 0 0">${MAO.map(([, i, t], k) => `<button class="botao sec" data-mao="${k}" ${a.online ? "" : "disabled"}>${ic(i)} ${t}</button>`).join("")}</div>
        <form id="cel-manda" class="linha-campo" style="margin-top:14px"><input class="campo" placeholder="Mande um texto, um link ou o nome de um arquivo" aria-label="Mandar para o celular" value="${h(era)}"><button class="botao sec" ${a.online ? "" : "disabled"}>${ic("enviar")} Mandar</button></form>
        <p class="cel-resp" id="cel-resp"></p>
        ${pedir.length ? `<p class="sub">Falta ligar no celular: ${pedir.map((k) => LIB[k].toLowerCase()).join(", ")}. No app, toque no botão de ajustes e em “Este celular”.</p>` : ""}
        <div id="cel-sem-fio"></div>
        <h3 class="tit">Fotos que ele me mandou</h3><div id="cel-fotos" class="cel-fotos"></div>
        <p class="sub" style="margin-top:20px"><button class="link" id="cel-par">Conectar outro celular</button></p>`;
      this.fotos(); this.sf?.sair(); this.sf = Espelho.semFio($("#cel-sem-fio"));
    },
  };

  // ---------- Tudo que eu faço ----------
  PG.eu = {
    html: () => `<div id="eu-lista" class="colunas"><div class="vazio">Conferindo o que está ligado…</div></div>`,
    async montar() { const r = await J.api.get("/api/eu").catch(() => null), el = $("#eu-lista"); if (el && r) el.innerHTML = Partes.eu(r); },
    atualizar() {},
  };

  // ---------- Rotinas ----------
  const PASSOS = { resumo_dia: "Resumo do dia (tempo, agenda, tarefas, e-mails)", falar: "Falar um texto", abrir: "Abrir app ou site",
    clima: "Dizer o tempo", lembrete: "Criar lembrete", musica: "Música", pc: "Mexer no PC", celular: "Mexer no celular", trabalho: "Começar um trabalho", minha: "Usar uma função minha" };
  // só o que é seguro rodar sem ninguém olhando (o PC confere de novo em rotinas.py): [ação, nome, o que preencher]
  const PASSO_ACAO = {
    pc: [["volume", "Volume", "0 a 100"], ["brilho", "Brilho", "0 a 100"], ["mudo", "Mudo", "sim ou nao"], ["tema", "Tema do Windows", "claro ou escuro"], ["organizar_pasta", "Arrumar uma pasta", "Downloads"],
      ["fechar_janela", "Fechar um programa", "nome dele"], ["minimizar", "Minimizar", "nome do programa"], ["mostrar_area", "Mostrar a área de trabalho"], ["print", "Tirar print"], ["bloquear", "Bloquear o PC"]],
    celular: [["nao_perturbe", "Não perturbe", "sim ou nao"], ["volume", "Volume", "0 a 100"], ["lanterna", "Lanterna", "sim ou nao"], ["abrir_app", "Abrir um app", "nome dele"], ["musica", "Tocar música", "artista ou música"], ["timer", "Timer", "minutos"], ["navegar", "Abrir o mapa", "destino"]],
    musica: [["tocar", "Tocar"], ["pausar", "Pausar"], ["proxima", "Próxima"]] };
  const NO_VALOR = ["volume", "brilho", "mudo", "tema", "nao_perturbe", "lanterna", "timer"];
  const DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];
  PG.rotinas = {
    acoes: () => `<button class="botao" id="rot-nova">${ic("mais")} Nova rotina</button>`,
    html() { return `<div class="rotinas" id="rotinas"></div>`; },
    gatilhoTxt(r) {
      const g = r.gatilho || {};
      if (g.tipo === "hora") { const d = g.dias || []; const quais = d.length === 7 ? "todo dia" : d.join() === "0,1,2,3,4" ? "dias úteis" : d.map((i) => DIAS[i]).join(", "); return `Às ${g.hora}, ${quais}`; }
      if (g.tipo === "cada") return `A cada ${g.minutos} minutos`;
      return `Quando você pedir: “${h(S.d.perfil.assistente)}, ${h(r.nome.toLowerCase())}”`;
    },
    passoTxt(p) {
      if (p.tipo === "falar") return `Falar “${h(p.texto || "")}”`;
      if (p.tipo === "abrir") return `Abrir ${h(p.alvo || "")}`;
      if (p.tipo === "musica") return p.cmd === "pausar" ? "Pausar a música" : "Tocar música";
      if (p.tipo === "lembrete") return `Lembrete: ${h(p.texto || "")}`;
      if (p.tipo === "trabalho") return `Trabalho: ${h((p.texto || "").slice(0, 60))}`;
      if (p.tipo === "minha") return `Função ${h(p.nome || "")}`;
      if (PASSO_ACAO[p.tipo]) return `${p.tipo === "celular" ? "No celular: " : ""}${h((PASSO_ACAO[p.tipo].find((a) => a[0] === p.acao) || [0, p.acao || ""])[1])} ${h(p.valor || p.alvo || "")}`;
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
        <div class="linha-campo" style="margin-top:10px;flex-wrap:wrap"><div class="chips"><button class="chip ${g.tipo === "manual" || !g.tipo ? "on" : ""}" data-gat="manual">Quando eu pedir</button><button class="chip ${g.tipo === "hora" ? "on" : ""}" data-gat="hora">Num horário</button><button class="chip ${g.tipo === "cada" ? "on" : ""}" data-gat="cada">De tempo em tempo</button></div>
          ${g.tipo === "cada" ? `<span style="display:flex;gap:8px;align-items:center"><span class="mini-t">a cada</span><input class="campo" type="number" min="5" max="1440" data-f="minutos" value="${h(g.minutos || 60)}" style="width:90px"><span class="mini-t">minutos</span></span>` : ""}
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
      if (p.tipo === "lembrete") campo = `<input class="campo" data-p="${i}" data-k="texto" placeholder="Lembrete" value="${h(p.texto || "")}"><input class="campo" type="number" data-p="${i}" data-k="minutos" value="${p.minutos || 30}" style="width:90px"><span class="mini-t">min</span>`;
      if (p.tipo === "trabalho") campo = `<input class="campo" data-p="${i}" data-k="texto" placeholder="O pedido inteiro, como você falaria" value="${h(p.texto || "")}">`;
      if (p.tipo === "minha") campo = `<input class="campo" data-p="${i}" data-k="nome" placeholder="nome da função" value="${h(p.nome || "")}">`;
      const ac = PASSO_ACAO[p.tipo], k = p.tipo === "musica" ? "cmd" : "acao", at = ac && (ac.find((a) => a[0] === p[k]) || ac[0]);
      if (ac) campo = `<select class="campo" data-p="${i}" data-k="${k}" data-acao style="max-width:210px">${ac.map((a) => `<option value="${a[0]}" ${a === at ? "selected" : ""}>${a[1]}</option>`).join("")}</select>${at[2] ? `<input class="campo" data-p="${i}" data-k="${NO_VALOR.includes(at[0]) ? "valor" : "alvo"}" placeholder="${at[2]}" value="${h(p.valor || p.alvo || "")}">` : ""}`;
      return `<div class="passo-ed"><span class="num mini-t">${i + 1}</span><b>${PASSOS[p.tipo] || p.tipo}</b>${campo}<button class="icone-bt" data-tirar="${i}" title="Tirar">${ic("x")}</button></div>`;
    },
    montar(el) {
      this.preencher();
      $("#rot-nova").onclick = () => { this.editando = "nova"; this.preencher(); };
      el.addEventListener("input", (e) => {
        const t = e.target, r = this.rasc; if (!r) return;
        if (t.dataset.f === "nome") r.nome = t.value;
        if (t.dataset.f === "hora") r.gatilho.hora = t.value;
        if (t.dataset.f === "minutos") r.gatilho.minutos = +t.value || 60;
        if (t.dataset.p) r.passos[+t.dataset.p][t.dataset.k] = t.value;
      });
      el.addEventListener("change", (e) => {
        const t = e.target, r = this.rasc;
        if (t.matches("[data-novo-passo]") && t.value && r) { const a = PASSO_ACAO[t.value]; r.passos.push({ tipo: t.value, ...(a ? { [t.value === "musica" ? "cmd" : "acao"]: a[0][0] } : {}) }); this.reabrir(); }
        if (t.dataset.p && r) { const p = r.passos[+t.dataset.p]; p[t.dataset.k] = t.value; if ("acao" in t.dataset) { delete p.valor; delete p.alvo; this.reabrir(); } }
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
          if (t.closest("[data-gat]")) { r.gatilho.tipo = t.closest("[data-gat]").dataset.gat; if (r.gatilho.tipo === "hora") { r.gatilho.hora = r.gatilho.hora || "07:30"; r.gatilho.dias = r.gatilho.dias || [0, 1, 2, 3, 4]; } if (r.gatilho.tipo === "cada") r.gatilho.minutos = r.gatilho.minutos || 60; this.reabrir(); }
          if (t.closest("[data-dia]")) { const i = +t.closest("[data-dia]").dataset.dia; const ds = new Set(r.gatilho.dias || []); ds.has(i) ? ds.delete(i) : ds.add(i); r.gatilho.dias = [...ds].sort(); this.reabrir(); }
          if (t.closest("[data-tirar]")) { r.passos.splice(+t.closest("[data-tirar]").dataset.tirar, 1); this.reabrir(); }
          if (t.closest("[data-cancelar]")) { this.editando = null; this.rasc = null; this.preencher(); }
          if (t.closest("[data-salvar]")) {
            if (!r.nome.trim()) return $("[data-f=nome]", ed).focus();
            const rot = { ...r }; if (!rot.id) delete rot.id;
            const re = await J.api.post("/api/rotinas", { acao: "salvar", rotina: rot });
            if (re && re.ok === false) return recado(re.erro || "Não consegui salvar.");
            this.editando = null; this.rasc = null; this.preencher();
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

  // ---------- Trabalhos ----------
  const ESTADO_TR = { nova: ["Começando", "#A3A5AD"], perguntando: ["Esperando sua resposta", "#FFC44D"], aguardando_sim: ["Esperando seu sim", "#FFC44D"],
    na_fila: ["Na fila", "#A3A5AD"], rodando: ["Trabalhando", "#5CE1FF"], esperando_resposta: ["Tem uma pergunta para você", "#FFC44D"],
    pronta: ["Pronto", "#4BE38B"], falhou: ["Parou com erro", "#FF5D62"], cancelada: ["Cancelado", "#6E7078"] };
  PG.trabalhos = {
    sel: null, est: null, det: null, verPrompt: false, ias: null, quem: "auto",
    nomeQuem(q) { return !q || q === "claude_code" ? "Claude Code" : q === "jarvis" ? "Eu mesmo" : q === "pc" ? "Eu mesmo, no PC" : q === "celular" ? "Eu mesmo, no celular" : q === "auto" ? "Eu escolho quem faz" : ((this.ias || []).find((i) => i.id === q) || {}).nome || q; },
    opcoesQuem() {
      const ids = ["auto", "pc", "claude_code", ...(this.ias || []).filter((i) => i.tipo !== "cli").map((i) => i.id)];
      return ids.map((i) => `<option value="${h(i)}" ${i === this.quem ? "selected" : ""}>${h(this.nomeQuem(i))}</option>`).join("");
    },
    acoes: () => `<button class="botao perigo" id="tr-parar" title="Para tudo que está rodando ou na fila">${ic("x")} Parar tudo</button> <button class="botao sec" id="tr-bat" title="Olhar a fila agora">${ic("raio")} Olhar a fila</button>`,
    html() {
      return `<div class="cartao" style="padding:10px 18px"><form id="tr-nova" class="linha-campo" style="padding:4px 0">
        <input class="campo" placeholder="O que é para fazer? (Enter)" maxlength="3000"><select class="campo" id="tr-quem" aria-label="Quem faz" style="width:auto;flex:none">${this.opcoesQuem()}</select><button class="botao">${ic("foguete")} Mandar</button></form>
        <label class="tr-chk" style="padding:0 0 6px"><input type="checkbox" id="tr-dividir"> É um projeto grande: dividir em passos</label></div>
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
      if (perg) html += `<form class="tr-resp" data-resp="${t.id}"><b>${t.estado === "perguntando" ? "Antes de começar:" : t.quem && t.quem !== "claude_code" ? "Preciso saber:" : "O Claude perguntou:"}</b> ${h(perg)}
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
    itens(ts) {      // os passos de um projeto ficam juntos, na ordem
      const vistos = new Set();
      return ts.map((t) => {
        if (!t.projeto) return this.linha(t);
        if (vistos.has(t.projeto)) return ""; vistos.add(t.projeto);
        const p = (this.est.projetos || []).find((x) => x.nome === t.projeto) || { prontos: 0, total: 1, pct: 0 };
        return `<div class="tr-projeto"><div class="tr-pcab"><b>${h(t.projeto)}</b><small>${p.prontos} de ${p.total}${p.parados ? `, ${p.parados} parado${p.parados > 1 ? "s" : ""}` : ""}</small></div><div class="tr-barra"><i style="width:${p.pct}%"></i></div>${ts.filter((x) => x.projeto === t.projeto).sort((a, b) => a.criada - b.criada).map((x) => this.linha(x)).join("")}</div>`;
      }).join("");
    },
    preencher() {
      const L = $("#tr-lista"), D = $("#tr-det"), R = $("#tr-rodape"); if (!L) return;
      if (!this.est) { L.innerHTML = `<div class="vazio">O núcleo do Jarvis está desligando ou ligando. Tento de novo em alguns segundos.</div>`; D.innerHTML = ""; return; }
      const ts = this.est.tarefas || [];
      L.parentElement.classList.toggle("vazia", !ts.length);
      L.innerHTML = ts.length ? this.itens(ts) : `<div class="vazio">Nenhum trabalho ainda. Diga “Jarvis, faz um site…” ou escreva acima.</div>`;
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
        const div = $("#tr-dividir"); i.value = "";
        if (div.checked) {
          i.placeholder = "Dividindo em passos…"; const r = await J.api.post("/api/nucleo/projeto", { texto: v }).catch(() => ({ erro: "o núcleo não respondeu" })); i.placeholder = "O que é para fazer? (Enter)";
          if (!r.ok) { i.value = v; return recado("Não deu: " + (r.erro || "tente de novo")); }
          div.checked = false; this.sel = r.passos[0].id; return this.carregar();
        }
        const r = await J.api.post("/api/nucleo/portao", { texto: v, origem: "pc", quem: this.quem });
        if (r.feito) return J.api.post("/api/ilha", { acao: "aviso", titulo: r.feito });
        if (r.tarefa) { this.sel = r.tarefa.id; this.carregar(); }
      };
      const q = $("#tr-quem"); q.onchange = () => { this.quem = q.value; };
      if (!this.ias) J.api.get("/api/nucleo/ias").then((r) => { this.ias = r.ias || []; const s = $("#tr-quem"); if (s) s.innerHTML = this.opcoesQuem(); this.preencher(); }).catch(() => {});
      $("#tr-parar").onclick = async () => { if (await confirmar("Parar tudo agora?", "Trabalhos, mãos no PC, funções e ligação param na hora. Os trabalhos dá para tentar de novo depois.", "Parar tudo")) { await J.api.post("/api/parar_tudo", {}); this.carregar(); } };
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

  // ---------- A fazer ----------
  PG.afazer = {
    html() {
      const rap = [["Só anotar", ""], ["Em 10 min", 10], ["Em 1 hora", 60], ["Hoje 20h", "20"], ["Amanhã 9h", "a9"]];
      return `<form id="novo" class="af-novo"><div class="linha-campo"><input class="campo" id="af-txt" placeholder="O que é? (ex.: comprar pão na volta)" maxlength="200" aria-label="O que anotar"><button class="botao">Anotar</button></div>
        <div class="chips">${rap.map(([n, v], k) => `<button type="button" class="chip ${k ? "" : "on"}" data-r="${v}">${n}</button>`).join("")}<input class="campo" id="af-quando" type="datetime-local" aria-label="Outro horário" style="width:204px;height:30px"></div></form>
        <div class="duas"><div><h3 class="tit">A fazer</h3><div id="lista-t"></div><button class="recolher" id="ver-feitas"></button><div id="lista-feitas" hidden></div></div><div><h3 class="tit">Vou te lembrar</h3><div id="lemb-prox"></div></div></div>`;
    },
    linha: (t) => `<div class="linha ${t.feita ? "feita" : ""}" data-id="${t.id}"><button class="circ ${t.feita ? "on" : ""}" data-alt aria-label="Concluir"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></button><div class="t"><div>${h(t.texto)}</div></div><div class="acoes-l"><button class="icone-bt" data-apagar title="Apagar">${ic("lixo")}</button></div></div>`,
    preencher() {
      const ab = abertas(), fe = S.d.tarefas.filter((t) => t.feita), prox = S.d.lembretes.filter((l) => !l.avisado).sort((a, b) => a.quando - b.quando);
      $("#lista-t").innerHTML = ab.map(this.linha).join("") || `<div class="vazio">Tudo feito. Escreva acima ou diga “anota comprar pão”.</div>`;
      $("#ver-feitas").innerHTML = fe.length ? `${ic(this.verFeitas ? "menos" : "mais")} Feitas (${fe.length})` : "";
      $("#lista-feitas").hidden = !this.verFeitas || !fe.length; $("#lista-feitas").innerHTML = fe.slice(0, 50).map(this.linha).join("");
      $("#lemb-prox").innerHTML = prox.map((l) => `<div class="linha" data-lid="${l.id}"><div class="t"><div>${h(l.texto)}</div><div class="mini-t">${quandoTxt(l.quando)}</div></div><div class="acoes-l"><button class="icone-bt" data-apagar title="Apagar">${ic("lixo")}</button></div></div>`).join("") || `<div class="vazio">Nada marcado. Escolha um horário acima e eu aviso na ilha e no celular.</div>`;
    },
    montar(el) {
      this.preencher(); let esc = ""; const q = $("#af-quando"), bt = $("#novo .botao"), marca = (v) => { esc = v; $$("[data-r]", el).forEach((x) => x.classList.toggle("on", x.dataset.r === v)); bt.textContent = v === "" ? "Anotar" : "Me lembrar"; };
      $$("[data-r]", el).forEach((b) => b.onclick = () => { q.value = ""; marca(b.dataset.r); }); q.oninput = () => marca(q.value ? "data" : "");
      $("#novo").onsubmit = (e) => {
        e.preventDefault(); const i = $("#af-txt"), x = i.value.trim(); if (!x) return i.focus(); let d = new Date();
        if (esc === "data") d = new Date(q.value); else if (esc === "20") { d.setHours(20, 0, 0, 0); if (d < Date.now()) d.setDate(d.getDate() + 1); } else if (esc === "a9") { d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); } else d.setMinutes(d.getMinutes() + Number(esc));
        if (esc === "") J.api.post("/api/tarefas", { acao: "nova", texto: x }); else J.api.post("/api/lembretes", { acao: "novo", texto: x, quando: d.getTime() / 1000 });
        i.value = ""; q.value = ""; marca("");
      };
      $("#ver-feitas").onclick = () => { this.verFeitas = !this.verFeitas; this.preencher(); };
      $(".duas", el).onclick = (e) => {
        const l = e.target.closest(".linha"); if (!l) return; const lemb = l.dataset.lid;
        if (e.target.closest("[data-alt]")) { const b = e.target.closest("[data-alt]"), vira = !b.classList.contains("on"); b.classList.toggle("on", vira); l.classList.toggle("feita", vira); setTimeout(() => J.api.post("/api/tarefas", { acao: "alternar", id: l.dataset.id }), vira ? 420 : 0); }
        if (e.target.closest("[data-apagar]")) { l.style.opacity = .3; J.api.post(lemb ? "/api/lembretes" : "/api/tarefas", { acao: "apagar", id: lemb || l.dataset.id }); }
      };
      this.t = setInterval(() => this.preencher(), 30000);
    },
    sair() { clearInterval(this.t); },
    atualizar(parte) { if (parte === "tarefas" || parte === "lembretes") this.preencher(); },
  };

  // ---------- Memória: as notas dele e o que eu guardei ----------
  const CORES_PASTA = ["#66D4FF", "#FFC44D", "#FF7FA0", "#4BE38B", "#B9A6FF", "#FF9A4D", "#5FE0CF", "#E58BE8", "#9DB4D8", "#D8E06A"];
  /** O básico do que o Obsidian escreve, sem deixar passar HTML da nota. */
  function md(t) {
    const linha = (x) => h(x).replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, a, b) => `<button class="liga" data-liga="${a.split("#")[0]}">${b || a}</button>`).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>").replace(/`([^`]+)`/g, "<code>$1</code>");
    let out = "", tab = [], cod = null;
    const fecha = () => { if (!tab.length) return; const l = tab.filter((x) => !/^\s*\|[\s:|-]+\|?\s*$/.test(x)).map((x) => x.trim().replace(/^\||\|$/g, "").split("|")); out += `<div class="rola"><table>${l.map((c, i) => `<tr>${c.map((k) => i ? `<td>${linha(k.trim())}</td>` : `<th>${linha(k.trim())}</th>`).join("")}</tr>`).join("")}</table></div>`; tab = []; };
    for (const x of t.split("\n")) {
      if (/^\s*```/.test(x)) { fecha(); if (cod === null) cod = []; else { out += `<pre>${h(cod.join("\n"))}</pre>`; cod = null; } continue; }
      if (cod !== null) { cod.push(x); continue; }
      if (/^\s*\|/.test(x)) { tab.push(x); continue; } fecha(); let m;
      if ((m = x.match(/^(#{1,6})\s+(.+)/))) out += `<h4 class="n${Math.min(3, m[1].length)}">${linha(m[2])}</h4>`;
      else if ((m = x.match(/^(\s*)[-*]\s+(?:\[([ xX])\]\s+)?(.+)/))) out += `<p class="li" style="--f:${Math.min(3, Math.floor(m[1].length / 2))}">${m[2] === undefined ? "" : m[2] === " " ? "☐ " : "☑ "}${linha(m[3])}</p>`;
      else if (x.trim() && !/^\s*---+\s*$/.test(x)) out += `<p>${linha(x.replace(/^>\s?/, ""))}</p>`;
    }
    fecha(); if (cod) out += `<pre>${h(cod.join("\n"))}</pre>`; return out;
  }
  PG.memoria = {
    aba: "notas", d: null,
    html() {
      const n = S.d.memorias.length;
      return `<div class="mem-topo"><form id="mem-busca"><input class="campo" placeholder="Procure do seu jeito: receita, viagem, ideia…" aria-label="Procurar nas notas" autocomplete="off">${ic("lupa")}</form>
        <div class="chips"><button class="chip ${this.aba === "notas" ? "on" : ""}" data-aba-m="notas">Suas notas</button><button class="chip ${this.aba === "lista" ? "on" : ""}" data-aba-m="lista">Guardei de conversas${n ? ` (${n})` : ""}</button></div></div>
        ${this.aba === "lista" ? `<div class="cartao" style="padding:6px 18px"><div class="lista" id="mem-lista"></div></div>` : `<div class="mem-area" id="mem-area"><div class="mem-palco" id="mem-palco"></div><aside class="mem-nota" id="mem-nota" hidden></aside></div>`}`;
    },
    montar(el, extra) {
      $$("[data-aba-m]", el).forEach((b) => b.onclick = () => { this.aba = b.dataset.abaM; ir("memoria"); });
      const f = $("#mem-busca"), i = $("input", f); let t;
      f.onsubmit = (e) => { e.preventDefault(); this.procurar(i.value); };
      i.oninput = () => { clearTimeout(t); t = setTimeout(() => this.procurar(i.value), 220); };
      if (this.aba === "lista") { this.lista(); $("#mem-lista").onclick = (e) => { const ar = e.target.closest("[data-area]"); if (ar) { this.area = ar.dataset.area; return this.lista(i.value); } const b = e.target.closest("[data-apagar]"); if (b) J.api.post("/api/memorias", { acao: "apagar", id: b.dataset.apagar }); }; return; }
      $("#mem-nota").onclick = (e) => {
        const b = e.target.closest("button"); if (!b) return; const D = b.dataset;
        if ("fecha" in D) this.fechar(); else if (D.nota) this.abrir(D.nota); else if (D.fora) J.api.post("/api/abrir", { alvo: "obsidian://open?path=" + encodeURIComponent(D.fora) });
        else if (D.liga) { const id = this.mapa?.quem(D.liga.split("/").pop()); id ? this.abrir(id) : recado("Essa nota ainda não existe."); }
      };
      this.carregar(extra.nota);
    },
    async carregar(nota) {
      const p = $("#mem-palco"); let d; try { d = await J.api.get("/api/notas"); } catch (_) { d = { nos: [] }; } if (!p.isConnected) return; this.d = d;
      if (!d.nos.length) {
        p.innerHTML = `<div class="mem-vazio"><h3>${d.desligado ? "O Obsidian está desligado para mim" : d.conectado ? "Essa pasta ainda não tem notas" : "Ainda não achei suas notas"}</h3><p>${d.desligado ? "Ligue em Configurações, O que ele pode ver." : "Se você usa o Obsidian, cole aqui o caminho da pasta. Eu só leio no seu PC."}</p>${d.desligado ? "" : `<form id="mem-pasta" class="linha-campo"><input class="campo" placeholder="C:\\Users\\você\\Notas" aria-label="Pasta das notas" value="${h(d.pasta || "")}"><button class="botao">Usar esta pasta</button></form>`}</div>`;
        const f = $("#mem-pasta"); if (f) f.onsubmit = async (e) => { e.preventDefault(); const r = await J.api.post("/api/notas", { pasta: $("input", f).value }); r.ok ? this.carregar() : recado(r.erro); };
        return;
      }
      const ps = Object.entries(d.nos.reduce((o, n) => (o[n.pasta] = (o[n.pasta] || 0) + 1, o), {})).sort((a, b) => b[1] - a[1]).map((x) => x[0]), cor = (x) => CORES_PASTA[ps.indexOf(x) % CORES_PASTA.length];
      this.mapa = Mapa.montar(p, d, { cor, claro: () => S.d.ajustes.tema === "claro", abrir: (id) => id ? this.abrir(id) : this.fechar() });
      p.insertAdjacentHTML("beforeend", `<div class="mem-legenda">${ps.slice(0, 8).map((x) => `<span><i style="background:${cor(x)}"></i>${h(x)}</span>`).join("")}</div>`);
      const q = $("#mem-busca input").value; if (nota) this.abrir(nota); else if (q) this.procurar(q);
    },
    async procurar(q) {
      q = q.trim(); if (this.aba === "lista") return this.lista(q); if (!this.mapa) return; const vez = this.vez = (this.vez || 0) + 1;
      if (!q) { this.fechar(); return this.mapa.acender(null); }
      const r = await J.api.get("/api/notas?q=" + encodeURIComponent(q)), c = $("#mem-nota"); if (vez !== this.vez || !c) return;
      const l = r.achados || []; this.mapa.escolher(null); this.mapa.acender(l.length ? [...new Set(l.map((a) => a.rel))] : null); c.hidden = false; $("#mem-area").classList.add("com");
      c.innerHTML = l.length ? l.map((a) => `<button class="mem-achado" data-nota="${h(a.rel)}"><b>${h(a.nome)}</b>${a.titulo && a.titulo !== a.nome ? `<small>${h(a.titulo)}</small>` : ""}<span>${h(a.texto.replace(/[#*|>`\[\]]/g, " ").replace(/\s*-{3,}\s*/g, " ").replace(/\s+/g, " ").trim())}</span></button>`).join("") : `<div class="vazio">Não achei nada com “${h(q)}”. Tente outra palavra do assunto.</div>`;
    },
    async abrir(id) {
      const n = await J.api.get("/api/nota?id=" + encodeURIComponent(id)), c = $("#mem-nota"); if (n.erro || !c) return recado(n.erro || "Não abriu.");
      this.mapa?.escolher(this.d.nos.find((x) => x.id === id || x.nome === n.nome)?.id); c.hidden = false; $("#mem-area").classList.add("com");
      c.innerHTML = `<div class="mem-cab"><div><h3>${h(n.nome)}</h3><small>${h(n.pasta || "Geral")}, mudou ${new Date(n.t * 1000).toLocaleDateString("pt-BR", { day: "numeric", month: "long" })}</small></div><button class="icone-bt" data-fecha title="Fechar">${ic("x")}</button></div><div class="md">${md(n.texto.replace(/^#\s+.+\n?/, ""))}</div><button class="botao sec" data-fora="${h(n.caminho)}">Abrir no Obsidian</button>`; c.scrollTop = 0;
    },
    fechar() { const c = $("#mem-nota"); if (!c) return; c.hidden = true; $("#mem-area").classList.remove("com"); this.mapa?.escolher(null); this.mapa?.acender(null); },
    lista(q = "") {
      const nomes = S.d._.areas || {}, tem = Object.keys(nomes).filter((k) => S.d.memorias.some((m) => m.area === k)), area = tem.includes(this.area) ? this.area : "";
      const ms = S.d.memorias.filter((m) => (!area || m.area === area) && (!q || sem(m.texto).includes(sem(q)))).reverse();
      $("#mem-lista").innerHTML = (tem.length > 1 ? `<div class="chips mem-areas"><button class="chip ${area ? "" : "on"}" data-area="">Tudo</button>${tem.map((k) => `<button class="chip ${area === k ? "on" : ""}" data-area="${k}">${h(nomes[k])}</button>`).join("")}</div>` : "") + ms.map((m) => `<div class="linha"><div class="t">${h(m.texto)}</div><div class="acoes-l"><button class="icone-bt" data-apagar="${m.id}" title="Esquecer">${ic("lixo")}</button></div></div>`).join("") || `<div class="vazio">${q ? "Nada com isso." : "Conte algo importante numa conversa e eu guardo aqui. Exemplo: “lembra que meu treino é às 18h”."}</div>`;
    },
    sair() { this.mapa?.sair(); this.mapa = null; },
    atualizar(parte) { if (parte === "memorias" && this.aba === "lista") this.lista($("#mem-busca input").value); },
  };

  // ---------------- busca (Ctrl K): páginas e, pelas Configurações, os ajustes ----------------
  const INDICE = () => [
    ...PAGINAS.map((p) => ({ nome: p.nome, onde: "Página", p: p.id, ic: p.icone, chave: p.nome + " " + (p.desc || "") })),
    ...[["Cérebro (IA)", "cerebro", "chip", "ia gemini modelo"], ["Voz", "voz", "som", "voz falar antonio"], ["Personalizar o mascote", "personalizar", "pincel", "mascote cor olhos gorro"],
      ["Conexões: e-mail e agenda", "conexoes", "link", "whatsapp email gmail agenda conectar"], ["Celular e agendas", "celular", "celular", "celular app instalar android agenda google qr"],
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
    if (e.key === "Escape" && !$(".dialogo-fundo") && !Boas.aberta) guardarNaIlha();
  });

  // ---------------- eventos ao vivo ----------------
  J.eventos(async (ev) => {
    if (!S.d) return;
    Boas.evento(ev);
    if (ev.tipo === "ilha") {
      S.ilha = ev; atualizarStatus(); if (S.pagina === "inicio") PG.inicio.pintar();
      if (ev.modo === "repouso" && S.pagina === "conversa") $("#digitando")?.remove();
    } else if (ev.tipo === "dados" || ev.tipo === "conversa") {
      await recarregar(); redesenhar(ev.tipo === "conversa" ? "conversa" : ev.parte);
    } else if (ev.tipo === "mascote") {
      S.d.mascote = ev; J.aplicarTema(S.d.ajustes, S.d.mascote); euMascote.config(ev); PG.inicio.cena?.dados({ mascote: ev });
    } else if (ev.tipo === "ajustes") {
      S.d.ajustes = ev; J.aplicarTema(ev, S.d.mascote); atualizarLado();
    } else if (ev.tipo === "perfil") {
      S.d.perfil = ev; atualizarLado(); if (S.pagina === "inicio") PG.inicio.pintar();
    } else if (ev.tipo === "config") {
      S.d[ev.secao] = ev.valores; if (ev.secao === "entalho") atualizarIlha(); if (ev.secao === "cerebro") recarregar().then(() => redesenhar("cerebro"));
    } else if (ev.tipo === "nucleo") {
      if (ev.evento === "registro") return;
      if (S.pagina === "trabalhos") PG.trabalhos.carregar();
      clearTimeout(S.espTrab); S.espTrab = setTimeout(() => PG.inicio.verTrabalhos(), 400);
    } else if (ev.tipo === "pendentes") {
      S.d._.pendentes = ev.lista; atualizarPendentes();
    } else if (ev.tipo === "funcoes") {
      S.d._.funcoes = ev.lista || []; atualizarLado(); if (S.pagina === "funcoes") PG.funcoes.atualizar("funcoes");
      if (S.pagina === "inicio") { PG.inicio.pintar(); if (ev.nova) $(`.marco[data-f="${ev.id}"]`)?.classList.add("nasce"); }
    } else if (ev.tipo === "clima") {
      const { tipo, ...c } = ev; S.d._.clima = c; if (S.pagina === "inicio") PG.inicio.pintar();
    } else if (ev.tipo === "foto") {
      if (S.pagina === "celular") PG.celular.fotos();
    } else if (ev.tipo === "ir") {
      ir(ev.pagina, ev);
    } else if (ev.tipo === "humor") {
      euMascote.cara(ev.expressao); setTimeout(() => atualizarStatus(), 4000);
    } else if (ev.tipo === "erro") {
      $("#digitando")?.remove();
    }
  });

  // ---------------- boas-vindas (boas.js) ----------------
  function boasVindas(denovo = false) {
    Boas.abrir({ dados: S.d, janela, denovo, aoMudar: () => recarregar(), aoSair: async () => { await recarregar(); atualizarLado(); ir("inicio"); } });
  }

  // ---------------- começo ----------------
  (async () => {
    await recarregar();
    J.aplicarTema(S.d.ajustes, S.d.mascote);
    S.ilha = S.d._.ilha;
    montarNav();
    euMascote = Mascote.montar($("#eu-mascote"), S.d.mascote, "repouso");
    atualizarLado(); atualizarStatus(); atualizarIlha();
    ir(new URLSearchParams(location.search).get("p") || "inicio");
    PG.inicio.verTrabalhos(); setInterval(() => PG.inicio.verTrabalhos(), 20000);
    setInterval(() => { if (S.pagina === "inicio") PG.inicio.carregarResumo(); }, 90000);
    if (noQt) abrirJanela();
    const bv = S.d.boas || {};       // primeira vez, ou fechou no meio
    if (!bv.visto && (!S.d._.tem_chave || bv.passo)) boasVindas();
    window.addEventListener("resize", posicionarMarcador);
  })();
})();
