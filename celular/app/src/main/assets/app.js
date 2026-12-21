/* Jarvis Ilha no celular. A tela só mostra e pede; ligação, voz, fila e digital são do motor nativo. */
(() => {
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const h = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const I = {
    conversa: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
    lista: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    pc: '<rect x="3" y="4.5" width="18" height="12" rx="2.5"/><path d="M8.5 20.5h7M12 16.5v4"/>', mais: '<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.5" cy="7" r="2.5"/><circle cx="8.5" cy="17" r="2.5"/>',
    soma: '<path d="M12 5v14M5 12h14"/>', manda: '<path d="M12 19V5M6 11l6-6 6 6"/>', x: '<path d="m6 6 12 12M18 6 6 18"/>', para: '<rect x="7" y="7" width="10" height="10" rx="2"/>',
    camera: '<path d="M4 8h3.5l1.5-2.5h6L16.5 8H20a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.2" r="3.4"/>', foto: '<rect x="3.5" y="4.500" width="17" height="15" rx="3"/><circle cx="9" cy="10" r="1.7"/><path d="m4 17 5-4 3.500 3 3-2.500 5 4"/>',
    arquivo: '<path d="M6 3.500h8l4.500 4.500v12a.5.5 0 0 1-.5.500H6z"/><path d="M14 3.500V8h4.500"/>', cadeado: '<rect x="5" y="10.500" width="14" height="10" rx="3"/><path d="M8 10.500V8a4 4 0 0 1 8 0v2.500"/>',
    seta: '<path d="m9 5 7 7-7 7"/>', ant: '<path d="M18 6v12l-9-6zM6 6v12"/>', prox: '<path d="M6 6v12l9-6zM18 6v12"/>', toca: '<path d="M7 5v14l12-7z"/>', pausa: '<path d="M8 5.500v13M16 5.500v13"/>', som: '<path d="M4 9.500v5h3.500l4.500 4v-13l-4.500 4zM16 9a4 4 0 0 1 0 6M18.500 6.500a8 8 0 0 1 0 11"/>', mudo: '<path d="M4 9.500v5h3.500l4.500 4v-13l-4.500 4zM16 10l5 5M21 10l-5 5"/>',
    olho: '<path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12z"/><circle cx="12" cy="12" r="2.700"/>', baixar: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>', link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>', volta: '<path d="M4 9h10a5.500 5.500 0 0 1 0 11H9M8 5 4 9l4 4"/>', qr: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M8 8h3v3H8zM13 13h3v3h-3z"/>',
  };
  const ic = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${I[n]}</svg>`;
  const S = { aba: "jarvis", lig: "procurando", pareado: true, aj: {}, tr: {}, ped: [], perg: [], conv: [], fila: [], voz: "parado", masc: {}, nome: "", ias: null, pc: null, cofre: null, perm: {}, eu: "", ele: "", adiados: new Set() };
  const no = () => S.lig === "ligado";
  let masc;

  // ── falar com ele ──
  let rT; const recado = (t) => { const r = $("#recado"); r.textContent = t; r.classList.add("on"); clearTimeout(rT); rT = setTimeout(() => r.classList.remove("on"), 3600); };
  const tenta = async (p) => { try { return await p; } catch (e) { recado(e.message); return null; } };
  const toque = (ms = 12) => N.mandar("vibrar", { ms });
  const quando = (ts) => {
    if (!ts) return ""; const d = new Date(ts * 1000), m = Math.round((Date.now() - d) / 60000);
    if (m < 1) return "agora"; if (m < 60) return `há ${m} min`;
    const hm = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    return d.toDateString() === new Date().toDateString() ? "hoje às " + hm : d.toLocaleDateString("pt-BR", { day: "numeric", month: "short" }).replace(".", "") + " às " + hm;
  };

  // ── folhas (tudo que sobe por cima) ──
  const pilha = [];
  function folha(html, { cls = "", ao, fechou } = {}) {
    const f = document.createElement("div"); f.className = "fundo"; f.innerHTML = `<div class="folha ${cls}" role="dialog" aria-modal="true"><div class="puxa"></div><div class="corpo">${html}</div></div>`;
    $("#folhas").appendChild(f);
    const cx = $(".folha", f), o = { el: cx, corpo: $(".corpo", f), pedido: /pedido/.test(cls) };
    o.fecha = () => { if (o.foi) return; o.foi = true; pilha.splice(pilha.indexOf(o), 1); f.classList.remove("on"); document.activeElement?.blur(); setTimeout(() => f.remove(), 320); fechou && fechou(); };
    f.addEventListener("click", (e) => { if (e.target === f) o.fecha(); });
    let y0 = null, dy = 0;       // puxar para baixo fecha
    cx.addEventListener("touchstart", (e) => { y0 = cx.scrollTop <= 0 && !e.target.closest("textarea,input,.opcoes,.segura,.corpo .conv") ? e.touches[0].clientY : null; dy = 0; }, { passive: true });
    cx.addEventListener("touchmove", (e) => { if (y0 === null) return; dy = e.touches[0].clientY - y0; if (dy > 6 && cx.scrollTop <= 0) { cx.style.transition = "none"; cx.style.transform = `translateY(${dy}px)`; } else cx.style.transform = ""; }, { passive: true });
    cx.addEventListener("touchend", () => { cx.style.transition = ""; cx.style.transform = ""; if (dy > 110 && cx.scrollTop <= 0) o.fecha(); y0 = null; });
    pilha.push(o); f.offsetHeight; f.classList.add("on"); ao && ao(o); return o;
  }
  window.voltar = () => { if (pilha.length) { pilha[pilha.length - 1].fecha(); return true; } if (S.aba !== "jarvis") { ir("jarvis"); return true; } return false; };

  // ── trabalhos ──
  const EST = { nova: "Começando", perguntando: "Quer saber uma coisa", aguardando_sim: "Esperando o seu sim", na_fila: "Na fila", rodando: "Trabalhando", esperando_resposta: "Quer saber uma coisa", pronta: "Pronto", falhou: "Parou", cancelada: "Cancelado" };
  const quem = (q) => ({ claude_code: "Claude Code", pc: "Jarvis, no PC", auto: "Jarvis escolhe" }[q] || (S.ias || []).find((i) => i.id === q)?.nome || q || "Claude Code");
  const deles = () => Object.values(S.tr).sort((a, b) => (b.criada || 0) - (a.criada || 0));
  const espera = (t) => ["perguntando", "esperando_resposta"].includes(t.estado) || S.perg.some((p) => p.tarefa === t.id);
  const anda = (t) => ["nova", "na_fila", "rodando"].includes(t.estado) && !espera(t);
  function linha(t) {
    const and = anda(t), voce = espera(t) || t.estado === "aguardando_sim";
    const sub = and ? t.passo || EST[t.estado] : voce ? EST[t.estado === "rodando" ? "perguntando" : t.estado] : t.estado === "falhou" ? t.erro || "Parou" : `${EST[t.estado]} ${quando(t.atualizada)}`;
    return `<button class="tr ${and ? "anda" : ""} ${voce ? "voce" : ""} ${t.estado === "falhou" ? "ruim" : ""}" data-tr="${h(t.id)}" style="--p:${t.progresso || 0}%"><b>${h(t.titulo || t.ideia)}</b><small>${h(sub)}</small>${and && t.progresso ? `<span class="pct">${t.progresso}%</span>` : ""}</button>`;
  }
  const P = {};
  P.trabalhos = () => {
    const ts = deles(), voce = ts.filter((t) => espera(t) || t.estado === "aguardando_sim"), and = ts.filter(anda), resto = ts.filter((t) => !voce.includes(t) && !and.includes(t));
    const bloco = (tit, l, c = "") => l.length ? `<h2 class="sec ${c}">${tit}</h2>${l.map(linha).join("")}` : "";
    const fila = S.fila.length ? `<h2 class="sec">Esperando para sair do celular</h2>${S.fila.map((f) => `<div class="item"><div><b>${h(f.texto || f.anexos?.[0]?.nome || "Arquivo")}</b><small>${h(f.erro || (no() ? "Mandando agora" : "Vai assim que achar o PC"))}</small></div>${f.erro ? `<button class="redondo" data-fila-de-novo="${h(f.unico)}" aria-label="Tentar de novo">${ic("volta")}</button>` : ""}<button class="redondo" data-fila-tirar="${h(f.unico)}" aria-label="Desistir">${ic("x")}</button></div>`).join("")}` : "";
    return `<div class="cab"><h1>Trabalhos</h1><button class="bt casca menor" data-novo>${ic("soma")} Novo</button></div>${fila}${bloco("Precisa de você", voce, "voce")}${bloco("Fazendo agora", and)}${bloco("Terminados", resto)}
      ${ts.length || S.fila.length ? "" : `<div class="vazio"><b>Nada na mesa</b>Diga ou escreva o que precisa ser feito. O PC faz e avisa aqui quando ficar pronto.</div>`}`;
  };

  async function verTrabalho(id) {
    let aberto = true, d = S.tr[id];
    const f = folha(`<h2>${h(d?.titulo || d?.ideia || "Abrindo…")}</h2>`, { cls: "cheia", fechou: () => { aberto = false; ativo = null; } });
    const pintar = () => {
      if (!d) return; const e = d.entrega || {}, pg = S.perg.find((p) => p.tarefa === id)?.texto || (d.estado === "perguntando" ? (d.perguntas || []).join("\n") : d.estado === "esperando_resposta" ? d.pergunta_claude : "");
      if (document.activeElement?.closest(".folha") === f.el && document.activeElement.value) return;     // não apaga o que ele está escrevendo
      const vivo = !["pronta", "falhou", "cancelada"].includes(d.estado);
      f.corpo.innerHTML = `<h2>${h(d.titulo || d.ideia)}</h2><p class="sub">${h(quem(d.quem))}, ${h(quando(d.criada))}</p>
        ${d.estado === "rodando" ? `<div class="enche"><i style="width:${d.progresso || 2}%"></i></div><p class="sub">${h(d.passo || "Trabalhando")}</p>` : `<p class="sub">${h(d.passo && vivo ? d.passo : EST[d.estado])}</p>`}
        ${pg ? `<p class="texto"><b>${h(pg)}</b></p><textarea class="caixa" data-resp placeholder="Sua resposta"></textarea><div class="bts"><button class="bt casca largo" data-responder>Responder</button></div>` : ""}
        ${d.erro ? `<p class="texto">${h(d.erro)}</p>` : ""}
        ${d.resultado || e.resumo ? `<p class="texto">${h(d.resultado || e.resumo)}</p>` : ""}
        ${d.estado === "pronta" ? `<div class="bts">${e.previa ? `<button class="bt casca" data-ent="previa">${ic("olho")} Ver pronto</button>` : ""}${(e.links || []).map((l) => `<button class="bt" data-link="${h(l)}">${ic("link")} ${h(l.replace(/^https?:\/\//, "").slice(0, 30))}</button>`).join("")}${e.zip ? `<button class="bt" data-ent="zip">${ic("baixar")} Baixar ${e.arquivos || ""} arquivos</button>` : ""}${d.resultado ? `<button class="bt" data-copiar>Copiar</button>` : ""}</div>` : ""}
        ${(d.todos || []).length ? `<ul class="todos">${d.todos.map((t) => `<li class="${h(t.estado)}">${h(t.texto)}</li>`).join("")}</ul>` : ""}
        <details><summary>O que você pediu</summary><p class="texto">${h(d.ideia)}</p>${(d.anexos || []).map((a) => `<p>${h(a)}</p>`).join("")}</details>
        ${(d.registro || []).length ? `<details><summary>Passo a passo</summary>${d.registro.map((l) => `<p>${h(quando(l.ts))}: ${h(l.texto || l.tipo)}</p>`).join("")}</details>` : ""}
        <div class="bts">${vivo ? `<button class="bt perigo" data-cancelar>Parar este trabalho</button>` : `<button class="bt" data-retomar>${d.estado === "pronta" ? "Continuar daqui" : "Tentar de novo"}</button>`}</div>`;
    };
    const buscar = async () => { if (!no()) return; const r = await N.pedir("tarefa", { id }).catch(() => null); if (r && aberto) { d = r; pintar(); } };
    ativo = { id, buscar }; pintar(); buscar();
    f.el.addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return; const D = b.dataset;
      if ("responder" in D) { const t = $("[data-resp]", f.el).value.trim(); if (!t) return; b.disabled = true; if (await tenta(N.pedir("responder", { id, texto: t }))) { S.perg = S.perg.filter((p) => p.tarefa !== id); $("[data-resp]", f.el).value = ""; recado("Resposta mandada."); buscar(); pintarAba(); } else b.disabled = false; }
      else if ("cancelar" in D) { if (await tenta(N.pedir("cancelar", { id }))) { recado("Parei."); f.fecha(); } }
      else if ("retomar" in D) { if (await tenta(N.pedir("retomar", { id }))) buscar(); }
      else if (D.ent) N.mandar("entrega", { tarefa: id, o: D.ent });
      else if (D.link) N.mandar("abrir_link", { url: D.link });
      else if ("copiar" in D) { N.mandar("copiar", { texto: d.resultado }); recado("Copiado."); }
    });
  }
  let ativo = null, rasc = null;

  // ── mandar um trabalho novo ──
  function novo(texto = "") {
    if (rasc) { if (texto) { rasc.cx.value = (rasc.cx.value + "\n" + texto).trim(); } return rasc; }
    let q = "auto"; const an = [];
    const f = folha(`<h2>O que é para fazer?</h2><textarea class="caixa" placeholder="Um site para a padaria, claro, com WhatsApp e as fotos que mandei"></textarea><div class="anexos"></div>
      <div class="bts"><button class="bt menor" data-an="camera">${ic("camera")} Câmera</button><button class="bt menor" data-an="foto">${ic("foto")} Fotos</button><button class="bt menor" data-an="arquivo">${ic("arquivo")} Arquivo</button></div>
      <p class="sub" style="margin-top:20px">Quem faz</p><div class="opcoes"></div>
      <div class="bts"><button class="bt largo" data-olhar hidden>Só perguntar sobre a foto</button><button class="bt casca largo" data-vai>Mandar para o PC</button></div>`,
      { fechou: () => { rasc = null; an.forEach((a) => a.foi || N.mandar("largar", { arq: a.arq })); } });
    const cx = $("textarea", f.el); cx.value = texto; if (!texto) setTimeout(() => cx.focus(), 350);
    const ops = () => { $(".opcoes", f.el).innerHTML = ["auto", "claude_code", "pc", ...(S.ias || []).filter((i) => i.tipo === "web").map((i) => i.id)].map((i) => `<button class="op ${i === q ? "on" : ""}" data-q="${h(i)}">${h(quem(i))}</button>`).join(""); };
    const pin = () => { $(".anexos", f.el).innerHTML = an.map((a, i) => `<div class="anexo" ${a.mini ? `style="background-image:url(${a.mini})"` : ""}>${a.mini ? "" : h(a.nome)}<button data-tira="${i}" aria-label="Tirar">${ic("x")}</button></div>`).join(""); $("[data-olhar]", f.el).hidden = !(an.length === 1 && an[0].mini); };
    ops(); if (!S.ias && no()) N.pedir("ias").then((r) => { S.ias = r.ias; ops(); }).catch(() => {});
    rasc = { cx, anexo: (a) => { an.push(a); pin(); } };
    f.el.addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return; const D = b.dataset;
      if (D.an) N.mandar("anexar", { tipo: D.an });
      else if (D.q) { q = D.q; ops(); }
      else if (D.tira) { N.mandar("largar", { arq: an[D.tira].arq }); an.splice(D.tira, 1); pin(); }
      else if ("vai" in D) {
        const t = cx.value.trim(); if (!t && !an.length) { cx.focus(); return; }
        an.forEach((a) => a.foi = true); N.mandar("trabalho", { texto: t, quem: q, anexos: an.map(({ arq, nome }) => ({ arq, nome })) }); toque();
        f.fecha(); ir("trabalhos"); recado(no() ? "Mandei para o PC." : "Guardei. Vai assim que achar o PC.");
      } else if ("olhar" in D) {
        const a = an[0], t = cx.value.trim() || "O que é isso?"; b.disabled = true; b.textContent = "Olhando…";
        const r = await tenta(N.olhar({ arq: a.arq, nome: a.nome }, t)); f.fecha();
        if (r) { S.eu = t; S.ele = r.texto; ir("jarvis"); falou(); }
      }
    });
    return rasc;
  }

  // ── pedido de sim ──
  let pedindo = null;
  function pedir(forca) {
    const vs = S.ped.filter((p) => forca || !S.adiados.has(p.id)); if (pedindo || !vs.length) return;
    const p = vs[0], dig = ["senha", "pagar"].includes(p.tipo);
    pedindo = p.id; S.adiados.add(p.id); toque(40);
    const f = folha(`<h2>${h(p.titulo)}</h2><p class="sub">${h([p.titulo_tarefa, p.detalhe].filter(Boolean).join("\n"))}</p>${dig ? `<p class="sub">${p.tipo === "pagar" ? "Pagamento eu pergunto toda vez." : "Eu preencho no site sem ver a senha."} Precisa da sua digital.</p>` : ""}
      <div class="bts"><button class="bt nao" data-r="nao">${h(p.nao || "Não")}</button><button class="bt sim" data-r="sim">${h(p.sim || (dig ? "Sim, com a digital" : "Sim"))}</button></div>
      ${p.tipo === "senha" ? `<button class="depois" data-r="sempre">Sim, e não perguntar mais para este login</button>` : ""}<button class="depois" data-r="depois">Decidir depois</button>`,
      { cls: "pedido", fechou: () => { pedindo = null; setTimeout(pedir, 400); } });
    const m = document.createElement("div"); m.className = "espia"; m.innerHTML = Mascote.svg(S.masc, dig ? "surpreso" : "repouso"); f.el.prepend(m); f.id = p.id; pilha.pedido = f;
    f.el.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-r]"); if (!b) return; const r = b.dataset.r;
      if (r === "depois") return f.fecha();
      $$("[data-r]", f.el).forEach((x) => x.disabled = true);
      const ok = await tenta(N.pedir("aprovar", { id: p.id, sim: r !== "nao", sempre: r === "sempre" }));
      if (!ok) return $$("[data-r]", f.el).forEach((x) => x.disabled = false);
      S.ped = S.ped.filter((x) => x.id !== p.id); f.fecha(); pintar();
    });
  }

  // ── Jarvis ──
  const CARA = { parado: "repouso", ouvindo: "ouvindo", pensando: "pensando", falando: "falando" };
  function jarvis() {
    $("#p-jarvis").innerHTML = `<div id="palco"><button id="mascote" aria-label="Falar com o Jarvis"></button><div id="fala" aria-live="polite"></div></div>
      <div id="agora"></div><div class="linha-topo"><button class="fino" id="ver-conv">${ic("conversa")} Conversa toda</button><button class="fino" id="parar" hidden>${ic("para")} Encerrar</button></div>
      <form id="escrever"><button type="button" class="redondo" id="juntar" aria-label="Mandar um trabalho com foto ou arquivo">${ic("soma")}</button><textarea rows="1" placeholder="Escreva para o Jarvis" enterkeyhint="send"></textarea><button class="redondo cheio" aria-label="Enviar">${ic("manda")}</button></form>`;
    masc = Mascote.montar($("#mascote"), S.masc, "repouso");
    const t = $("#escrever textarea"), cresce = () => { t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; };
    const manda = () => { const v = t.value.trim(); if (!v) return; if (!no()) return recado("Sem ligação com o PC. Para deixar guardado, mande como trabalho no botão +."); t.value = ""; cresce(); t.blur(); S.eu = v; S.ele = ""; falou(); N.mandar("voz", { v: "texto", texto: v }); };
    t.oninput = cresce; t.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); manda(); } };
    $("#escrever").onsubmit = (e) => { e.preventDefault(); manda(); };
    $("#juntar").onclick = () => { const v = t.value.trim(); t.value = ""; cresce(); novo(v); };
    $("#mascote").onclick = () => tocar(); $("#ver-conv").onclick = conversa; $("#parar").onclick = () => N.mandar("voz", { v: "parar" });
    falou(); agora();
  }
  function falou() {
    const f = $("#fala"); if (!f) return;
    const oi = S.lig === "recusado" ? "O PC não reconhece mais este celular. Pareie de novo em Mais." : no() ? S.nome ? `Oi, ${S.nome}. É só falar.` : "É só falar." : "Procurando o seu PC. O que você mandar como trabalho fica guardado.";
    const ele = S.ele || (S.eu ? "" : S.voz === "ouvindo" ? "Estou ouvindo" : oi);
    f.innerHTML = `${S.eu ? `<p class="eu">${h(S.eu)}</p>` : ""}<p class="ele ${ele.length > 150 ? "longa" : ""}">${h(ele || S.fase || "…")}</p>`; f.scrollTop = f.scrollHeight;
  }
  function agora() { const a = $("#agora"); if (a) a.innerHTML = S.voz === "parado" ? deles().filter(anda).slice(0, 2).map(linha).join("") : ""; }
  function voz(m) {
    if (m.e === "estado") {
      const antes = S.voz; S.voz = m.estado;
      if (m.estado === "ouvindo") { S.eu = ""; S.ele = ""; S.fase = ""; if (antes === "parado") ir("jarvis"); }
      if (m.estado === "pensando" && antes === "ouvindo") S.fase = "";
      document.documentElement.style.setProperty("--n", 0);
      $("#olhos").className = m.estado === "parado" ? (no() ? "" : "longe") : m.estado; $("#olhos").setAttribute("aria-label", { parado: "Falar com o Jarvis", ouvindo: "Terminei de falar", pensando: "Parar", falando: "Interromper e falar" }[m.estado]);
      $("#mascote").classList.toggle("voz", m.estado !== "parado"); masc.cara(m.estado === "parado" && !no() ? "dormindo" : CARA[m.estado]); $("#parar").hidden = m.estado === "parado"; $("#ver-conv").hidden = m.estado !== "parado"; agora(); ilha();
    } else if (m.e === "legenda") { if (m.de === "eu") S.eu += m.texto; else S.ele += m.texto; }
    else if (m.e === "fase" && m.modo === "trabalhando") S.fase = m.texto;
    else if (m.e === "resposta") { if (m.ouvi) S.eu = m.ouvi; if (m.texto) S.ele = m.texto; buscarConv(); }
    else if (m.e === "erro") { S.ele = ""; S.eu = ""; recado(m.texto); }
    falou();
  }
  const tocar = () => { toque(); N.mandar("voz", { v: "tocar" }); };
  window.nivel = (n) => document.documentElement.style.setProperty("--n", n);
  const buscarConv = () => no() && N.pedir("conversa").then((r) => { S.conv = r.conversa; }).catch(() => {});
  function conversa() {
    folha(`<h2>Conversa</h2><div class="conv">${S.conv.length ? S.conv.map((m) => `<p class="${m.de === "eu" ? "eu" : ""}">${h(m.texto)}</p>`).join("") : `<p class="leve">Ainda não conversamos por aqui.</p>`}</div>`, { cls: "cheia", ao: (o) => { o.el.scrollTop = o.el.scrollHeight; } });
  }

  // ── PC ──
  let relPc, relTela, telaJpg = "";
  P.pc = () => {
    const p = S.pc || {}, m = p.musica || {};
    const med = (n, v) => `<div><b>${v ?? "–"}${v == null ? "" : "%"}</b><span class="mini">${n}</span><div class="enche"><i style="width:${v || 0}%"></i></div></div>`;
    return `<div class="cab"><h1>Seu PC</h1><button class="bt menor" data-pc="bloquear">${ic("cadeado")} Bloquear</button></div>
      <button class="vista" data-ver-tela aria-label="Ver a tela do PC">${telaJpg ? `<img src="data:image/jpeg;base64,${telaJpg}" alt="Tela do PC">` : ""}<span class="${telaJpg ? "aovivo" : "bt"}">${relTela ? "Ao vivo. Toque para parar" : telaJpg ? "Toque para continuar" : "Ver a tela agora"}</span></button>
      <div class="volume"><button class="redondo" data-pc="mudo" aria-label="Mudo">${ic(p.mudo ? "mudo" : "som")}</button><input type="range" min="0" max="100" value="${p.volume ?? 50}" style="--v:${p.volume ?? 50}" aria-label="Volume do PC" ${p.volume == null ? "disabled" : ""}><output>${p.volume ?? "–"}</output></div>
      <div class="toca"><div><b>${h(m.titulo || "Música")}</b><small>${h(m.artista || (m.app ? "Spotify parado" : "Nada tocando no PC"))}</small></div><button class="redondo" data-pc="anterior" aria-label="Anterior">${ic("ant")}</button><button class="redondo cheio" data-pc="alternar" aria-label="Tocar ou pausar">${ic(m.tocando ? "pausa" : "toca")}</button><button class="redondo" data-pc="proxima" aria-label="Próxima">${ic("prox")}</button></div>
      <div class="medidas">${med("Processador", p.cpu)}${med("Memória", p.memoria)}${med("Disco", p.disco)}</div>
      <h2 class="sec">Se algo sair do controle</h2><button class="bt perigo segura" data-parar-tudo><span>Segure para parar todos os trabalhos</span></button>`;
  };
  const buscarPc = async () => { if (S.aba !== "pc" || !no() || document.hidden) return; const r = await N.pedir("pc").catch(() => null); if (r) { S.pc = r; if (S.aba === "pc" && !$("#p-pc input:active") && !$("#p-pc .vai")) pintarAba(); } };
  const pararTela = () => { clearTimeout(relTela); relTela = null; };
  async function verTela() {
    if (relTela) { pararTela(); return pintarAba(); }
    relTela = 1; const ate = Date.now() + 120000;      // para sozinho em 2 min, para não gastar o 4G
    const vai = async () => { const r = await tenta(N.pedir("tela", { grande: innerWidth > innerHeight })); if (!relTela) return; if (!r || S.aba !== "pc" || document.hidden || Date.now() > ate) { pararTela(); return pintarAba(); } telaJpg = r.jpg; pintarAba(); relTela = setTimeout(vai, 1800); };
    pintarAba(); vai();
  }

  // ── Mais ──
  const ACOES = { falar: "Falar com o Jarvis", status: "Contar como está tudo", parar_tudo: "Parar todos os trabalhos" };
  const liga = (k, t, d) => `<button class="item" data-liga="${k}" role="switch" aria-checked="${!!S.aj[k]}"><div><b>${t}</b><small>${d}</small></div><span class="liga ${S.aj[k] ? "on" : ""}"></span></button>`;
  const gestos = () => (S.aj.gestos || "").split(";").filter(Boolean).map((g) => g.split("="));
  const teclas = (s) => `<span class="gesto">${[...s].map((c) => `<i>${c === "-" ? "−" : "+"}</i>`).join("")}</span>`;
  P.mais = () => `<div class="cab"><h1>Mais</h1></div>
    ${S.perm.mic === false ? `<div class="aviso">Sem o microfone eu não ouço você.<br><button class="bt menor" data-perm="mic">Liberar o microfone</button></div>` : ""}
    ${S.perm.avisos === false ? `<div class="aviso">As notificações estão desligadas: você não vai ver quando eu precisar do seu sim.<br><button class="bt menor" data-perm="avisos">Ligar as notificações</button></div>` : ""}
    ${S.perm.bateria === false ? `<div class="aviso">O Android pode me desligar com a tela apagada.<br><button class="bt menor" data-perm="bateria">Me deixar sempre ligado</button></div>` : ""}
    <button class="item" data-cofre><div><b>Cofre de senhas</b><small>O que eu posso usar sozinho e onde já usei</small></div>${ic("seta")}</button>
    <h2 class="sec">Conversa</h2>
    ${liga("continua", "Conversa contínua", "Depois de responder, volto a ouvir sozinho")}
    ${liga("abre_ouvindo", "Abrir já ouvindo", "Abriu o app, pode falar")}
    ${liga("avisos_fone", "Falar os avisos no fone", "Só com fone conectado e o app fechado")}
    <button class="item" data-perm="assistente"><div><b>Usar como assistente do celular</b><small>Para me chamar segurando o botão lateral, escolha Jarvis Ilha</small></div>${ic("seta")}</button>
    <h2 class="sec">Botões de volume</h2>
    ${liga("volume", "Atalhos com a tela apagada", "O que não for atalho continua mudando o volume")}
    ${S.aj.volume ? gestos().map(([s, a]) => `<button class="item" data-gesto="${h(s)}"><div><b>${h(ACOES[a] || a)}</b></div>${teclas(s)}</button>`).join("") + `<button class="item" data-gesto=""><div><b class="leve">Novo atalho</b></div>${ic("soma")}</button>` : ""}
    <h2 class="sec">Ligação</h2>
    <div class="item"><div><b>${h({ ligado: "Ligado ao PC", procurando: "Procurando o PC", recusado: "Precisa parear de novo", desligado: "Desligado" }[S.lig] || "")}</b><small>Este celular se chama ${h(S.aj.aparelho || "")}</small></div></div>
    <button class="item" data-parear><div><b>Parear de novo</b><small>Ler outro QR do PC</small></div>${ic("qr")}</button>
    <button class="item" data-esquecer><div><b style="color:var(--vermelho)">Desligar este celular do PC</b></div></button>`;

  function editarGesto(seq) {
    const velho = seq; let s = seq || "", a = (gestos().find((g) => g[0] === seq) || [0, "falar"])[1];
    const f = folha("", {});
    const pin = () => { f.corpo.innerHTML = `<h2>${velho ? "Mudar atalho" : "Novo atalho"}</h2><p class="sub">Toque na ordem dos cliques, de 2 a 5.</p><div style="min-height:52px;margin:18px 0 12px;display:flex;align-items:center">${s ? teclas(s) : `<span class="mini">Nenhum clique ainda</span>`}</div>
      <div class="bts"><button class="bt largo" data-c="-">Volume −</button><button class="bt largo" data-c="+">Volume +</button><button class="bt" data-c="x">Limpar</button></div><p class="sub" style="margin-top:20px">O que faz</p><div class="opcoes">${Object.entries(ACOES).map(([k, n]) => `<button class="op ${k === a ? "on" : ""}" data-ac="${k}">${n}</button>`).join("")}</div>
      <div class="bts">${velho ? `<button class="bt perigo" data-fora>Apagar</button>` : ""}<button class="bt casca largo" data-salva ${s.length < 2 ? "disabled" : ""}>Salvar</button></div>`; };
    pin();
    f.el.addEventListener("click", (e) => {
      const D = e.target.closest("button")?.dataset; if (!D) return;
      if (D.c) { s = D.c === "x" ? "" : s.length < 5 ? s + D.c : s; pin(); } else if (D.ac) { a = D.ac; pin(); }
      else if ("salva" in D || "fora" in D) { const l = gestos().filter((g) => g[0] !== velho && g[0] !== s); if ("salva" in D) l.push([s, a]); if (!l.length) return recado("Deixe pelo menos um atalho, ou desligue os atalhos."); N.mandar("ajuste", { k: "gestos", v: l.map((g) => g.join("=")).join(";") }); f.fecha(); }
    });
  }

  const NIV = { perguntar: "Perguntar", uma_vez: "Uma vez", regra: "Sempre pode" };
  async function cofre() {
    const f = folha(`<h2>Cofre de senhas</h2><p class="sub">Abrindo…</p>`, { cls: "cheia" });
    const pin = (d) => { if (!d) return; f.corpo.innerHTML = `<h2>Cofre de senhas</h2><p class="sub">As senhas ficam no Windows e não aparecem aqui. Para guardar uma nova, use o Cofre no PC.</p>
      ${d.logins.length ? d.logins.map((l) => `<div style="padding:16px 0;border-bottom:1px solid var(--linha)"><b>${h(l.nome)}</b><p class="mini">${h(l.usuario)}</p>${l.categoria === "pagamento" ? `<p class="leve" style="margin-top:8px">Envolve dinheiro. Eu pergunto toda vez.</p>` : `<div class="opcoes">${Object.entries(NIV).map(([k, n]) => `<button class="op ${l.nivel === k ? "on" : ""}" data-niv="${k}" data-id="${h(l.id)}">${n}</button>`).join("")}</div>`}</div>`).join("") : `<div class="vazio"><b>Cofre vazio</b>Guarde o primeiro login pelo PC, na página Cofre.</div>`}
      ${d.logins.length ? `<div class="bts"><button class="bt perigo" data-revogar>Voltar tudo a perguntar</button></div>` : ""}${d.usos.length ? `<h2 class="sec">Onde usei</h2>${d.usos.map((u) => `<div class="item"><div><b>${h(u.nome)}</b><small>${h(quando(u.ts))}${u.para ? ", para " + h(u.para) : ""}</small></div></div>`).join("")}` : ""}`; };
    const d = await tenta(N.pedir("cofre")); d ? pin(d) : f.fecha();
    f.el.addEventListener("click", async (e) => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.niv) pin(await tenta(N.pedir("cofre", { acao: "nivel", id: b.dataset.id, nivel: b.dataset.niv }))); else if ("revogar" in b.dataset) { pin(await tenta(N.pedir("cofre", { acao: "revogar" }))); recado("Volto a perguntar em todos."); } });
  }

  // ── parear ──
  function parear(sim) {
    let p = $("#parear"); if (!sim) { p?.remove(); return; } if (p) return;
    p = document.createElement("div"); p.id = "parear";
    p.innerHTML = `<div class="m">${Mascote.svg(S.masc, "feliz")}</div><h1>Vamos ligar este celular ao seu PC</h1><ol><li>No PC, abra o Jarvis Ilha e entre em Configurações, Celular e agendas.</li><li>Ligue o acesso e toque em Parear um celular.</li><li>Leia o QR que aparecer.</li></ol>
      <button class="bt casca" data-ler>${ic("qr")} Ler o QR do PC</button><button class="bt" data-colar>Tenho o código escrito</button><input class="caixa" placeholder="jarvisilha://parear?…" autocapitalize="off" autocomplete="off" hidden>`;
    document.body.appendChild(p); const i = $("input", p);
    $("[data-ler]", p).onclick = () => N.mandar("ler_qr"); $("[data-colar]", p).onclick = (e) => { if (i.hidden) { i.hidden = false; i.focus(); e.target.textContent = "Usar este código"; } else if (i.value.trim()) N.mandar("parear", { link: i.value }); };
  }

  // ── geral ──
  function ilha() {
    const el = $("#ilha"), and = deles().filter(anda), n = S.ped.length + deles().filter(espera).length; let c = "", t, b = "";
    if (n) { c = "sim"; t = S.ped.length ? "Preciso do seu sim" : "Tenho uma pergunta"; b = n > 1 ? n : ""; }
    else if (!no()) { c = S.lig === "procurando" ? "procurando" : ""; t = { procurando: "Procurando o PC", recusado: "Parear de novo", desligado: "Desligado" }[S.lig]; }
    else if (and.length) { c = "ligado fazendo"; t = and.length > 1 ? `${and.length} trabalhos andando` : and[0].titulo || "Trabalhando"; b = and.length === 1 && and[0].progresso ? and[0].progresso + "%" : ""; }
    else { c = "ligado"; t = "PC ligado"; }
    el.className = c; $("span", el).textContent = t; $("b", el).textContent = b;
    $("[data-aba=trabalhos]").classList.toggle("tem", n > 0);
  }
  $("#ilha").onclick = () => { if (S.ped.length) return pedir(true); const p = deles().find(espera); if (p) return verTrabalho(p.id); if (S.lig === "recusado") return parear(true); const a = deles().filter(anda); if (a.length === 1) return verTrabalho(a[0].id); ir(a.length ? "trabalhos" : "pc"); };
  function pintarAba() { if (P[S.aba]) { const el = $("#p-" + S.aba), y = el.scrollTop; el.innerHTML = P[S.aba](); el.scrollTop = y; } }
  function pintar() { ilha(); agora(); pintarAba(); }
  function ir(aba) {
    if (!["jarvis", "trabalhos", "pc", "mais"].includes(aba)) return;
    if (aba !== "pc") { pararTela(); clearInterval(relPc); }
    const mudou = S.aba !== aba; S.aba = aba; $$(".pagina").forEach((p) => p.hidden = p.id !== "p-" + aba); $$("[data-aba]").forEach((b) => { b.classList.toggle("on", b.dataset.aba === aba); b.setAttribute("aria-current", b.dataset.aba === aba ? "page" : "false"); }); pintarAba();
    if (aba === "pc" && mudou) { buscarPc(); clearInterval(relPc); relPc = setInterval(buscarPc, 5000); }
  }
  [["jarvis", "conversa", "Jarvis"], ["trabalhos", "lista", "Trabalhos"], ["pc", "pc", "PC"], ["mais", "mais", "Mais"]].forEach(([a, i, n]) => { const b = $(`[data-aba=${a}]`); b.innerHTML = ic(i) + `<span>${n}</span>`; b.onclick = () => { toque(8); ir(a); }; });

  // tocar = fala e ele percebe quando acabou; segurar = rádio, solta e manda
  { const o = $("#olhos"); let t, seg = false;
    o.onpointerdown = (e) => { o.setPointerCapture(e.pointerId); o.classList.add("aperta"); seg = false; t = setTimeout(() => { seg = true; toque(25); N.mandar("voz", { v: "segurar" }); }, 380); };
    const solta = (e) => { o.classList.remove("aperta"); clearTimeout(t); if (seg) N.mandar("voz", { v: "soltar" }); else if (e.type === "pointerup") tocar(); seg = false; };
    o.onpointerup = solta; o.onpointercancel = solta; o.onkeydown = (e) => { if (e.key === "Enter") tocar(); }; }

  $("#paginas").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return; const D = b.dataset;
    if (D.tr) verTrabalho(D.tr); else if ("novo" in D) novo();
    else if (D.filaTirar) N.mandar("fila", { unico: D.filaTirar, tirar: true }); else if (D.filaDeNovo) N.mandar("fila", { unico: D.filaDeNovo });
    else if ("verTela" in D) verTela();
    else if (D.pc) { toque(); const r = await tenta(N.pedir("pc_acao", { acao: D.pc })); if (r && D.pc === "bloquear") recado("PC bloqueado."); setTimeout(buscarPc, 500); }
    else if (D.liga) N.mandar("ajuste", { k: D.liga, v: !S.aj[D.liga] }); else if ("gesto" in D) editarGesto(D.gesto);
    else if (D.perm) N.mandar("permissao", { qual: D.perm }); else if ("cofre" in D) cofre(); else if ("parear" in D) N.mandar("ler_qr"); else if ("esquecer" in D) N.mandar("esquecer");
  });
  $("#p-pc").addEventListener("input", (e) => { if (e.target.type === "range") { e.target.style.setProperty("--v", e.target.value); $("output", e.target.parentNode).textContent = e.target.value; } });
  $("#p-pc").addEventListener("change", (e) => { if (e.target.type === "range") tenta(N.pedir("pc_acao", { acao: "volume", valor: +e.target.value })); });
  { let t; const pc = $("#p-pc");
    pc.addEventListener("pointerdown", (e) => { const b = e.target.closest("[data-parar-tudo]"); if (!b) return; b.classList.add("vai"); t = setTimeout(async () => { b.classList.remove("vai"); toque(60); const r = await tenta(N.pedir("parar_tudo")); if (r) recado(r.parados ? `Parei ${r.parados === 1 ? "1 trabalho" : r.parados + " trabalhos"}.` : "Não tinha nada andando."); }, 900); });
    for (const ev of ["pointerup", "pointercancel", "pointerleave"]) pc.addEventListener(ev, () => { clearTimeout(t); $(".vai", pc)?.classList.remove("vai"); }, true); }

  // ── o que chega ──
  const M = {
    bordas: (m) => { const r = document.documentElement.style; r.setProperty("--cima", m.cima + "px"); r.setProperty("--baixo", Math.max(8, m.baixo) + "px"); r.setProperty("--teclado", m.teclado + "px"); document.body.classList.toggle("digitando", m.teclado > 0); },
    ajustes: (m) => { S.aj = m.d; S.pareado = m.d.pareado; parear(!S.pareado); if (S.aba === "mais") pintarAba(); },
    permissoes: (m) => { S.perm = m; if (S.aba === "mais") pintarAba(); },
    ligacao: (m) => { S.lig = m.estado; if (S.voz === "parado") { $("#olhos").className = no() ? "" : "longe"; masc.cara(no() ? "repouso" : "dormindo"); } falou(); pintar(); if (no() && S.aba === "pc") buscarPc(); },
    retrato: (m) => {
      const d = m.d; S.tr = Object.fromEntries(d.tarefas.map((t) => [t.id, t])); S.ped = m.velho ? [] : [...d.aprovacoes, ...d.envios]; S.perg = m.velho ? [] : d.perguntas; S.conv = d.conversa; S.nome = d.perfil?.nome || S.nome;
      if (d.mascote?.olhos) { S.masc = d.mascote; document.documentElement.style.setProperty("--acento", d.mascote.olhos); if (d.mascote.corpo) document.documentElement.style.setProperty("--casca", claro(d.mascote.corpo)); masc.config(d.mascote); }
      falou(); pintar(); fecharVelhos(); pedir();
    },
    fila: (m) => { S.fila = m.itens; if (S.aba === "trabalhos") pintarAba(); },
    mandou: (m) => { if (m.d) S.tr[m.d.id] = m.d; pintar(); },
    voz, aviso: (m) => recado(m.texto),
    ir: (m) => { if (m.aba === "novo") novo(); else if (m.aba === "pedido") pedir(true); else if (m.aba === "trabalho") { ir("trabalhos"); verTrabalho(m.tarefa); } else ir(m.aba); },
    compartilhou: (m) => { novo(m.texto); }, anexou: (m) => novo().anexo(m.anexo),
    ev: (m) => {
      const d = m.d;
      if (m.e === "tarefa") { S.tr[d.id] = { ...S.tr[d.id], ...d }; if (!["perguntando", "esperando_resposta", "rodando"].includes(d.estado)) S.perg = S.perg.filter((p) => p.tarefa !== d.id); }
      else if (m.e === "aprovacao") { if (d.tipo === "pergunta") S.perg = [...S.perg.filter((p) => p.tarefa !== d.tarefa), { tarefa: d.tarefa, texto: d.titulo + (d.detalhe ? "\n" + d.detalhe : "") }]; else if (!S.ped.some((p) => p.id === d.id)) S.ped.push(d); }
      else if (m.e === "aprovacao_resolvida") { S.ped = S.ped.filter((p) => p.id !== d.id); if (d.tipo === "pergunta") S.perg = S.perg.filter((p) => p.tarefa !== d.tarefa); }
      else if (m.e === "envios") S.ped = [...S.ped.filter((p) => p.tipo !== "envio"), ...d.lista];
      else if (m.e === "entrega") { if (S.voz === "parado") { masc.cara("conseguiu"); setTimeout(() => S.voz === "parado" && masc.cara(no() ? "repouso" : "dormindo"), 3500); } recado(`Pronto: ${d.titulo}`); }
      else if (m.e === "conversa") return buscarConv();
      if (ativo && (d.id === ativo.id || d.tarefa === ativo.id)) ativo.buscar();
      pintar(); fecharVelhos(); pedir();
    },
  };
  function fecharVelhos() { const f = pilha.pedido; if (f && !f.foi && !S.ped.some((p) => p.id === f.id)) f.fecha(); }     // já responderam no PC
  function claro(c) { const n = parseInt(c.slice(1), 16), l = ((n >> 16) & 255) * .299 + ((n >> 8) & 255) * .587 + (n & 255) * .114; return l > 170 ? c : "#F2F4F7"; }     // mascote escuro não pode apagar os botões
  N.ouvir = (m) => M[m.t] && M[m.t](m);
  jarvis(); ir("jarvis"); ilha(); N.mandar("pronta");
})();
