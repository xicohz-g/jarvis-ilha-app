/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Configurações do Jarvis: janela própria, aberta pelo item "Configurações" do app. */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const ic = J.icone, h = J.esc;
  const noQt = !/QtWebEngine/.test(navigator.userAgent);
  if (noQt) document.body.classList.add("navegador");
  const S = { d: null, pagina: "inicio", cx: null, cel: null, rosto: null };

  const PAGINAS = [
    { id: "inicio", nome: "Início", icone: "casa", c: ["#7EE36B", "#2E9E3A"], desc: "Tudo do Jarvis num lugar só." },
    { id: "preparo", nome: "O que instalar", icone: "baixar", c: ["#6CE0C6", "#118C7E"], desc: "Quase tudo já vem pronto. Aqui está o que falta, com o botão que resolve." },
    { id: "conversar", nome: "Conversar", icone: "conversar", c: ["#66D4FF", "#1A8FE0"], desc: "O jeito que o Jarvis fala com você." },
    { id: "personalizar", nome: "Personalizar", icone: "pincel", c: ["#FF8AD8", "#D63AA6"], desc: "Deixe o Jarvis do seu jeito — as mudanças aparecem na hora no topo da tela." },
    { id: "cerebro", nome: "Cérebro (IA)", icone: "chip", c: ["#C08BFF", "#7B3FE0"], grupo: "Assistente", desc: "Qual inteligência pensa pelo Jarvis." },
    { id: "funcoes", nome: "O que ele pode ver", icone: "olho", c: ["#FF9A70", "#E8530C"], desc: "Desligue o que você não quer que ele olhe." },
    { id: "voz", nome: "Voz", icone: "som", c: ["#FF6B8A", "#D7264D"], desc: "Como ele fala e por qual microfone ouve." },
    { id: "rotinas", nome: "Rotinas", icone: "raio", c: ["#FFD15C", "#E09400"], desc: "Várias coisas de uma vez, por um horário ou um pedido." },
    { id: "criar", nome: "Criar com IA", icone: "foguete", c: ["#FFB36B", "#F0561D"], desc: "Precisa de algo que só você usa? Descreva, a sua IA escreve e ele passa a saber fazer." },
    { id: "piloto", nome: "Ao vivo na tela", icone: "monitor", c: ["#5CE1FF", "#2F6BE8"], desc: "Ele vê a sua tela, mexe com um cursor próprio e te mostra onde clicar." },
    { id: "autonomia", nome: "O que ele faz sozinho", icone: "foguete", c: ["#B9A6FF", "#6E55E0"], desc: "Quanta liberdade ele tem para trabalhar e onde ele para." },
    { id: "entalho", nome: "Entalho", icone: "ilha", c: ["#7A9BFF", "#3D5AFE"], desc: "A ilha preta no topo da tela." },
    { id: "celular", nome: "Celular e agendas", icone: "celular", c: ["#4BE38B", "#13A04A"], grupo: "Conexões", desc: "Fale com o Jarvis pelo celular, de qualquer lugar, e ligue sua agenda." },
    { id: "rosto", nome: "Proteção com rosto", icone: "cadeado", c: ["#5CE1FF", "#0E8FB5"], desc: "O app só abre quando ele vê você." },
    { id: "conexoes", nome: "Conexões", icone: "link", c: ["#8FA6FF", "#4F63D9"], desc: "E-mail, agenda e o resto que o Jarvis pode olhar por você." },
    { id: "ligacoes", nome: "Ligações", icone: "telefone", c: ["#4BE38B", "#0E8F5A"], desc: "Ele liga e atende no seu WhatsApp, conversa como seu assistente e conta o que ficou combinado." },
    { id: "atalhos", nome: "Atalhos", icone: "teclado", c: ["#B5BBC8", "#5D6370"], desc: "Teclas e frases para chamar o Jarvis." },
    { id: "mais", nome: "Mais", icone: "mais3", c: ["#C9B8FF", "#7C6BD6"], desc: "Sobre, dados e sair." },
  ];
  const P = Object.fromEntries(PAGINAS.map((p) => [p.id, p]));
  const tile = (p) => `<span class="tile" style="--c1:${p.c[0]};--c2:${p.c[1]}">${ic(p.icone)}</span>`;
  const cab = (p) => `<div class="cab">${tile(p)}<div><h1>${p.id === "personalizar" ? "Personalizar " + h(S.d.perfil.assistente) : h(p.nome)}</h1><p>${h(p.desc)}</p></div></div>`;
  const alternar = (on, attrs) => `<button class="alternar ${on ? "on" : ""}" ${attrs}></button>`;
  const salvarCfg = (secao, valores) => { Object.assign(S.d[secao], valores); return J.api.post("/api/config", { secao, valores }); };
  const recarregar = async () => { S.d = await J.api.get("/api/estado"); };

  // ---------- janela ----------
  const janela = $("#janela");
  window.abrirJanela = (pagina) => {
    if (pagina && P[pagina]) ir(pagina);
    janela.classList.add("aberta");
    janela.animate([{ transform: "translateY(14px) scale(.965)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 420, easing: "cubic-bezier(.2,1.1,.3,1)" });
    setTimeout(marcador, 50);
  };
  function fechar() {
    const a = janela.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(10px) scale(.97)" }], { duration: 200, easing: "ease-in" });
    a.onfinish = () => { janela.classList.remove("aberta"); J.api.post("/api/host", { cmd: "esconder_config" }); if (noQt) window.close(); };
  }
  $("#bt-min").innerHTML = ic("minimizar"); $("#bt-fechar").innerHTML = ic("x");
  $("#bt-min").onclick = () => J.api.post("/api/host", { cmd: "minimizar_config" });
  $("#bt-fechar").onclick = fechar;
  $("#arrastar").addEventListener("mousedown", (e) => { if (e.button === 0) J.api.post("/api/host", { cmd: "arrastar_config" }); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$(".dialogo-fundo")) fechar(); });

  // ---------- lado ----------
  function montarNav() {
    let html = '<div class="marcador" id="marcador"></div>', grupo = null;
    for (const p of PAGINAS) {
      if (p.grupo && p.grupo !== grupo) { grupo = p.grupo; html += `<div class="grupo" style="text-transform:uppercase;letter-spacing:.06em;font-size:10.5px;font-weight:600">${h(grupo)}</div>`; }
      html += `<button class="item" data-p="${p.id}">${tile(p)}<span>${h(p.nome)}</span></button>`;
    }
    $("#nav").innerHTML = html;
    $$(".item").forEach((b) => b.onclick = () => ir(b.dataset.p));
    $("#busca-ic").innerHTML = ic("lupa");
  }
  function marcador() {
    const at = $(`.item[data-p="${S.pagina}"]`), m = $("#marcador");
    if (at && m) { m.style.transform = `translateY(${at.offsetTop}px)`; m.style.height = at.offsetHeight + "px"; }
  }
  let euM;
  function lado() {
    $("#eu-nome").textContent = S.d.perfil.assistente;
    const at = { "ctrl+space": "Ctrl+Espaço", "ctrl+alt+j": "Ctrl+Alt+J", f9: "F9", pagedown: "PageDown" }[S.d.ajustes.atalho] || "Ctrl+Espaço";
    $("#dica").innerHTML = `Dica: <kbd>${at}</kbd> para falar com o ${h(S.d.perfil.assistente)}`;
  }

  // busca: filtra a lista e acha ajustes pelo nome
  const PALAVRAS = { preparo: "instalar baixar falta programa cabo cable vb-cable driver chrome claude code ollama obsidian ouvido requisitos", conversar: "tom jeito falar apelido regras memoria", personalizar: "mascote cor olhos gorro acessorio nome visor corpo",
    cerebro: "ia gemini modelo inteligencia rapido", funcoes: "permissao olhar privacidade ligar desligar", voz: "voz falar microfone antonio francisca",
    rotinas: "bom dia horario automatico", entalho: "ilha topo hora tela cheia", celular: "celular app qr chave agenda google calendario 4g",
    rosto: "rosto camera trancar seguranca", conexoes: "whatsapp email gmail outlook hotmail drive google agenda calendario lg thinq casa ar tv obsidian clima arquivos spotify", ligacoes: "ligar atender telefone chamada whatsapp secretaria recado qr", criar: "minhas funcoes nova funcao codigo programar chatgpt claude cursor extensao personalizar", atalhos: "tecla atalho ctrl espaço", mais: "sobre sair dados versao licenca criador quem fez vender" };
  const sem = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  $("#busca-cfg").addEventListener("input", (e) => {
    const q = sem(e.target.value.trim());
    $$(".item").forEach((b) => { const p = P[b.dataset.p]; b.hidden = q && !sem(p.nome + " " + (PALAVRAS[p.id] || "")).includes(q); });
    $$(".grupo").forEach((g) => g.hidden = !!q);
    marcador();
  });
  $("#busca-cfg").addEventListener("keydown", (e) => { if (e.key === "Enter") { const b = $$(".item").find((x) => !x.hidden); if (b) ir(b.dataset.p); } });

  // ---------- navegação ----------
  let atual = null;
  function ir(id) {
    if (!S.d) { S.quer = id; return; }        // pediram uma página antes de os dados chegarem
    if (!P[id]) id = "inicio";
    S.pagina = id;
    $$(".item").forEach((b) => b.classList.toggle("ativo", b.dataset.p === id));
    marcador();
    if (atual && atual.sair) atual.sair();
    atual = PG[id];
    const el = $("#pagina"); el.className = "pagina entrando"; el.scrollTop = 0;
    el.innerHTML = cab(P[id]) + `<div id="corpo">${PG[id].html()}</div>`;
    PG[id].montar && PG[id].montar(el);
    setTimeout(() => el.classList.remove("entrando"), 340);
  }
  function redesenhar() {
    const el = $("#corpo"); if (!el || !atual) return;
    if (document.activeElement && el.contains(document.activeElement) && document.activeElement.matches("input,textarea,select")) return;
    const y = $("#pagina").scrollTop; el.innerHTML = atual.html(); atual.montar && atual.montar($("#pagina"), true); $("#pagina").scrollTop = y;
  }
  const ajusteLargo = (...a) => ajuste(...a).replace(`class="ajuste"`, `class="ajuste" style="flex-wrap:wrap"`);      // opções demais para caber do lado do texto
  const ajuste = (titulo, desc, controle, busca = "") => `<div class="ajuste" ${busca ? `data-busca="${busca}"` : ""}><div class="t"><b>${titulo}</b>${desc ? `<div class="mini-t">${desc}</div>` : ""}</div>${controle}</div>`;

  const PG = {};

  // ---------- Início ----------
  PG.inicio = {
    html() {
      const d = S.d, cx = S.cx || {}, cel = S.cel || {};
      const nCx = ["email", "agenda", "drive", "outlook", "lg", "obsidian"].filter((k) => cx[k] && (cx[k].conectado || cx[k].rodando)).length;
      const card = (id, titulo, valor, on) => `<button class="mini-card" data-ir="${id}"><span class="mini-ic" style="--c:${P[id].c[0]}">${ic(P[id].icone)}</span><b style="font-size:16px">${titulo}</b><span>${valor}</span>${on !== undefined ? `<small style="color:${on ? "var(--verde)" : "var(--texto-3)"}">${on ? "ligado" : "desligado"}</small>` : ""}</button>`;
      return `<div class="cartao" style="display:flex;align-items:center;gap:18px;margin-bottom:14px"><div style="width:84px;height:84px">${Mascote.svg(d.mascote, "feliz")}</div>
        <div><div style="font:600 20px var(--titulo)">Oi, ${h(d.perfil.nome)}. Aqui você ajusta tudo do ${h(d.perfil.assistente)}.</div>
        <div class="sub">Clique num cartão para ir direto. As mudanças valem na hora, na ilha, no app e no celular.</div></div></div>
        <div class="mini-grade" style="grid-template-columns:repeat(auto-fill,minmax(200px,1fr))">
        ${card("cerebro", "Cérebro", d._.tem_chave ? "Gemini conectado" : "Sem chave do Gemini", d._.tem_chave)}
        ${card("preparo", "O que instalar", "o que cada função precisa")}
        ${card("voz", "Voz", (d._.vozes.find((v) => v.id === d.ajustes.voz) || {}).nome || "Antônio", d.ajustes.falar)}
        ${card("celular", "Celular", cel.estado === "online" ? `online · ${cel.conectados || 0} conectado(s)` : "acesso desligado", cel.estado === "online")}
        ${card("conexoes", "Conexões", `${nCx} de 6 contas ligadas`)}
        ${card("ligacoes", "Ligações", d.ligacoes.ligado ? (d.ligacoes.atender ? "liga e atende por você" : "só liga por você") : "ainda não ligadas", d.ligacoes.ligado)}
        ${!d._.jarvis_x ? "" : card("rosto", "Proteção com rosto", d.rosto.ligado ? "pede seu rosto" : "abre direto", d.rosto.ligado)}
        ${card("funcoes", "O que ele pode ver", `${CONSULTAS.filter(([k]) => d.conexoes_on[k] !== false).length} de ${CONSULTAS.length} ligados`)}
        ${card("rotinas", "Rotinas", `${d.rotinas.length} criadas`)}
        ${card("personalizar", "Personalizar", "mascote, cores e nome")}</div>`;
    },
    montar(el) { el.querySelector("#corpo").onclick = (e) => { const b = e.target.closest("[data-ir]"); if (b) ir(b.dataset.ir); }; },
  };

  // ---------- O que instalar ----------
  PG.preparo = {
    html() {
      const its = S.prep; if (!its) return '<div class="vazio">Olhando o seu PC…</div>';
      const grupos = [...new Set(its.map((x) => x.grupo))];
      const lado = (x) => x.tem ? `<span class="selo-ok">${ic("check")} Pronto</span>` : x.estado === "baixando" ? '<span class="mini-t">Baixando…</span>'
        : `<button class="botao ${x.grupo.startsWith("Só") ? "sec" : ""}" data-prep="${x.id}" ${x.pagina ? `data-ir="${x.pagina}"` : ""}>${h(x.botao)}</button>`;
      return grupos.map((g) => `<h3 class="sec-t">${h(g)}</h3><div class="cartao" style="padding:4px 18px">${its.filter((x) => x.grupo === g).map((x) =>
        ajuste(`<span style="display:inline-flex;gap:8px;align-items:center">${ic(x.icone)} ${h(x.nome)}</span>`, h(x.para) + (x.erro ? `<br><span style="color:var(--vermelho)">Não baixou: ${h(x.erro)}</span>` : ""), lado(x))).join("")}</div>`).join("")
        + `<div style="display:flex;align-items:center;gap:12px;margin-top:14px"><button class="botao sec" id="prep-de-novo">${ic("seta")} Conferir de novo</button><span class="mini-t" id="prep-msg" role="status">O que for pequeno eu baixo sozinho, na hora de usar.</span></div>`;
    },
    async buscar() {
      const r = await J.api.get("/api/preparo").catch(() => null); if (!r) return;
      S.prep = r.itens; if (S.pagina !== "preparo") return;
      redesenhar(); clearTimeout(this.tt);
      if (r.itens.some((x) => x.estado === "baixando")) this.tt = setTimeout(() => this.buscar(), 3000);
    },
    montar(el, re) {
      $("#corpo").onclick = async (e) => {
        const b = e.target.closest("[data-prep]"), n = e.target.closest("#prep-de-novo");
        if (n) { n.disabled = true; $("#prep-msg").textContent = "Olhando o seu PC…"; return this.buscar(); }
        if (!b) return;
        if (b.dataset.ir) return ir(b.dataset.ir);
        b.disabled = true;
        const r = await J.api.post("/api/preparo", { id: b.dataset.prep });
        await this.buscar(); $("#prep-msg").textContent = r.texto || r.erro;
      };
      if (!re) this.buscar();
    },
    sair() { clearTimeout(this.tt); },
  };

  // ---------- Conversar ----------
  PG.conversar = {
    html() {
      const c = S.d.conversar;
      const chips = (campo, ops) => `<div class="chips">${ops.map(([k, n]) => `<button class="chip ${c[campo] === k ? "on" : ""}" data-campo="${campo}" data-v="${k}">${n}</button>`).join("")}</div>`;
      return `<div class="cartao" style="padding:4px 18px">
        ${ajuste("Jeito de falar", "Muda na próxima resposta.", chips("tom", [["amigo", "Amigo"], ["mordomo", "Mordomo (estilo J.A.R.V.I.S.)"], ["engracado", "Engraçado"], ["serio", "Sério"]]))}
        ${ajuste("Tamanho das respostas", "", chips("tamanho", [["curto", "Curtas"], ["medio", "Médias"], ["detalhado", "Detalhadas"]]))}
        ${ajuste("Seu nome", "", `<input class="campo" id="c-nome" value="${h(S.d.perfil.nome)}" style="width:220px" maxlength="30">`)}
        ${ajuste("Como ele te chama", "Deixe vazio para usar seu nome. Ex.: senhor, chefe.", `<input class="campo" id="c-apelido" value="${h(c.apelido || "")}" style="width:220px" maxlength="30">`)}
        ${ajuste("Usar o que ele sabe de você", "As lembranças da Memória entram na conversa.", alternar(c.usar_memoria, 'data-alt="usar_memoria"'))}</div>
        <div class="cartao" style="margin-top:14px"><h3>Regras suas</h3><div class="sub" style="margin-bottom:10px">Coisas que ele sempre deve seguir. Ex.: “responda sempre em português”, “me chame para beber água à tarde”.</div>
          <textarea class="campo" id="c-regras" maxlength="1500">${h(c.regras || "")}</textarea>
          <div style="display:flex;justify-content:space-between;margin-top:10px"><button class="botao sec" id="c-limpar">${ic("lixo")} Limpar a conversa</button><button class="botao" id="c-salvar">Salvar regras</button></div></div>`;
    },
    montar(el) {
      const c = $("#corpo");
      c.onclick = (e) => {
        const ch = e.target.closest("[data-campo]");
        if (ch) { salvarCfg("conversar", { [ch.dataset.campo]: ch.dataset.v }); $$(`[data-campo="${ch.dataset.campo}"]`).forEach((x) => x.classList.toggle("on", x === ch)); }
        const al = e.target.closest("[data-alt]");
        if (al) { const on = !al.classList.contains("on"); al.classList.toggle("on", on); salvarCfg("conversar", { [al.dataset.alt]: on }); }
      };
      $("#c-nome").onchange = (e) => J.api.post("/api/perfil", { nome: e.target.value.trim() || "você" });
      $("#c-apelido").onchange = (e) => salvarCfg("conversar", { apelido: e.target.value.trim() });
      $("#c-salvar").onclick = (e) => { salvarCfg("conversar", { regras: $("#c-regras").value }); e.target.textContent = "Salvo"; setTimeout(() => e.target.textContent = "Salvar regras", 1500); };
      $("#c-limpar").onclick = (e) => { J.api.post("/api/conversa", { acao: "limpar" }); e.target.closest("button").textContent = "Conversa limpa"; };
    },
  };

  // ---------- Personalizar ----------
  const PALETAS = {
    corpo: ["#F2F4F7", "#CFEFD9", "#FFD9C2", "#E4D8FF", "#FFF2A8", "#CDEBFF", "#FFD6E5", "#8E939E", "#FFC94D", "#2B2E36"],
    visor: ["#14161A", "#0F2A2E", "#2A1640", "#0E2A1E", "#3A1418", "#1A2440"],
    olhos: ["#7CFF6B", "#5CE1FF", "#FF6BD6", "#FFC84D", "#FFFFFF", "#FF5D62", "#A98BFF", "#4BE38B"],
  };
  PG.personalizar = {
    previa: "feliz",
    html() {
      const m = S.d.mascote;
      const cores = (campo) => `<div class="cores">${PALETAS[campo].map((c) => `<button class="cor ${m[campo].toLowerCase() === c.toLowerCase() ? "on" : ""}" style="background:${c}" data-cor="${campo}" data-v="${c}" title="${c}"></button>`).join("")}
        <label class="cor livre ${PALETAS[campo].some((c) => c.toLowerCase() === m[campo].toLowerCase()) ? "" : "on"}" title="Escolher outra cor"><input type="color" data-livre="${campo}" value="${m[campo]}"></label></div>`;
      return `<div class="perso">
        <div class="cartao vitrine"><div class="palco-m"><div id="vitrine-m"></div></div>
          <div class="chips" style="justify-content:center">${Mascote.EXPRESSOES.map(([k, n]) => `<button class="chip ${this.previa === k ? "on" : ""}" data-ex="${k}">${n}</button>`).join("")}</div></div>
        <div>
          <div class="cartao secao-p"><div class="ajuste" style="padding:0;border:0"><div class="t"><b>Nome</b><div class="mini-t">Também é como você chama: “${h(S.d.perfil.assistente)}, …”</div></div>
            <input class="campo" id="p-nome" value="${h(S.d.perfil.assistente)}" maxlength="24" style="width:200px"></div></div>
          <div class="cartao secao-p"><h4>Corpo</h4>${cores("corpo")}<h4 style="margin-top:16px">Visor</h4>${cores("visor")}</div>
          <div class="cartao secao-p"><h4>Olhos</h4>${cores("olhos")}<div class="mini-t" style="margin-top:8px">A cor dos olhos também pinta o app e a ilha.</div>
            <h4 style="margin-top:16px">Formato</h4><div class="formas">${Mascote.FORMATOS.map(([k, n]) => `<button class="forma ${m.formato === k ? "on" : ""}" data-forma="${k}"><div class="m">${Mascote.svg({ ...m, formato: k }, "repouso", { acessorio: "nenhum" })}</div>${n}</button>`).join("")}</div></div>
          <div class="cartao secao-p"><h4>Acessório</h4><div class="formas">${Mascote.ACESSORIOS.map(([k, n]) => `<button class="forma ${m.acessorio === k ? "on" : ""}" data-acess="${k}"><div class="m">${Mascote.svg({ ...m, acessorio: k }, "repouso")}</div>${n}</button>`).join("")}</div></div>
        </div></div>`;
    },
    montar() {
      const c = $("#corpo");
      this.vit = Mascote.montar($("#vitrine-m"), S.d.mascote, this.previa);
      const salvar = (mud) => { Object.assign(S.d.mascote, mud); J.aplicarTema(S.d.ajustes, S.d.mascote); J.api.post("/api/mascote", mud); euM.config(S.d.mascote); };
      c.onclick = (e) => {
        const t = e.target;
        const ex = t.closest("[data-ex]"); if (ex) { this.previa = ex.dataset.ex; $$("[data-ex]").forEach((b) => b.classList.toggle("on", b === ex)); this.vit.cara(this.previa); return; }
        const co = t.closest("[data-cor]"); if (co) { salvar({ [co.dataset.cor]: co.dataset.v }); return this.refazer(); }
        const f = t.closest("[data-forma]"); if (f) { salvar({ formato: f.dataset.forma }); return this.refazer(); }
        const a = t.closest("[data-acess]"); if (a) { salvar({ acessorio: a.dataset.acess }); return this.refazer(); }
      };
      $$("[data-livre]").forEach((i) => i.addEventListener("change", () => { salvar({ [i.dataset.livre]: i.value }); this.refazer(); }));
      $$("[data-livre]").forEach((i) => i.addEventListener("input", () => { S.d.mascote[i.dataset.livre] = i.value; this.vit.config(S.d.mascote); }));
      $("#p-nome").addEventListener("change", (e) => { const n = e.target.value.trim() || "Jarvis"; S.d.perfil.assistente = n; J.api.post("/api/perfil", { assistente: n }); lado(); });
    },
    refazer() { const y = $("#pagina").scrollTop; $("#corpo").innerHTML = this.html(); this.montar(); $("#pagina").scrollTop = y; },
  };

  // ---------- Cérebro ----------
  const LINK_CHAVE = { gemini: "https://aistudio.google.com/apikey", claude: "https://console.anthropic.com/settings/keys", openai: "https://platform.openai.com/api-keys" };
  const COR_CEREBRO = { gemini_live: ["#66D4FF", "#7B3FE0"], claude: ["#FFB27A", "#D9713F"], openai: ["#7BE3B4", "#1F9E6E"], ollama: ["#C9CDD6", "#5D6270"] };
  PG.cerebro = {
    html() {
      const c = S.d.cerebro, cs = S.d._.cerebros || [], rec = S.d._.recursos || {};
      const card = (x) => {
        const [c1, c2] = COR_CEREBRO[x.id] || ["#888", "#444"];
        const selo = x.em_uso ? "Em uso" : x.pronto ? "Pronto" : h(x.motivo);
        const kid = x.id === "gemini_live" ? "gemini" : x.id, chave = x.precisa_chave || kid === "gemini" ? `<form class="linha-campo" data-chave="${kid}" style="margin-top:8px">
            <input class="campo" type="password" name="k" placeholder="${x.chave_salva ? "Chave salva ✓ (cole outra para trocar)" : "Cole a chave aqui"}" autocomplete="off">
            <button class="botao sec">Salvar</button></form>
            <div class="mini-t" style="margin-top:4px">Pegue a chave em <a href="#" data-link="${LINK_CHAVE[kid]}">${LINK_CHAVE[kid].replace("https://", "")}</a></div>` : "";
        return `<div class="conexao ${x.em_uso ? "on" : ""}"><div class="topo"><span class="tile" style="--c1:${c1};--c2:${c2}">${ic("chip")}</span><b>${h(x.nome)}</b><span class="selo">${selo}</span></div>
          <div class="sub">${h(x.desc)}</div>
          ${x.em_uso ? "" : `<div class="acoes-c"><button class="botao ${x.pronto ? "" : "sec"}" data-usar="${x.id}" ${x.pronto ? "" : "disabled"}>Usar este</button></div>`}${chave}</div>`;
      };
      const ias = rec.ias || {}, cc = ias.claude_code || {}, ol = ias.ollama || {};
      const linhas = [
        ["monitor", "Seu PC", `${rec.apps || 0} programas que eu abro pelo nome`],
        ["chip", "Claude Code", cc.ok ? "Instalado: só uso quando você diz para passar para o Claude" : "Não instalado"],
        ["chip", "Llama (Ollama)", ol.ok ? `Ligado (${(ol.modelos || []).slice(0, 2).join(", ")})` : ol.instalado ? "Instalado, desligado (eu ligo quando precisar)" : "Não instalado"],
        ["celular", "Celular", "O app do Jarvis no seu celular"],
      ];
      return `<h3 class="sec-t">Qual IA pensa por mim</h3>
        <div class="cfg-grade" style="grid-template-columns:repeat(2,1fr)">${cs.map(card).join("")}</div>
        <p class="mini-t" style="margin:8px 2px 0">Se a escolhida falhar, eu volto sozinho para o Gemini ao vivo.</p>
        <h3 class="sec-t">Gemini grátis hoje</h3><div class="cartao" style="padding:12px 16px" id="uso-ia"><span class="mini-t">Contando…</span></div>
        <p class="mini-t" style="margin:8px 2px 0">São dois Geminis diferentes. <b>O que me faz pensar é a API gratuita</b>: usa a sua chave do Google AI Studio e tem limite por dia, contado aqui. <b>O aplicativo Gemini</b> (gemini.google.com) é o site de conversa: tem o limite dele, à parte, e eu só uso se você pedir “pergunta no Gemini”. Assinar o aplicativo não aumenta o limite da API.</p>
        <h3 class="sec-t">O que eu tenho à disposição <button class="chip" id="rec-atualizar" style="margin-left:auto">${ic("seta")} Atualizar</button></h3>
        <div class="cartao" style="padding:4px 16px">${linhas.map(([i, n, t]) => ajuste(n, t, "")).join("")}</div>
        <h3 class="sec-t">Suas contas</h3>
        <div class="cartao" style="padding:10px 16px">
          <p class="mini-t" style="margin:0 0 8px">Sites onde você já tem conta. Eu uso o navegador onde você está logado — nunca peço nem guardo senha.</p>
          <div class="chips" id="contas">${(rec.contas || []).map((x, i) => `<span class="chip on">${h(x.site)}${x.para ? " · " + h(x.para) : ""} <b data-tirar-conta="${i}" style="cursor:pointer;margin-left:4px">×</b></span>`).join("") || '<span class="mini-t">Nenhuma ainda. Fale “tenho conta na Hotmart, uso pra vender” ou adicione aqui.</span>'}</div>
          <form class="linha-campo" id="conta-nova" style="margin-top:10px"><input class="campo" name="site" placeholder="Site (ex.: Hotmart)"><input class="campo" name="para" placeholder="Para que você usa"><button class="botao sec">Adicionar</button></form></div>
        <div class="cartao" style="margin-top:14px;padding:4px 16px">
          ${ajuste("Voz ao vivo", "A voz do Gemini ao vivo.", `<div class="chips">${["Charon", "Orus", "Puck", "Fenrir", "Kore", "Aoede"].map((v) => `<button class="chip ${(c.voz_live || "Charon") === v ? "on" : ""}" data-vlive="${v}">${v}</button>`).join("")}</div>`)}
          ${ajuste("Testar", "Mando um “oi” e a resposta aparece na ilha.", `<button class="botao sec" id="testar">${ic("play")} Testar</button>`)}</div>`;
    },
    async uso() {
      const u = await J.api.get("/api/uso_ia").catch(() => null), el = $("#uso-ia"); if (!el) return;
      if (!u) { el.innerHTML = '<span class="mini-t">Não consegui contar agora.</span>'; return; }
      const hora = new Date(u.vira * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
      el.innerHTML = `<div class="t"><b>${u.pedidos} ${u.pedidos === 1 ? "pedido" : "pedidos"}</b> <span class="mini-t">${u.tokens.toLocaleString("pt-BR")} tokens. A conta do Google zera às ${hora}.</span></div>
        ${u.modelos.map((m) => `<div class="uso-l"><span>${h(m.modelo)}</span><span class="mini-t">${m.pedidos}${m.limite ? " de " + m.limite : ""}${m.falhas ? `, ${m.falhas} falharam` : ""}</span>${m.limite ? `<div class="tr-barra"><i style="width:${Math.min(100, 100 * m.pedidos / m.limite)}%"></i></div>` : ""}</div>`).join("")}
        ${u.descansando.length ? `<div class="mini-t" style="margin-top:6px">Descansando: ${u.descansando.map((d) => `${h(d.modelo)} (${h(d.motivo)}) até ${new Date(d.ate * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`).join("; ")}. Enquanto isso uso outro modelo.</div>` : ""}`;
    },
    montar() {
      const corpo = $("#corpo");
      this.uso();
      corpo.onclick = async (e) => {
        const u = e.target.closest("[data-usar]"); if (u) { await salvarCfg("cerebro", { principal: u.dataset.usar }); S.d._.cerebros.forEach((x) => x.em_uso = x.id === u.dataset.usar); redesenhar(); }
        const vl = e.target.closest("[data-vlive]"); if (vl) { salvarCfg("cerebro", { voz_live: vl.dataset.vlive }); redesenhar(); }
        const lk = e.target.closest("[data-link]"); if (lk) { e.preventDefault(); J.api.post("/api/abrir", { alvo: lk.dataset.link }); }
        if (e.target.closest("#rec-atualizar")) { e.target.closest("#rec-atualizar").textContent = "Olhando o PC…"; const r = await J.api.post("/api/config", { secao: "recursos" }); S.d._.recursos = r.recursos; redesenhar(); }
        const tc = e.target.closest("[data-tirar-conta]"); if (tc) { const lista = (S.d._.recursos.contas || []).filter((_, i) => i !== +tc.dataset.tirarConta); await J.api.post("/api/contas", { contas: lista }); S.d._.recursos.contas = lista; redesenhar(); }
        if (e.target.closest("#testar")) { J.api.post("/api/falar", { texto: "Me dá um oi curtinho e diz qual IA você é." }); e.target.closest("#testar").textContent = "Olhe a ilha ↑"; }
      };
      corpo.onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        if (f.dataset.chave) { const k = f.k.value.trim(); if (!k) return; const r = await J.api.post("/api/config", { secao: "chaves", valores: { [f.dataset.chave]: k } }); if (r.erro) { const m = $(".mini-t", f.parentNode) || f; m.textContent = r.erro; return; } S.d._.cerebros = r.cerebros; redesenhar(); }
        if (f.id === "conta-nova") { const site = f.site.value.trim(); if (!site) return; const lista = [...(S.d._.recursos.contas || []), { site, para: f.para.value.trim() }]; await J.api.post("/api/contas", { contas: lista }); S.d._.recursos.contas = lista; redesenhar(); }
      };
    },
  };

  // ---------- O que ele pode ver ----------
  const CONSULTAS = [["whatsapp", "WhatsApp", "chat", "Ler quem mandou mensagem e preparar respostas"], ["email", "E-mail", "email", "Ler os não lidos e preparar e-mails"], ["agenda", "Agenda", "calendario", "Ver seus compromissos"], ["drive", "Google Drive", "nuvem", "Achar e ler seus documentos"], ["outlook", "Outlook", "email", "Ler os e-mails não lidos"], ["casa", "Casa (LG ThinQ)", "casa", "Ver e ligar os aparelhos"],
    ["clima", "Clima", "sol", "Dizer o tempo da sua cidade"], ["obsidian", "Obsidian", "livro", "Procurar e anotar nas suas notas"], ["arquivos", "Arquivos do PC", "pasta", "Achar arquivos pelo nome"], ["pc", "Estado do PC", "monitor", "Memória, processador e disco"]];
  PG.funcoes = {
    html() {
      const lin = (lista, secao) => lista.map(([k, n, i, d]) => ajuste(`<span style="display:inline-flex;gap:8px;align-items:center">${ic(i)} ${n}</span>`, d, alternar(S.d[secao][k] !== false, `data-sec="${secao}" data-k="${k}"`))).join("");
      return `<div class="cartao">${lin(CONSULTAS, "conexoes_on")}</div>`;
    },
    montar() {
      $("#corpo").onclick = (e) => { const a = e.target.closest("[data-sec]"); if (!a) return; const on = !a.classList.contains("on"); a.classList.toggle("on", on); salvarCfg(a.dataset.sec, { [a.dataset.k]: on }); };
    },
  };

  // ---------- Voz ----------
  const escutaTxt = (e) => ({ ouvindo: "Ouvindo agora.", preparando: "Preparando o ouvido… na primeira vez baixa 480 MB.", erro: `Não consegui ouvir: ${h((e || {}).erro || "")}. Tento de novo sozinho.` }[(e || {}).estado] || "Ligando…");
  PG.voz = {
    html() {
      const a = S.d.ajustes;
      const mv = a.modo_voz || "apertar";
      const modo = (k, n) => `<button class="chip ${mv === k ? "on" : ""}" data-modo-voz="${k}">${n}</button>`;
      return `<div class="cartao" style="padding:4px 18px">${ajusteLargo("Como eu ouço você", { apertar: "Aperte o atalho (ou a ilha) uma vez e fale; eu paro quando você fica quieto.", segurar: "Segure o atalho enquanto fala; soltou, eu respondo.", conversa: "Aperte uma vez e converse: depois que eu respondo, já ouço de novo. Para quando você fica quieto ou aperta o atalho.", chamar: `Comece a frase por “${h(S.d.perfil.assistente)}” e eu respondo. O resto eu ignoro: o nome é procurado aqui no PC, sem gravar e sem mandar para a internet. O atalho continua valendo.<br><span id="v-escuta" style="color:var(--texto)">${escutaTxt(S.d._.escuta)}</span>` }[mv], `<div class="chips" style="flex:1 0 100%;margin-top:4px">${modo("apertar", "Apertar e falar")}${modo("segurar", "Segurar para falar")}${modo("conversa", "Voz ativa")}${modo("chamar", "Sempre ouvindo")}</div>`)}
        ${ajuste("Tomar iniciativa", "Quando um trabalho precisa de você (começar, publicar, uma pergunta do Claude), eu falo primeiro e já ouço a sua resposta.", alternar(a.iniciativa !== false, 'data-aj2="iniciativa"'))}
        ${ajuste("Falar as respostas", "Desligado, ele só escreve na ilha. Pelo celular ele sempre fala.", alternar(a.falar, 'data-aj="falar"'))}
        ${ajuste("Microfone", "Qual microfone o Jarvis ouve no PC.", `<select class="campo" id="v-mic" style="width:300px"><option value="">Padrão do Windows</option></select>`)}</div>
        <h3 style="font:600 13px var(--titulo);color:var(--texto-2);margin:22px 0 8px">Vozes</h3>
        <div class="cfg-grade">${S.d._.vozes.map((v) => `<div class="conexao ${a.voz === v.id ? "on" : ""}"><div class="topo"><span class="tile" style="--c1:#FF6B8A;--c2:#D7264D">${ic("som")}</span><b>${h(v.nome)}</b><span class="selo">${a.voz === v.id ? "Em uso" : ""}</span></div>
          <div class="sub">${h(v.tipo)}</div><div class="acoes-c"><button class="botao sec" data-ouvir="${v.id}">${ic("play")} Ouvir</button>${a.voz === v.id ? "" : `<button class="botao" data-usar="${v.id}">Usar</button>`}</div></div>`).join("")}</div>`;
    },
    async montar() {
      $("#corpo").onclick = (e) => {
        const al = e.target.closest("[data-aj]"); if (al) { const on = !al.classList.contains("on"); al.classList.toggle("on", on); S.d.ajustes.falar = on; J.api.post("/api/ajustes", { falar: on }); }
        const al2 = e.target.closest("[data-aj2]"); if (al2) { const on = !al2.classList.contains("on"); al2.classList.toggle("on", on); S.d.ajustes.iniciativa = on; J.api.post("/api/ajustes", { iniciativa: on }); }
        const mv = e.target.closest("[data-modo-voz]"); if (mv) { S.d.ajustes.modo_voz = mv.dataset.modoVoz; J.api.post("/api/ajustes", { modo_voz: mv.dataset.modoVoz }); redesenhar(); }
        const o = e.target.closest("[data-ouvir]"); if (o) J.api.post("/api/voz", { acao: "exemplo", voz: o.dataset.ouvir });
        const u = e.target.closest("[data-usar]"); if (u) { S.d.ajustes.voz = u.dataset.usar; J.api.post("/api/ajustes", { voz: u.dataset.usar }); redesenhar(); }
      };
      const mics = (await J.api.get("/api/microfones_pc")).lista || [];
      const sel = $("#v-mic"); if (!sel) return;
      sel.innerHTML = `<option value="">Padrão do Windows</option>` + mics.map((m) => `<option ${S.d.ajustes.microfone === m ? "selected" : ""}>${h(m)}</option>`).join("");
      sel.onchange = () => { S.d.ajustes.microfone = sel.value; J.api.post("/api/ajustes", { microfone: sel.value }); };
    },
  };

  // ---------- Rotinas ----------
  PG.rotinas = {
    html() {
      return `<div class="cartao" style="padding:4px 18px">${S.d.rotinas.map((r) => {
        const g = r.gatilho || {};
        const quando = g.tipo === "hora" ? `Às ${h(g.hora)} · ${(g.dias || []).length === 7 ? "todo dia" : (g.dias || []).join() === "0,1,2,3,4" ? "dias úteis" : (g.dias || []).length + " dias"}` : g.tipo === "cada" ? `A cada ${g.minutos} minutos` : "Quando você pedir";
        return ajuste(h(r.nome), quando, `<div style="display:flex;gap:8px;align-items:center"><button class="botao sec" data-rodar="${r.id}">${ic("play")} Rodar</button>${alternar(r.ligada, `data-ligar="${r.id}"`)}</div>`);
      }).join("") || '<div class="vazio">Nenhuma rotina.</div>'}</div>
      <button class="botao" id="r-editar" style="margin-top:14px">${ic("raio")} Criar e editar no app</button>
      <p class="sub">Por voz: “${h(S.d.perfil.assistente)}, bom dia” roda a rotina Bom dia. Para criar, é só falar: “todo dia útil às 8, abre o e-mail e me diz o tempo”.</p>`;
    },
    montar() {
      $("#corpo").onclick = (e) => {
        const r = e.target.closest("[data-rodar]"); if (r) J.api.post("/api/rotinas", { acao: "rodar", id: r.dataset.rodar });
        const l = e.target.closest("[data-ligar]"); if (l) { const rot = S.d.rotinas.find((x) => x.id === l.dataset.ligar); J.api.post("/api/rotinas", { acao: "salvar", rotina: { ...rot, ligada: !rot.ligada } }); }
        if (e.target.closest("#r-editar")) J.api.post("/api/host", { cmd: "abrir_app", pagina: "rotinas" });
      };
    },
  };

  // ---------- Entalho (ilha) ----------
  PG.entalho = {
    html() {
      const e = S.d.entalho;
      return `<div class="cartao" style="text-align:center"><div class="ilha-demo"><div style="position:absolute;left:50%;top:0;transform:translateX(-50%);background:#000;border-radius:0 0 17px 17px;height:34px;padding:0 12px;display:flex;align-items:center;gap:8px;color:#fff">
          <div style="width:22px;height:22px">${Mascote.svg(S.d.mascote, "repouso")}</div><i style="width:7px;height:7px;border-radius:50%;background:#5BE38A"></i>${e.hora !== false ? `<b class="num" style="font-size:13px">${new Date().toTimeString().slice(0, 5)}</b>` : ""}</div></div>
        <div class="sub" style="margin:12px 0 8px">Veja na ilha de verdade, lá no topo da tela:</div>
        <div class="chips" style="justify-content:center">${[["ouvindo", "Ouvindo"], ["pensando", "Pensando"], ["falando", "Falando"], ["aviso", "Aviso"], ["trabalhando", "Trabalhando"]].map(([k, n]) => `<button class="chip" data-demo="${k}">${n}</button>`).join("")}</div></div>
        <div class="cartao" style="margin-top:14px;padding:4px 18px">
        ${ajuste("Mostrar a ilha na tela", "Desligada, eu continuo ouvindo pelo atalho e abro pelo ícone perto do relógio. Também vale dizer “desativar ilha”.", alternar(e.ligada !== false, 'data-e="ligada"'))}
        ${ajuste("Mostrar a hora", "", alternar(e.hora !== false, 'data-e="hora"'))}
        ${ajuste("Esconder em tela cheia", "Some quando um jogo ou vídeo está em tela cheia.", alternar(e.esconder_tela_cheia !== false, 'data-e="esconder_tela_cheia"'))}
        ${ajuste("Ao clicar na ilha", "", `<div class="chips"><button class="chip ${e.clique !== "falar" ? "on" : ""}" data-clique="abrir">Abrir o app</button><button class="chip ${e.clique === "falar" ? "on" : ""}" data-clique="falar">Começar a ouvir</button></div>`)}</div>`;
    },
    montar() {
      $("#corpo").onclick = (ev) => {
        const d = ev.target.closest("[data-demo]"); if (d) J.api.post("/api/ilha", { acao: "demo", modo: d.dataset.demo });
        const a = ev.target.closest("[data-e]"); if (a) { const on = !a.classList.contains("on"); a.classList.toggle("on", on); salvarCfg("entalho", { [a.dataset.e]: on }); }
        const c = ev.target.closest("[data-clique]"); if (c) { salvarCfg("entalho", { clique: c.dataset.clique }); $$("[data-clique]").forEach((x) => x.classList.toggle("on", x === c)); }
      };
    },
  };

  // ---------- Celular e agendas ----------
  PG.celular = {
    novo() {
      const n = S.celNovo; if (!n || n.erro && !n.tunel) return `<div class="cartao"><b>Jarvis no celular</b><div class="sub">${h((n && n.erro) || "Olhando…")}</div></div>`;
      const t = { no_ar: ["online", "No ar: o celular acha o PC de qualquer lugar"], ligando: ["ligando", "Ligando…"], baixando: ["ligando", "Baixando o que falta…"], erro: ["erro", n.erro || "Deu erro no túnel"], desligado: ["desligada", "Desligado"] }[n.tunel] || ["desligada", ""];
      return `<div class="cartao"><div class="rot-topo"><div><b>Jarvis no celular</b><div class="mini-t">Voz ao vivo, trabalhos, aprovações e o PC na mão, até no 4G.</div></div>${alternar(n.ligado, 'id="cn-on" aria-label="Acesso pelo celular"')}</div>
        <div style="margin-top:12px"><span class="estado-dot ${t[0]}"><i></i>${h(t[1])}</span></div>
        ${n.aparelhos.map((a) => `<div class="linha" style="margin-top:8px"><span class="tile" style="--c1:#8FE8FF;--c2:#1A8FE0">${ic("celular")}</span><div class="t"><div>${h(a.nome || "Celular")}</div><div class="mini-t">${a.online ? "conectado agora" : "visto em " + new Date(a.visto * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</div></div><button class="botao sec" data-cn-tirar="${h(a.id)}">Tirar acesso</button></div>`).join("")}
        <button class="botao" id="cn-parear" style="margin-top:14px">${ic("mais")} ${n.aparelhos.length ? "Conectar outro celular" : "Instalar o app e conectar"}</button></div>`;
    },
    async buscar() {
      const n = await J.api.get("/api/nucleo/celular").catch(() => null); if (!n) return;
      S.celNovo = n; const el = $("#cn"); if (S.pagina === "celular" && el) el.innerHTML = this.novo();
    },
    ligarNovo() {
      const el = $("#cn");
      el.onclick = async (e) => {
        const on = e.target.closest("#cn-on"); if (on) { const v = !on.classList.contains("on"); on.classList.toggle("on", v); await J.api.post("/api/nucleo/celular", { acao: v ? "ligar" : "desligar" }); return this.buscar(); }
        const t = e.target.closest("[data-cn-tirar]"); if (t) { await J.api.post("/api/nucleo/celular", { acao: "tirar", id: t.dataset.cnTirar }); return this.buscar(); }
        if (e.target.closest("#cn-parear")) { localStorage.setItem("cel-outro", "1"); J.api.post("/api/host", { cmd: "abrir_app", pagina: "celular" }); }
      };
      this.buscar(); clearInterval(this.tt);
      this.tt = setInterval(() => (S.pagina === "celular" ? this.buscar() : clearInterval(this.tt)), 2500);
    },
    html() {
      const cx = S.cx || {};
      const ag = cx.agenda || {};
      return `<div id="cn">${this.novo()}</div>
        <div class="cartao" style="margin-top:14px"><div class="rot-topo"><div><b>Google Agenda</b><div class="mini-t">Ele lê seus compromissos (só leitura).</div></div><span class="selo estado-dot ${ag.conectado ? "online" : ""}"><i></i>${ag.conectado ? "Conectada" : "Não conectada"}</span></div>
          ${ag.conectado ? `<div id="ag-lista" class="lista" style="margin-top:10px"><div class="vazio">Carregando…</div></div><button class="botao sec" id="ag-sair" style="margin-top:10px">Desconectar</button>`
            : `<ol class="sub" style="margin:12px 0;padding-left:18px;line-height:1.7"><li>Abra o Google Agenda no computador → Configurações (engrenagem).</li><li>Clique na sua agenda, à esquerda, e desça até “Endereço secreto no formato iCal”.</li><li>Copie e cole aqui.</li></ol>
              <form id="ag-form" class="linha-campo"><input class="campo" id="ag-url" placeholder="https://calendar.google.com/calendar/ical/…/basic.ics"><button class="botao">Conectar</button></form><div class="mini-t" id="ag-msg" style="margin-top:6px"></div>`}</div>`;
    },
    async montar(el, re) {
      this.ligarNovo();
      $("#ag-form")?.addEventListener("submit", async (e) => {
        e.preventDefault(); $("#ag-msg").textContent = "Testando…";
        const r = await J.api.post("/api/conexoes", { acao: "ligar", conta: "agenda", url: $("#ag-url").value });
        if (r.ok) { await carregarCx(); redesenhar(); } else $("#ag-msg").textContent = r.erro;
      });
      $("#ag-sair")?.addEventListener("click", async () => { await J.api.post("/api/conexoes", { acao: "desligar", conta: "agenda" }); await carregarCx(); redesenhar(); });
      if ($("#ag-lista")) {
        const r = await J.api.get("/api/resumo");
        const ag = r.agenda || [];
        $("#ag-lista").innerHTML = ag.map((e) => `<div class="linha"><span class="tile" style="--c1:#D58BFF;--c2:#8E2FD0">${ic("calendario")}</span><div class="t"><div>${h(e.titulo)}</div><div class="mini-t">${new Date(e.inicio * 1000).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" })}</div></div></div>`).join("") || '<div class="vazio">Nada nos próximos dias.</div>';
      }
    },
  };

  // ---------- Proteção com rosto ----------
  PG.rosto = {
    html() {
      const r = S.rosto || {};
      return `<div class="cartao" style="display:flex;gap:20px;align-items:center"><div style="width:96px;height:96px">${Mascote.svg(S.d.mascote, S.d.rosto.ligado ? "descolado" : "repouso")}</div>
        <div style="flex:1"><b style="font:600 17px var(--titulo)">${S.d.rosto.ligado ? "O app está protegido" : "Qualquer um que sentar no PC abre o app"}</b>
        <div class="sub">Usa o rosto que você já cadastrou no Jarvis X. Tudo fica no seu PC, nada vai para a internet. A ilha continua funcionando.</div></div>
        ${alternar(S.d.rosto.ligado, 'id="rosto-on" aria-label="Proteção com rosto"')}</div>
        <div class="cartao" style="margin-top:14px;padding:4px 18px">
        ${ajuste("Cadastro do rosto", r.cadastrado ? "Encontrado no Jarvis X." : "Ainda não tem rosto cadastrado no Jarvis X.", r.cadastrado ? `<span class="status-ok">${ic("ok")} Pronto</span>` : `<span class="status-ok" style="color:var(--ambar)">${ic("alerta")} Falta</span>`)}
        ${ajuste("Testar agora", "Olhe para a câmera por alguns segundos.", `<button class="botao sec" id="rosto-testar" ${r.cadastrado ? "" : "disabled"}>${ic("olho")} Testar</button>`)}
        ${ajuste("Depois de reconhecer", "Fica destrancado por 15 minutos.", "")}</div><div class="sub" id="rosto-msg" style="margin-top:10px"></div>`;
    },
    async montar(el, re) {
      $("#rosto-on").onclick = (e) => { if (!S.rosto?.cadastrado) return; const on = !e.currentTarget.classList.contains("on"); e.currentTarget.classList.toggle("on", on); salvarCfg("rosto", { ligado: on }); };
      $("#rosto-testar").onclick = async (e) => {
        const b = e.currentTarget; b.disabled = true; $("#rosto-msg").textContent = "Olhe para a câmera…";
        const r = await J.api.post("/api/rosto", { acao: "testar" });
        $("#rosto-msg").innerHTML = r.ok ? `<b style="color:var(--verde)">Reconheci você.</b> Nota ${r.nota}.` : `<b style="color:var(--vermelho)">${h(r.motivo || "Não reconheci.")}</b>`;
        b.disabled = false;
      };
      if (!re) { S.rosto = await J.api.get("/api/rosto"); redesenhar(); }
    },
  };

  // ---------- Conexões ----------
  PG.conexoes = {
    html() {
      const cx = S.cx;
      if (!cx) return `<div class="vazio">Olhando suas conexões…</div>`;
      const card = (id, nome, cor, icone, on, selo, desc, acoes) => `<div class="conexao ${on ? "on" : ""}" data-cx="${id}"><div class="topo"><span class="tile" style="--c1:${cor[0]};--c2:${cor[1]}">${ic(icone)}</span><b>${nome}</b><span class="selo">${selo}</span></div><div class="sub">${desc}</div>${acoes ? `<div class="acoes-c">${acoes}</div>` : ""}</div>`;
      const w = cx.whatsapp, em = cx.email, ob = cx.obsidian;
      const web = (id, nome, cor, icone, desc) => { const c = cx[id]; return card(id, nome, cor, icone, c.conectado, c.conectado ? "Conectado" : c.esperando ? "Esperando você" : "Conectar",
        c.esperando ? "Entre na sua conta na janela que abriu e feche a janela. Eu confiro sozinho." : desc,
        c.conectado ? `<button class="botao sec" data-acao="sair_conta" data-conta="${id}">Desconectar</button>` : c.esperando ? "" : `<button class="botao" data-acao="web_conta" data-conta="${id}">Entrar</button>`); };
      return `<div class="cfg-grade">
        ${!S.d._.jarvis_x ? "" : card("whatsapp", "WhatsApp", ["#4BE38B", "#13A04A"], "chat", w.rodando, w.rodando ? "Conectado" : w.instalado ? "Desligado" : "Não instalado",
          w.rodando ? "Ele lê quem mandou mensagem e prepara respostas. Você confirma antes de mandar." : w.instalado ? "Usa a Secretária do WhatsApp do Jarvis X. Ligue para ele poder ler." : "Precisa da Secretária do WhatsApp do Jarvis X.",
          w.rodando ? `<button class="botao sec" data-acao="wpp_ver">Quem espera resposta</button>` : w.instalado ? `<button class="botao" data-acao="wpp_ligar">Ligar</button><button class="botao sec" data-acao="wpp_qr">Ver QR</button>` : "")}
        ${card("email", "E-mail (Gmail)", ["#FF7A6B", "#D93025"], "email", em.conectado, em.conectado ? "Conectado" : "Conectar",
          em.conectado ? `Lendo ${h(em.conta)}. Ele prepara e-mails e você confirma antes de sair.` : `Precisa de uma <a href="#" data-abrir="https://myaccount.google.com/apppasswords" style="color:var(--acento)">senha de app do Google</a> (16 letras), não a senha normal.`,
          em.conectado ? `<button class="botao sec" data-acao="sair_conta" data-conta="email">Desconectar</button>` : `<form id="em-form" style="width:100%"><input class="campo" id="em-conta" placeholder="seu@gmail.com"><input class="campo" id="em-senha" type="password" placeholder="senha de app" autocomplete="off"><button class="botao">Conectar</button><div class="mini-t" id="em-msg"></div></form>`)}
        ${card("agenda", "Google Agenda", ["#7AA2FF", "#1A73E8"], "calendario", cx.agenda.conectado, cx.agenda.conectado ? "Conectada" : "Conectar", "Compromissos do dia no Início e por voz.", `<button class="botao sec" data-ir="celular">${cx.agenda.conectado ? "Ver" : "Conectar"}</button>`)}
        ${web("drive", "Google Drive", ["#7ED78B", "#1E8E3E"], "nuvem", "Acha e lê seus documentos. Você entra na conta uma vez, no site do Google.")}
        ${web("outlook", "Outlook", ["#6CC1FF", "#0F6CBD"], "email", "Lê os não lidos e prepara e-mails. Serve Outlook, Hotmail e o do trabalho.")}
        ${card("lg", "Casa (LG ThinQ)", ["#FF7E9C", "#A50034"], "casa", cx.lg.conectado, cx.lg.conectado ? "Conectada" : "Conectar",
          cx.lg.conectado ? "Liga, desliga e diz como estão seus aparelhos LG. Fale “liga o ar da sala”." : `Entre com a conta do app ThinQ em <a href="#" data-abrir="https://connect-pat.lgthinq.com" style="color:var(--acento)">connect-pat.lgthinq.com</a>, crie um token com todas as permissões e cole aqui.`,
          cx.lg.conectado ? `<button class="botao sec" data-acao="lg_ver">Ver aparelhos</button><button class="botao sec" data-acao="sair_conta" data-conta="lg">Desconectar</button>` : `<form id="lg-form" style="width:100%"><input class="campo" id="lg-token" type="password" placeholder="token (thinqpat_…)" autocomplete="off"><button class="botao">Conectar</button><div class="mini-t" id="lg-msg"></div></form>`)}
        ${card("ligacoescx", "Ligações", ["#4BE38B", "#0E8F5A"], "telefone", S.d.ligacoes.ligado, S.d.ligacoes.ligado ? "Ligadas" : "Ligar", "Liga e atende no WhatsApp como seu assistente.", `<button class="botao sec" data-ir="ligacoes">Abrir</button>`)}
        ${card("obsidian", "Obsidian", ["#B48CFF", "#6C3FD9"], "livro", ob.conectado, ob.conectado ? "Conectado" : "Não achei", ob.conectado ? `Seu cofre com ${ob.notas} notas. Ele procura e anota no diário e em Ideias.` : "Não achei seu cofre do Obsidian.", "")}
        ${card("clima", "Clima", ["#FFD15C", "#E09400"], "sol", true, "Ligado", "Tempo agora e previsão do dia, sem cadastro.", `<form id="cl-form" class="linha-campo" style="width:100%"><input class="campo" id="cl-cidade" value="${h(cx.clima.cidade || "São Paulo")}"><button class="botao sec">Salvar</button></form>`)}
        ${card("arquivos", "Arquivos do PC", ["#9BB1D6", "#4F6A9A"], "pasta", true, "Ligado", "Acha arquivos pelo nome na Área de Trabalho, Documentos, Downloads, Imagens e Vídeos.", "")}
        ${card("spotify", "Spotify", ["#4BE38B", "#13A04A"], "nota", true, "Ligado", "Por voz: “toca”, “pausa”, “próxima”.", "")}
        ${card("celularcx", "Celular", ["#4BE38B", "#0E8F5A"], "celular", (S.cel || {}).estado === "online", (S.cel || {}).estado === "online" ? "Online" : "Desligado", "Converse pelo app do celular, até no 4G.", `<button class="botao sec" data-ir="celular">Abrir</button>`)}
      </div><div class="cartao" id="cx-saida" hidden style="margin-top:14px;white-space:pre-wrap"></div>`;
    },
    async montar(el, re) {
      const c = $("#corpo");
      c.onclick = async (e) => {
        const a = e.target.closest("[data-acao]"), i = e.target.closest("[data-ir]"), ab = e.target.closest("[data-abrir]");
        if (ab) { e.preventDefault(); J.api.post("/api/abrir", { alvo: ab.dataset.abrir }); }
        if (i) ir(i.dataset.ir);
        if (!a) return;
        const saida = $("#cx-saida");
        if (a.dataset.acao === "wpp_ligar") { a.textContent = "Ligando…"; await J.api.post("/api/conexoes", { acao: "whatsapp_ligar" }); setTimeout(async () => { await carregarCx(); redesenhar(); }, 6000); }
        if (a.dataset.acao === "wpp_qr") { saida.hidden = false; saida.innerHTML = `<b>Escaneie com o WhatsApp do celular</b> (Aparelhos conectados → Conectar um aparelho)<br><img src="/api/whatsapp_qr?t=${Date.now()}" style="width:240px;margin-top:10px;border-radius:12px;background:#fff" alt="QR do WhatsApp" onerror="this.replaceWith('Sem QR agora: ligue a secretária e espere alguns segundos.')">`; }
        if (a.dataset.acao === "wpp_ver") { saida.hidden = false; saida.textContent = "Olhando…"; const r = await J.api.get("/api/resumo"); saida.textContent = (r.whatsapp && r.whatsapp.esperando) || "Ninguém esperando resposta."; }
        if (a.dataset.acao === "web_conta") { a.disabled = true; const r = await J.api.post("/api/conexoes", { acao: "ligar", conta: a.dataset.conta }); saida.hidden = false; saida.textContent = r.ok ? r.aviso : r.erro; await carregarCx(); redesenhar(); $("#cx-saida").hidden = false; $("#cx-saida").textContent = r.ok ? r.aviso : r.erro; }
        if (a.dataset.acao === "lg_ver") { saida.hidden = false; saida.textContent = "Olhando…"; const r = await J.api.post("/api/conexoes", { acao: "casa" }); saida.textContent = r.texto || r.erro; }
        if (a.dataset.acao === "sair_conta") { await J.api.post("/api/conexoes", { acao: "desligar", conta: a.dataset.conta }); await carregarCx(); redesenhar(); }
      };
      $("#em-form")?.addEventListener("submit", async (e) => {
        e.preventDefault(); $("#em-msg").textContent = "Testando com o Google…";
        const r = await J.api.post("/api/conexoes", { acao: "ligar", conta: "email", email: $("#em-conta").value, senha: $("#em-senha").value });
        if (r.ok) { await carregarCx(); redesenhar(); } else $("#em-msg").textContent = r.erro;
      });
      $("#lg-form")?.addEventListener("submit", async (e) => {
        e.preventDefault(); $("#lg-msg").textContent = "Testando com a LG…";
        const r = await J.api.post("/api/conexoes", { acao: "ligar", conta: "lg", token: $("#lg-token").value });
        if (r.ok) { await carregarCx(); redesenhar(); } else $("#lg-msg").textContent = r.erro;
      });
      $("#cl-form")?.addEventListener("submit", async (e) => { e.preventDefault(); const b = $("button", e.target); b.textContent = "…"; await J.api.post("/api/conexoes", { acao: "cidade", cidade: $("#cl-cidade").value }); b.textContent = "Salvo"; });
      if (!re) { await Promise.all([carregarCx(), carregarCel()]); if (S.pagina === "conexoes") redesenhar(); }
    },
  };

  // ---------- Ligações ----------
  const LINHA = { abrindo: ["ligando", "Abrindo o WhatsApp…"], entrando: ["ligando", "Entrando no seu WhatsApp…"], qr: ["ligando", "Falta ler o QR"], pronta: ["online", "Pronta para ligar e atender"],
    sem_ligacao: ["erro", "O WhatsApp ainda não liberou ligações pelo computador nesta conta. Ele está liberando aos poucos; quando chegar, funciona sozinho."], erro: ["erro", "Deu erro"], desligada: ["desligada", "Desligadas"] };
  const relogio = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  PG.ligacoes = {
    vivo() {
      const l = S.lig; if (!l) return `<div class="cartao"><div class="vazio">Olhando…</div></div>`;
      const c = l.chamada, [cls, txt] = LINHA[l.linha] || LINHA.erro;
      const falas = (fs, quem) => fs.map(([q, t]) => `<div class="lig-fala ${q}"><small>${q === "jarvis" ? h(S.d.perfil.assistente) : h(quem)}</small>${h(t)}</div>`).join("");
      return `<div class="cartao"><div class="rot-topo"><div><b>Ligações do WhatsApp</b><div class="mini-t">Funciona com o PC ligado. Seu microfone não é usado e não precisa instalar nada, nem o VB-CABLE.</div></div>${alternar(l.cfg.ligado, 'id="lg-on" aria-label="Ligações do WhatsApp"')}</div>
        ${l.cfg.ligado ? `<div style="margin-top:12px"><span class="estado-dot ${cls}"><i></i>${h(l.linha === "erro" && l.erro ? "Não abriu: " + l.erro : txt)}</span></div>` : ""}
        ${l.qr ? `<div class="lig-qr"><img src="data:image/png;base64,${l.qr}" alt="QR do WhatsApp"><ol><li>Abra o WhatsApp no celular.</li><li>Vá em Configurações, Aparelhos conectados, Conectar um aparelho.</li><li>Aponte para este código.</li></ol></div>` : ""}
        ${c ? `<div class="lig-agora"><div class="rot-topo"><b>${c.estado === "conversando" ? "Em ligação com" : c.minha ? "Ligando para" : "Está ligando:"} ${h(c.quem)}</b><span class="mini-t">${c.seg ? relogio(c.seg) : ""}</span></div>${falas(c.falas, c.quem)}
          <div class="acoes-c">${!c.minha && c.estado === "tocando" ? `<button class="botao verde" data-lg="atender">Atende por mim</button><button class="botao perigo" data-lg="recusar">Recusar</button>` : `<button class="botao perigo" data-lg="desligar">Desligar</button>`}</div></div>` : ""}</div>
        <div class="cartao" style="margin-top:14px"><h3>Últimas ligações</h3>${l.historico.map((r) => `<details class="lig-reg"><summary><span class="tile" style="--c1:${r.duracao ? "#4BE38B" : "#FFB4A2"};--c2:${r.duracao ? "#0E8F5A" : "#D7263D"}">${ic("telefone")}</span><div class="t"><div>${h(r.quem)}</div><div class="mini-t">${r.minha ? "ele ligou" : "recebida"} · ${new Date(r.quando * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}${r.duracao ? " · " + relogio(r.duracao) : ""}</div><div class="sub">${h(r.resumo || r.fim)}</div></div></summary>${falas(r.falas, r.quem) || '<div class="mini-t">Sem conversa.</div>'}<button class="link" data-apagar="${h(r.id)}">Apagar</button></details>`).join("") || '<div class="vazio">As ligações dele aparecem aqui, com o resumo e a conversa inteira.</div>'}</div>`;
    },
    html() {
      const c = S.d.ligacoes;
      return `<div id="lg-vivo">${this.vivo()}</div>
        <div class="cartao" style="margin-top:14px;padding:4px 18px">
        ${ajuste("Atender por mim", "Se tocar e você não atender, ele atende, pergunta o que é e anota o recado.", alternar(c.atender, 'id="lg-atender" aria-label="Atender por mim"'))}
        ${ajuste("Depois de quanto tempo", "Dá tempo de você atender no celular antes.", `<select class="campo" id="lg-seg" style="width:150px">${[5, 10, 15, 20, 30, 40].map((s) => `<option value="${s}" ${+c.segundos === s ? "selected" : ""}>${s} segundos</option>`).join("")}</select>`)}
        <div class="ajuste" style="display:block"><b>O que ele precisa saber</b><div class="mini-t">Ele só fala o que estiver aqui ou no seu pedido. Não escreva senha nem documento.</div><textarea class="campo" id="lg-instr" rows="4" maxlength="1500" style="width:100%;margin-top:8px" placeholder="Ex.: atendo clientes das 9h às 18h. Se for orçamento, pegue o nome e o que a pessoa precisa.">${h(c.instrucoes)}</textarea></div>
        ${ajuste("Para ele ligar", `Diga “${h(S.d.perfil.assistente)}, liga para a oficina e pergunta se o carro ficou pronto”. Você confirma na ilha antes de tocar.`, "")}
        ${c.ligado ? ajuste("Desconectar meu WhatsApp", "Tira o seu WhatsApp deste PC. No celular nada muda.", `<button class="botao sec" id="lg-sair">Desconectar</button>`) : ""}</div>
        <div class="mini-t" style="margin:12px 4px">O WhatsApp não tem um jeito oficial de um assistente ligar por você. O Jarvis usa o WhatsApp Web no seu nome, então existe o risco de o WhatsApp limitar a conta, principalmente com muitas ligações para quem você não conhece. Use com gente que espera sua ligação.</div>`;
    },
    async buscar() {
      const l = await J.api.get("/api/ligacoes").catch(() => null); if (!l) return;
      S.lig = l; S.d.ligacoes = l.cfg; const el = $("#lg-vivo"); if (S.pagina !== "ligacoes" || !el) return;
      const abertos = $$("details[open] [data-apagar]", el).map((b) => b.dataset.apagar); el.innerHTML = this.vivo();
      $$("details", el).forEach((d) => d.open = abertos.includes($("[data-apagar]", d).dataset.apagar));
    },
    montar(el, re) {
      const manda = (acao, c = {}) => J.api.post("/api/ligacoes", { acao, ...c }).then(() => this.buscar());
      $("#lg-vivo").onclick = (e) => {
        const on = e.target.closest("#lg-on"), b = e.target.closest("[data-lg]"), a = e.target.closest("[data-apagar]");
        if (on) { const v = !on.classList.contains("on"); on.classList.toggle("on", v); manda("ajustar", { ligado: v }).then(redesenhar); }
        if (b) { b.disabled = true; manda(b.dataset.lg); }
        if (a) manda("apagar", { id: a.dataset.apagar });
      };
      $("#lg-atender").onclick = (e) => { const v = !e.currentTarget.classList.contains("on"); e.currentTarget.classList.toggle("on", v); manda("ajustar", { atender: v }); };
      $("#lg-seg").onchange = (e) => manda("ajustar", { segundos: e.target.value });
      $("#lg-instr").onchange = (e) => manda("ajustar", { instrucoes: e.target.value });
      const s = $("#lg-sair"); if (s) s.onclick = () => { s.disabled = true; s.textContent = "Saindo…"; manda("sair").then(redesenhar); };
      if (re) return;
      this.buscar(); clearInterval(this.tt); this.tt = setInterval(() => (S.lig && (S.lig.chamada || !["pronta", "desligada"].includes(S.lig.linha))) && this.buscar(), 1500);
    },
    sair() { clearInterval(this.tt); },
  };

  // ---------- Criar com IA ----------
  PG.criar = {
    ideia: "", consertar: "",
    lista() {
      const m = S.minhas; if (!m) return '<div class="vazio">Olhando…</div>';
      return m.lista.map((f) => `<div class="cr-item ${f.erro ? "ruim" : ""}" data-f="${h(f.nome)}"><div class="rot-topo"><div class="t"><b>${h(f.nome.replace(/_/g, " "))}</b><div class="mini-t">${h(f.descricao)}</div>
          ${f.exemplo ? `<div class="sub">“${h(S.d.perfil.assistente)}, ${h(f.exemplo[0].toLowerCase() + f.exemplo.slice(1))}”</div>` : ""}${f.cada ? `<div class="mini-t">Roda sozinha a cada ${f.cada} min.</div>` : ""}</div>${alternar(f.ligada, `data-cr="ligar" aria-label="${h(f.nome)}"`)}</div>
        ${f.erro ? `<div class="cr-erro">${h(f.erro)}</div>` : ""}
        ${(f.permissoes || []).length ? `<div class="cr-perm"><div class="mini-t">Ela pede para ${f.permissoes.map((p) => h(p.texto)).join(" e ")}.</div><button class="botao ${f.permissoes.every((p) => p.ok) ? "sec" : ""}" data-cr="permitir" data-on="${f.permissoes.every((p) => p.ok) ? "" : "1"}">${f.permissoes.every((p) => p.ok) ? "Tirar a permissão" : "Permitir"}</button></div>` : ""}
        ${f.precisa.map((s) => `<form class="cr-chave" data-chave="${h(s.nome)}"><label class="mini-t">${h(s.texto)}</label><div class="linha-campo"><input class="campo" type="password" autocomplete="off" placeholder="${s.tem ? "Guardada. Cole outra para trocar" : h(s.nome)}" aria-label="${h(s.nome)}"><button class="botao sec">Guardar</button></div></form>`).join("")}
        <div class="acoes-c"><button class="link" data-cr="mudar">${f.erro ? "Pedir conserto para a IA" : "Mudar com a IA"}</button>${(f.versoes || []).length ? `<button class="link" data-cr="voltar">Voltar à versão de ${h(f.versoes[0].quando)}</button>` : ""}<button class="link" data-cr="tirar">Mandar para a Lixeira</button></div></div>`).join("")
        || '<div class="vazio">As funções que você criar aparecem aqui.</div>';
    },
    html() {
      const c = this.consertar;
      return `<div class="cartao"><ol class="cr-passos">
          <li><b>${c ? `O que mudar em “${h(c.replace(/_/g, " "))}”?` : "Diga o que você quer"}</b>${c ? ' <button class="link" id="cr-nova">criar outra nova</button>' : ""}
            <textarea class="campo" id="cr-ideia" rows="3" maxlength="4000" placeholder="${c ? "Ex.: quero que avise também no celular." : "Ex.: quero que ele diga que horas passa o próximo ônibus da linha 875A no meu ponto."}">${h(this.ideia)}</textarea>
            <div class="acoes-c"><button class="botao" id="cr-sozinho">${c ? "Mudar para mim" : "Fazer para mim"}</button><button class="botao sec" id="cr-copiar">Copiar o pedido para a IA</button></div>
            <div class="mini-t">“${c ? "Mudar" : "Fazer"} para mim” usa o Gemini grátis: escreve, testa e guarda. Se preferir outra IA, copie o pedido e siga os passos 2 e 3.</div></li>
          <li><b>Cole na IA que você usa</b><div class="mini-t">ChatGPT, Claude, Gemini, qualquer uma. O pedido já ensina para ela como o ${h(S.d.perfil.assistente)} funciona.</div></li>
          <li><b>Copie a resposta e cole aqui</b><textarea class="campo" id="cr-cod" rows="3" spellcheck="false" placeholder="Cole a resposta inteira da IA"></textarea>
            <button class="botao" id="cr-por">Colocar no ${h(S.d.perfil.assistente)}</button><div class="cr-msg" id="cr-msg" role="status"></div></li></ol>
          <div class="mini-t">Cada função roda isolada: não alcança suas senhas nem suas pastas. Se ela precisar de mais, aparece um botão Permitir aqui embaixo.</div></div>
        <div class="cartao" style="margin-top:14px"><h3>Suas funções</h3><div id="cr-lista">${this.lista()}</div></div>
        <div class="cartao" style="margin-top:14px;padding:4px 18px">${ajuste("Usa Claude Code, Cursor ou parecido?", "Abra a pasta do Jarvis nele e peça. As instruções para a IA já estão lá, no arquivo AGENTS.md, e ela também consegue mudar o visual e o resto.", `<button class="botao sec" id="cr-pasta">Abrir a pasta</button>`)}
        ${ajuste("Pode mudar à vontade", h(S.d._.criador) + ". " + h(S.d._.licenca), "")}</div>`;
    },
    async buscar() { S.minhas = await J.api.get("/api/minhas").catch(() => S.minhas); const el = $("#cr-lista"); if (S.pagina === "criar" && el && !el.contains(document.activeElement)) el.innerHTML = this.lista(); },
    montar(el, re) {
      const manda = async (acao, c = {}) => { const r = await J.api.post("/api/minhas", { acao, ...c }).catch(() => ({ ok: false, erro: "Não consegui falar com o Jarvis." })); if (r.lista) S.minhas = r; return r; };
      const msg = (t, bom) => { $("#cr-msg").textContent = t; $("#cr-msg").className = "cr-msg " + (bom ? "bom" : "ruim"); $("#cr-msg").scrollIntoView({ block: "center" }); };
      $("#cr-ideia").oninput = (e) => this.ideia = e.target.value;
      $("#cr-nova") && ($("#cr-nova").onclick = () => { this.consertar = ""; redesenhar(); });
      $("#cr-copiar").onclick = async (e) => {
        const b = e.currentTarget, c = this.consertar;
        if (!this.ideia.trim() && !c) { $("#cr-ideia").focus(); return; }
        const r = await manda("pedido", { ideia: this.ideia, nome: c });
        if (!r.ok) return msg(r.erro);
        await J.api.post("/api/host", { cmd: "copiar", texto: r.texto }); if (noQt) navigator.clipboard?.writeText(r.texto).catch(() => {});
        b.textContent = "Copiado. Agora cole na IA"; setTimeout(() => b.isConnected && (b.textContent = "Copiar o pedido para a IA"), 4000);
      };
      $("#cr-por").onclick = async (e) => {
        const b = e.currentTarget; b.disabled = true;
        const r = await manda("colar", { texto: $("#cr-cod").value, nome: this.consertar }); b.disabled = false;
        if (!r.ok) return msg(r.erro);
        const f = r.lista.find((x) => x.nome === r.nome); this.consertar = f.erro ? f.nome : ""; if (!f.erro) this.ideia = "";
        redesenhar();
        msg(f.erro ? "Coloquei, mas ela tem um erro. Copie o pedido de novo: ele já leva o erro para a IA consertar." : `Pronto, já sei fazer. ${f.exemplo ? `Peça: “${f.exemplo}”` : ""}`, !f.erro);
      };
      $("#cr-sozinho").onclick = async (e) => {
        const b = e.currentTarget, c = this.consertar; if (!this.ideia.trim()) { $("#cr-ideia").focus(); return; }
        b.disabled = true; b.textContent = "Escrevendo e testando…";
        const r = await manda("inventar", { ideia: this.ideia, nome: c }); if (r.ok) { this.ideia = ""; this.consertar = ""; }
        if (S.pagina !== "criar") return; redesenhar(); msg(r.ok ? r.texto : r.erro, r.ok);
      };
      $("#cr-pasta").onclick = () => manda("abrir");
      $("#cr-lista").onclick = async (e) => {
        const b = e.target.closest("[data-cr]"); if (!b) return; const nome = b.closest("[data-f]").dataset.f, a = b.dataset.cr;
        if (a === "ligar") { const on = !b.classList.contains("on"); b.classList.toggle("on", on); await manda("ligar", { nome, on }); }
        if (a === "permitir") { await manda("permitir", { nome, on: !!b.dataset.on }); $("#cr-lista").innerHTML = this.lista(); }
        if (a === "voltar") { const r = await manda("voltar", { nome }); $("#cr-lista").innerHTML = this.lista(); msg(r.ok ? r.texto : r.erro, r.ok); }
        if (a === "mudar") { this.consertar = nome; redesenhar(); $("#cr-ideia").focus(); }
        if (a === "tirar") { const r = await manda("tirar", { nome }); $("#cr-lista").innerHTML = this.lista(); if (!r.ok) msg(r.erro); }
      };
      $("#cr-lista").onsubmit = async (e) => {
        e.preventDefault(); const f = e.target, v = $("input", f); if (!v.value.trim()) return;
        const r = await manda("segredo", { nome: f.closest("[data-f]").dataset.f, chave: f.dataset.chave, valor: v.value }); v.value = ""; v.placeholder = r.ok ? "Guardada. Cole outra para trocar" : r.erro;
      };
      if (re) return;
      this.buscar(); clearInterval(this.tt); this.tt = setInterval(() => this.buscar(), 4000);       // a IA pode estar mexendo na pasta agora
    },
    sair() { clearInterval(this.tt); },
  };

  // ---------- O que ele faz sozinho ----------
  PG.autonomia = {
    est: null,
    html() {
      const c = this.est && this.est.config;
      if (!c) return `<div class="cartao"><div class="vazio">O núcleo dos trabalhos está ligando…</div></div>`;
      const nomes = { olhar: "Só olha", perguntar: "Pergunta antes", equilibrado: "Equilibrado", solto: "Solto" };
      return `<div class="niveis" role="radiogroup" aria-label="Autonomia">${Object.entries(this.est.niveis).map(([k, d]) => `<button class="nivel ${c.autonomia === k ? "on" : ""}" role="radio" aria-checked="${c.autonomia === k}" data-nivel="${k}"><b>${nomes[k] || k}</b><span>${h(d)}</span></button>`).join("")}</div>
        <p class="mini-t" style="margin:10px 2px 0">Pagar, publicar, mandar mensagem, apagar e mexer no Windows pedem o seu sim em todos os níveis.</p>
        <div class="cartao" style="padding:4px 18px;margin-top:14px">
        ${ajuste("Tempo de cada trabalho", "Passou disso, eu paro, guardo tudo e aviso. Zero tira o limite.", `<span class="campo-un"><input class="campo" type="number" min="0" max="1440" step="10" data-lim="limite_min" value="${c.limite_min}" aria-label="Minutos por trabalho"> min</span>`)}
        ${ajuste("Gasto de cada trabalho", "Quanto o Claude Code pode usar num trabalho só. Zero deixa só o limite do mês.", `<span class="campo-un">US$ <input class="campo" type="number" min="0" step="0.5" data-lim="limite_usd" value="${c.limite_usd}" aria-label="Dólares por trabalho"></span>`)}
        ${ajuste("Trabalhos ao mesmo tempo", "", `<input class="campo" style="width:80px" type="number" min="1" max="6" data-lim="max_paralelo" value="${c.max_paralelo}" aria-label="Trabalhos ao mesmo tempo">`)}
        ${ajuste("Consertar sozinho", "Se um trabalho parar com erro, tento de outro jeito uma vez antes de te chamar.", alternar(c.consertar, 'data-nuc="consertar"'))}
        ${ajuste("Vigiar o PC", "Aviso se o disco estiver acabando, a memória lotar ou um programa travar.", alternar(S.d.ajustes.vigia !== false, "data-vigia"))}</div>
        <div class="cartao" style="padding:4px 18px;margin-top:14px">${ajuste("Parar tudo agora", "Trabalhos, mãos no PC, funções, ligação e celular ao vivo. Também: “para tudo” ou Ctrl + Alt + P.", `<button class="botao perigo" id="au-parar">Parar tudo</button>`)}</div>`;
    },
    async montar(el, re) {
      const guarda = async (v) => { const r = await J.api.post("/api/nucleo/config", v).catch(() => null); if (r && r.config) this.est.config = r.config; else await this.buscar(); };
      $("#corpo").onclick = async (e) => {
        const n = e.target.closest("[data-nivel]"); if (n) { await guarda({ autonomia: n.dataset.nivel }); return redesenhar(); }
        const b = e.target.closest("[data-nuc]"); if (b) { const on = !b.classList.contains("on"); b.classList.toggle("on", on); return guarda({ [b.dataset.nuc]: on }); }
        const v = e.target.closest("[data-vigia]"); if (v) { const on = !v.classList.contains("on"); v.classList.toggle("on", on); S.d.ajustes.vigia = on; return J.api.post("/api/ajustes", { vigia: on }); }
        const p = e.target.closest("#au-parar"); if (p) { p.disabled = true; const r = await J.api.post("/api/parar_tudo", {}).catch(() => ({ texto: "Não consegui falar com o Jarvis." })); p.textContent = r.texto; }
      };
      $("#corpo").onchange = (e) => { const i = e.target.closest("[data-lim]"); if (i) guarda({ [i.dataset.lim]: Number(i.value) || 0 }); };
      if (!re) { await this.buscar(); if (S.pagina === "autonomia") redesenhar(); }
    },
    async buscar() { this.est = await J.api.get("/api/nucleo/estado").catch(() => null); },
  };

  // ---------- Ao vivo na tela ----------
  PG.piloto = {
    html() {
      const c = S.d.piloto;
      const vel = [["calmo", "Com calma", "Dá para acompanhar cada movimento."], ["normal", "Normal", "O equilíbrio de sempre."], ["rapido", "Rápido", "Vai direto ao ponto."]];
      const cores = ["", "#5CE1FF", "#FFD447", "#FF9A3D", "#FF5D62", "#5BE38A", "#FF7BD0", "#B18CFF"];
      return `<div class="cartao" style="padding:4px 18px">${ajuste("Entrar na tela agora", "Depois é só falar ou escrever na ilha. Também: Ctrl + Alt + L, ou “fica ao vivo na minha tela”.", `<button class="botao" id="pi-ir">Entrar</button>`)}</div>
        <div class="niveis" role="radiogroup" aria-label="Velocidade" style="margin-top:14px;grid-template-columns:repeat(3,1fr)">${vel.map(([k, n, d]) => `<button class="nivel ${c.velocidade === k ? "on" : ""}" role="radio" aria-checked="${c.velocidade === k}" data-vel="${k}"><b>${n}</b><span>${d}</span></button>`).join("")}</div>
        <div class="cartao" style="padding:4px 18px;margin-top:14px">
        ${ajuste("Responder com voz", "Desligado, ele só escreve na ilha.", alternar(c.voz, 'data-pi="voz"'))}
        ${ajuste("Entrar com o microfone aberto", "Desligado, você escreve; o botão da ilha ou Ctrl + Espaço abre quando quiser.", alternar(c.microfone, 'data-pi="microfone"'))}
        ${ajuste("Cor do cursor e dos desenhos", "", `<div style="display:flex;gap:7px" role="radiogroup" aria-label="Cor">${cores.map((k) => `<button data-cor="${k}" role="radio" aria-checked="${c.cor === k}" aria-label="${k || "Cor dos olhos do Jarvis"}" title="${k ? "" : "Igual aos olhos dele"}" style="width:24px;height:24px;border-radius:50%;border:0;cursor:pointer;background:${k || S.d.mascote.olhos};box-shadow:${c.cor === k ? "0 0 0 2px var(--fundo, #111), 0 0 0 4px currentColor" : "none"};${k ? "" : "outline:1px dashed currentColor;outline-offset:-5px"}"></button>`).join("")}</div>`)}</div>
        <div class="cartao" style="margin-top:14px"><h3>Seu jeito de trabalhar</h3><p class="mini-t" style="margin:2px 0 8px">O que ele deve saber sempre que entrar na tela.</p>
        <textarea class="campo" id="pi-inst" rows="3" maxlength="1500" style="width:100%;box-sizing:border-box;resize:vertical" placeholder="Ex.: uso o Chrome, salvo tudo na pasta Clientes">${h(c.instrucoes)}</textarea></div>
        <div class="cartao" style="margin-top:14px"><h3>Janelas que ele nunca vê</h3><p class="mini-t" style="margin:2px 0 8px">Parte do nome, separado por vírgula. Ficam pretas para ele. Cofres de senha já ficam.</p>
        <input class="campo" id="pi-esc" maxlength="400" style="width:100%;box-sizing:border-box" placeholder="Ex.: banco, WhatsApp, fotos" value="${h(c.esconder)}"></div>
        <p class="mini-t" style="margin:12px 2px 0">Enquanto ele está na tela, a imagem dela e o som do microfone vão para o Gemini, do Google, com a sua chave; no plano grátis o Google pode usar isso para melhorar os produtos dele. O Jarvis não grava nada. Mandar, publicar e apagar pedem o seu sim, e pagar é sempre você que aperta.</p>`;
    },
    montar() {
      $("#corpo").onclick = async (e) => {
        const v = e.target.closest("[data-vel]"); if (v) { await salvarCfg("piloto", { velocidade: v.dataset.vel }); return redesenhar(); }
        const k = e.target.closest("[data-cor]"); if (k) { await salvarCfg("piloto", { cor: k.dataset.cor }); return redesenhar(); }
        const a = e.target.closest("[data-pi]"); if (a) { const on = !a.classList.contains("on"); a.classList.toggle("on", on); return salvarCfg("piloto", { [a.dataset.pi]: on }); }
        if (e.target.closest("#pi-ir")) { const r = await J.api.post("/api/piloto", { acao: "comecar" }).catch(() => ({})); if (r.ok) J.api.post("/api/host", { cmd: "esconder_config" }); }
      };
      $("#pi-inst").onchange = (e) => salvarCfg("piloto", { instrucoes: e.target.value.trim() });
      $("#pi-esc").onchange = (e) => salvarCfg("piloto", { esconder: e.target.value.trim() });
    },
  };

  // ---------- Atalhos ----------
  PG.atalhos = {
    html() {
      const a = S.d.ajustes;
      const ops = [["ctrl+space", "Ctrl + Espaço"], ["ctrl+alt+j", "Ctrl + Alt + J"], ["f9", "F9"], ["pagedown", "PageDown"]];
      const linha = (tecla, o) => `<div class="linha"><kbd class="chip" style="display:inline-flex;align-items:center">${tecla}</kbd><div class="t">${o}</div></div>`;
      return `<div class="cartao" style="padding:4px 18px">${ajuste("Falar com o Jarvis", "Aperte uma vez para ele ouvir. Se ele estiver falando, corta e já ouve.", `<select class="campo" id="at-falar" style="width:200px">${ops.map(([k, n]) => `<option value="${k}" ${a.atalho === k ? "selected" : ""}>${n}</option>`).join("")}</select>`)}</div>
        <div class="ajustes-grade" style="margin-top:14px"><div class="cartao"><h3>No app</h3>${linha("Esc", "Guarda o app na ilha")}${linha("Ctrl K", "Ir para qualquer tela")}${linha("Clique na ilha", "Abre o app")}${linha("Mouse na ilha", "Mostra o microfone")}${linha("Ctrl Alt L", "Entra e sai da sua tela, ao vivo")}${linha("Esc Esc", "Para o Jarvis na tela")}${linha("Ctrl Alt P", "Para tudo que ele está fazendo")}</div>
        <div class="cartao"><h3>Frases que funcionam</h3>${[...(S.d._.jarvis_x ? ["quem me mandou mensagem hoje?", "manda no WhatsApp pro Pedro que já tô indo"] : []), "tenho e-mail novo?", "liga para a oficina e pergunta se ficou pronto", "quem me ligou hoje?", "acha o contrato no meu Drive", "o que tenho na agenda amanhã?", "anota no Obsidian que…", "acha o arquivo do contrato", "bom dia (roda a rotina)", "verifica meu PC"].map((f) => `<div class="linha"><span class="mini-t">“${h(S.d.perfil.assistente)}, ${h(f)}”</span></div>`).join("")}</div></div>`;
    },
    montar() { $("#at-falar").onchange = (e) => { S.d.ajustes.atalho = e.target.value; J.api.post("/api/ajustes", { atalho: e.target.value }); lado(); }; },
  };

  // ---------- Mais ----------
  PG.mais = {
    html() {
      return `<div class="cartao" style="padding:4px 18px">
        ${ajuste(`Jarvis Ilha ${h(S.d._.versao)}`, `<b class="credito">${h(S.d._.criador)}</b>${h(S.d._.licenca)}${S.d._.jarvis_x ? "<br>Usa a mesma chave, o WhatsApp e o rosto do Jarvis X." : ""}`, `<button class="botao sec" id="m-site">Ver no GitHub</button>`)}
        ${ajuste("Seus dados", `Ficam só neste PC: ${h(S.d._.pasta_dados)}`, `<button class="botao sec" id="m-dados">Abrir a pasta</button>`)}
        ${ajuste("Cópia de segurança", "Todo dia guardo uma, sem senhas. Voltar troca memória, conversas e ajustes pelos daquele dia; o de agora fica guardado antes.", `<button class="botao sec" id="m-copia">Fazer uma agora</button>`)}
        <div id="m-copias"></div>
        ${ajuste("Boas-vindas", "Mostra de novo como eu funciono, passo a passo.", `<button class="botao sec" id="m-boas">Ver de novo</button>`)}
        ${ajuste("Tema", "", `<div class="chips"><button class="chip ${S.d.ajustes.tema !== "claro" ? "on" : ""}" data-tema="escuro">${ic("lua")} Escuro</button><button class="chip ${S.d.ajustes.tema === "claro" ? "on" : ""}" data-tema="claro">${ic("sol")} Claro</button></div>`)}
        ${ajuste("Abrir o app", "", `<button class="botao sec" id="m-app">Abrir</button>`)}
        ${ajuste("Sair do Jarvis", "Fecha a ilha e o app. Abre de novo pelo atalho da Área de Trabalho.", `<button class="botao perigo" id="m-sair">Sair</button>`)}</div>`;
    },
    montar() {
      $("#corpo").onclick = (e) => {
        const t = e.target.closest("[data-tema]"); if (t) { S.d.ajustes.tema = t.dataset.tema; J.api.post("/api/ajustes", { tema: t.dataset.tema }); J.aplicarTema(S.d.ajustes, S.d.mascote); redesenhar(); }
      };
      const copias = (r) => { const el = $("#m-copias"); if (el && r) el.innerHTML = (r.erro ? `<div class="cr-erro">${h(r.erro)}</div>` : "") + (r.lista || []).slice(0, 8).map((c) => `<div class="copia-l"><span>${h(c.quando)}</span><span class="mini-t">${h(c.motivo)}</span><button class="link" data-voltar="${h(c.nome)}">Voltar para esta</button></div>`).join(""); };
      const copia = (c) => J.api.post("/api/copia", c).catch(() => ({ erro: "Não consegui falar com o Jarvis." }));
      copia({ acao: "lista" }).then(copias);
      $("#m-copia").onclick = async (e) => { e.currentTarget.disabled = true; copias(await copia({ acao: "fazer" })); $("#m-copia").disabled = false; };
      $("#m-copias").onclick = async (e) => {
        const b = e.target.closest("[data-voltar]"); if (!b) return;
        if (!b.dataset.certeza) { b.dataset.certeza = 1; b.textContent = "Clique de novo para voltar"; setTimeout(() => { if (b.isConnected) { delete b.dataset.certeza; b.textContent = "Voltar para esta"; } }, 4000); return; }
        const r = await copia({ acao: "voltar", nome: b.dataset.voltar }); await recarregar(); copias(r); };
      $("#m-boas").onclick = () => J.api.post("/api/host", { cmd: "abrir_app", pagina: "boas" });
      $("#m-site").onclick = () => J.api.post("/api/abrir", { alvo: S.d._.site });
      $("#m-dados").onclick = () => J.api.post("/api/meus_dados", {});
      $("#m-app").onclick = () => J.api.post("/api/host", { cmd: "abrir_app" });
      $("#m-sair").onclick = () => J.api.post("/api/host", { cmd: "sair" });
    },
  };

  async function carregarCel() {
    const n = await J.api.get("/api/nucleo/celular").catch(() => null);
    if (n) S.cel = { estado: n.tunel === "no_ar" ? "online" : "desligada", conectados: (n.aparelhos || []).filter((a) => a.online).length };
  }
  async function carregarCx() { try { S.cx = await J.api.get("/api/conexoes"); } catch (_) {} }

  // ---------- eventos ao vivo ----------
  J.eventos(async (ev) => {
    if (!S.d) return;
    if (ev.tipo === "escuta") { S.d._.escuta = ev; const x = $("#v-escuta"); if (x) x.innerHTML = escutaTxt(ev); }
    if (ev.tipo === "ajustes" && ev.modo_voz !== S.d.ajustes.modo_voz) { S.d.ajustes.modo_voz = ev.modo_voz; if (S.pagina === "voz") redesenhar(); }
    if (ev.tipo === "ilha") {
      const nomes = { ouvindo: "Ouvindo", pensando: "Pensando", falando: "Falando", trabalhando: "Trabalhando" };
      $("#eu-status span").textContent = nomes[ev.modo] || "Pronto";
    } else if (ev.tipo === "mascote") { S.d.mascote = ev; J.aplicarTema(S.d.ajustes, ev); euM.config(ev); }
    else if (ev.tipo === "dados" && ev.parte === "rotinas") { await recarregar(); if (S.pagina === "rotinas") redesenhar(); }
    else if (ev.tipo === "dados" && ev.parte === "conexoes") { await carregarCx(); if (S.pagina === "conexoes") redesenhar(); }
    else if (ev.tipo === "ligacao") { if (S.pagina === "ligacoes") PG.ligacoes.buscar(); }
    else if (ev.tipo === "perfil") { S.d.perfil = ev; lado(); }
    else if (ev.tipo === "ir_config") { ir(ev.pagina); }
  });

  // ---------- começo ----------
  (async () => {
    await recarregar();
    J.aplicarTema(S.d.ajustes, S.d.mascote);
    if (!S.d._.jarvis_x) { PAGINAS.splice(PAGINAS.findIndex((p) => p.id === "rosto"), 1); CONSULTAS.splice(CONSULTAS.findIndex(([k]) => k === "whatsapp"), 1); }      // rosto e WhatsApp do PC vêm do Jarvis X
    montarNav(); lado();
    euM = Mascote.montar($("#eu-mascote"), S.d.mascote, "repouso");
    ir(S.quer || new URLSearchParams(location.search).get("p") || "inicio");
    carregarCx(); carregarCel().then(() => { if (S.pagina === "inicio") redesenhar(); });
    if (noQt) abrirJanela();
    window.addEventListener("resize", marcador);
  })();
})();
