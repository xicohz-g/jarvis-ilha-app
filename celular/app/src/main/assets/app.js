/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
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
    seta: '<path d="m9 5 7 7-7 7"/>', som: '<path d="M4 9.500v5h3.500l4.500 4v-13l-4.500 4zM16 9a4 4 0 0 1 0 6M18.500 6.500a8 8 0 0 1 0 11"/>', mudo: '<path d="M4 9.500v5h3.500l4.500 4v-13l-4.500 4zM16 10l5 5M21 10l-5 5"/>',
    olho: '<path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12z"/><circle cx="12" cy="12" r="2.700"/>', baixar: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>', link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>', volta: '<path d="M4 9h10a5.500 5.500 0 0 1 0 11H9M8 5 4 9l4 4"/>', casa: '<path d="M4 19h16M6.500 19c0-5 2.500-8 6-8s5 3.500 5 8M12.500 11V5M12.500 5c-2-2-4.500-1.500-5.500.500M12.500 5c2-2 4.500-1.500 5.500.500"/>', funcoes: '<circle cx="12" cy="8" r="4.500"/><path d="M12 12.500V21M7 21h10"/>', teclado: '<rect x="2.500" y="6" width="19" height="12" rx="2.500"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>', gira: '<rect x="3" y="8" width="12" height="8" rx="2"/><path d="M18 5a7 7 0 0 1 2.500 8M18 5h3M18 5v3"/>', mao: '<path d="M8 12V5.500a1.500 1.500 0 0 1 3 0V11l6 1.300a2 2 0 0 1 1.600 2.300L18 19a2.500 2.500 0 0 1-2.500 2h-4a3 3 0 0 1-2.500-1.300L5.500 15A1.600 1.600 0 0 1 8 13z"/>', cel: '<rect x="6.500" y="2.500" width="11" height="19" rx="3"/><path d="M10.500 18.500h3"/>', certo: '<path d="m5 12.500 4.500 4.500L19 7.500"/>', qr: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M8 8h3v3H8zM13 13h3v3h-3z"/>',
  };
  const ic = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${I[n]}</svg>`;
  const S = { aba: "jarvis", lig: "procurando", pareado: true, aj: {}, tr: {}, ped: [], perg: [], conv: [], fila: [], voz: "parado", masc: {}, nome: "", ias: null, pc: null, cofre: null, perm: {}, eu: "", ele: "", foto: "", uso: {}, funcoes: [], afazer: [], lemb: [], clima: {}, livre: 0, seg: "trabalhos", adiados: new Set() };
  const no = () => S.lig === "ligado";
  let masc, cena;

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
  window.voltar = () => { if (remoto) { remoto.fecha(); return true; } if (pilha.length) { pilha[pilha.length - 1].fecha(); return true; } if (S.aba !== "jarvis") { ir("jarvis"); return true; } return false; };

  // ── trabalhos ──
  const EST = { nova: "Começando", perguntando: "Quer saber uma coisa", aguardando_sim: "Esperando o seu sim", na_fila: "Na fila", rodando: "Trabalhando", esperando_resposta: "Quer saber uma coisa", pronta: "Pronto", falhou: "Parou", cancelada: "Cancelado" };
  const quem = (q) => ({ claude_code: "Claude Code", jarvis: "Jarvis", pc: "Jarvis, no PC", celular: "Jarvis, neste celular", auto: "Jarvis escolhe" }[q] || (S.ias || []).find((i) => i.id === q)?.nome || q || "Claude Code");
  const deles = () => Object.values(S.tr).sort((a, b) => (b.criada || 0) - (a.criada || 0));
  const espera = (t) => ["perguntando", "esperando_resposta"].includes(t.estado) || S.perg.some((p) => p.tarefa === t.id);
  const anda = (t) => ["nova", "na_fila", "rodando"].includes(t.estado) && !espera(t);
  function linha(t) {
    const and = anda(t), voce = espera(t) || t.estado === "aguardando_sim";
    const sub = and ? t.passo || EST[t.estado] : voce ? EST[t.estado === "rodando" ? "perguntando" : t.estado] : t.estado === "falhou" ? t.erro || "Parou" : `${EST[t.estado]} ${quando(t.atualizada)}`;
    return `<button class="tr ${and ? "anda" : ""} ${voce ? "voce" : ""} ${t.estado === "falhou" ? "ruim" : ""}" data-tr="${h(t.id)}" style="--p:${t.progresso || 0}%"><b>${h(t.titulo || t.ideia)}</b><small>${h(sub)}</small>${and && t.progresso ? `<span class="pct">${t.progresso}%</span>` : ""}</button>`;
  }
  const P = {};
  const trabalhos = () => {
    const ts = deles(), voce = ts.filter((t) => espera(t) || t.estado === "aguardando_sim"), and = ts.filter(anda), resto = ts.filter((t) => !voce.includes(t) && !and.includes(t));
    const bloco = (tit, l, c = "") => l.length ? `<h2 class="sec ${c}">${tit}</h2>${l.map(linha).join("")}` : "";
    const fila = S.fila.length ? `<h2 class="sec">Esperando para sair do celular</h2>${S.fila.map((f) => `<div class="item"><div><b>${h(f.texto || f.anexos?.[0]?.nome || "Arquivo")}</b><small>${h(f.erro || (no() ? "Mandando agora" : "Vai assim que achar o PC"))}</small></div>${f.erro ? `<button class="redondo" data-fila-de-novo="${h(f.unico)}" aria-label="Tentar de novo">${ic("volta")}</button>` : ""}<button class="redondo" data-fila-tirar="${h(f.unico)}" aria-label="Desistir">${ic("x")}</button></div>`).join("")}` : "";
    return `${fila}${bloco("Precisa de você", voce, "voce")}${bloco("Fazendo agora", and)}${bloco("Terminados", resto)}
      ${ts.length || S.fila.length ? "" : `<div class="vazio"><b>Nada na mesa</b>Diga ou escreva o que precisa ser feito. O PC faz e avisa aqui quando ficar pronto.</div>`}`;
  };
  const QDO = [["", "Só anotar"], ["10", "Em 10 min"], ["60", "Em 1 hora"], ["20h", "Hoje às 20h"], ["9h", "Amanhã às 9h"]];
  const afazer = () => {
    const ab = S.afazer.filter((t) => !t.feita), fe = S.afazer.filter((t) => t.feita).slice(0, 12), li = (t) => `<div class="fn-lin ${t.feita ? "feito" : ""}"><button class="marca" data-fez="${h(t.id)}" aria-label="Concluir">${ic("certo")}</button><div>${h(t.texto)}</div><button data-tira-t="${h(t.id)}" aria-label="Apagar">${ic("x")}</button></div>`;
    return `<div class="pt" style="--fc:var(--acento)"><form class="fn-form" data-anota style="margin-top:0"><label class="fn-cx"><input placeholder="Comprar óculos de natação" aria-label="O que anotar" value="${h(S.rasT || "")}"></label><div class="fn-ops">${QDO.map(([k, n]) => `<button type="button" data-qdo="${k}" class="${(S.qdo || "") === k ? "on" : ""}">${n}</button>`).join("")}</div><button class="forte">${S.qdo ? "Me lembrar" : "Anotar"}</button></form>
      ${S.lemb.length ? `<h2>Vou te lembrar</h2>${S.lemb.map((l) => `<div class="fn-lin"><div>${h(l.texto)}<small>${h(em(l.quando))}</small></div><button data-tira-l="${h(l.id)}" aria-label="Apagar">${ic("x")}</button></div>`).join("")}` : ""}
      ${ab.length ? `<h2>A fazer</h2>${ab.map(li).join("")}` : S.lemb.length ? "" : `<div class="vazio"><b>Lista limpa</b>Anote aqui ou fale “me lembra de…”.</div>`}${fe.length ? `<h2 class="fraco">Feitas</h2>${fe.map(li).join("")}` : ""}</div>`;
  };
  const em = (ts) => { const d = new Date(ts * 1000), m = Math.round((d - Date.now()) / 60000), hm = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }); return m < 1 ? "agora" : m < 60 ? `em ${m} min` : d.toDateString() === new Date().toDateString() ? "hoje às " + hm : d.toLocaleDateString("pt-BR", { weekday: "short", day: "numeric", month: "short" }).replaceAll(".", "") + " às " + hm; };
  P.fazer = () => `<div class="cab"><h1>Fazer</h1><button class="bt casca menor" data-novo>${ic("soma")} Trabalho</button></div>
    <div class="opcoes" style="margin-top:-8px;margin-bottom:14px">${[["trabalhos", "O PC faz"], ["afazer", "Eu faço"]].map(([k, n]) => `<button class="op ${S.seg === k ? "on" : ""}" data-seg="${k}">${n}</button>`).join("")}</div>${S.seg === "afazer" ? afazer() : trabalhos()}`;
  const mudaAfazer = async (d) => { const r = await tenta(N.pedir("afazer", d)); if (r) { S.afazer = r.afazer; S.lemb = r.lembretes; if (S.aba === "fazer") pintarAba(); } return r; };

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
      <div class="bts"><button class="bt largo" data-olhar hidden>Só perguntar sobre a foto</button><button class="bt largo" data-guarda hidden>Só guardar no PC</button><button class="bt casca largo" data-vai>Mandar para o PC</button></div>`,
      { fechou: () => { rasc = null; an.forEach((a) => a.foi || N.mandar("largar", { arq: a.arq })); } });
    const cx = $("textarea", f.el); cx.value = texto; if (!texto) setTimeout(() => cx.focus(), 350);
    const ops = () => { $(".opcoes", f.el).innerHTML = ["auto", "pc", "celular", "claude_code", ...(S.ias || []).filter((i) => i.tipo === "web").map((i) => i.id)].map((i) => `<button class="op ${i === q ? "on" : ""}" data-q="${h(i)}">${h(quem(i))}</button>`).join(""); };
    const pin = () => { $(".anexos", f.el).innerHTML = an.map((a, i) => `<div class="anexo" ${a.mini ? `style="background-image:url(${a.mini})"` : ""}>${a.mini ? "" : h(a.nome)}<button data-tira="${i}" aria-label="Tirar">${ic("x")}</button></div>`).join(""); $("[data-olhar]", f.el).hidden = !(an.length === 1 && an[0].mini); $("[data-guarda]", f.el).hidden = !an.length; };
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
        f.fecha(); S.novoFoi = no(); if (!no()) { S.seg = "trabalhos"; ir("fazer"); recado("Guardei. Vai assim que achar o PC."); }
      } else if ("guarda" in D) {
        b.disabled = true; b.textContent = "Mandando…"; let n = 0;
        for (const a of an) if (await tenta(N.guardar({ arq: a.arq, nome: a.nome }))) n++;
        if (n < an.length) { b.disabled = false; b.textContent = "Tentar de novo"; } else { f.fecha(); recado("Guardei no PC, em Downloads, na pasta Do celular."); }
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
    $("#p-jarvis").innerHTML = `<div id="lugar"></div><div id="fala" aria-live="polite"></div><div id="vao"></div>
      <div class="linha-topo"><button class="fino" id="olha">${ic("camera")} Olha isso</button><button class="fino" id="ver-conv">${ic("conversa")} Conversa</button><button class="fino" id="parar" hidden>${ic("para")} Encerrar</button></div>
      <form id="escrever"><button type="button" class="redondo" id="juntar" aria-label="Mandar um trabalho com foto ou arquivo">${ic("soma")}</button><textarea rows="1" placeholder="Escreva para o Jarvis" enterkeyhint="send"></textarea><button class="redondo cheio" aria-label="Enviar">${ic("manda")}</button></form>`;
    cena = Cena.montar($("#lugar"), { falar: () => tocar(), funcao: abrirFuncao, barco: (id) => verTrabalho(id), texto: (claro) => $("#p-jarvis").classList.toggle("dia", !claro) });
    masc = { cara: cena.cara, config: (c) => cena.dados({ mascote: c }) }; cena.mascote.id = "mascote";
    cena.dados({ chao: .6, largura: 1.08, barcoY: .05, icone: Partes.icone });
    const t = $("#escrever textarea"), cresce = () => { t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; };
    const manda = () => { const v = t.value.trim(); if (!v) return; if (!no()) return recado("Sem ligação com o PC. Para deixar guardado, mande como trabalho no botão +."); t.value = ""; cresce(); t.blur(); diz(v); };
    t.oninput = cresce; t.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); manda(); } };
    $("#escrever").onsubmit = (e) => { e.preventDefault(); manda(); };
    $("#juntar").onclick = () => { const v = t.value.trim(); t.value = ""; cresce(); novo(v); };
    $("#olha").onclick = () => { toque(); if (S.perm.camera === false) return N.mandar("permissao", { qual: "camera" }); if (!no()) return recado("Sem ligação com o PC."); diz("Olha isso"); };
    $("#ver-conv").onclick = conversa; $("#parar").onclick = () => N.mandar("voz", { v: "parar" });
    falou(); agora();
  }
  function diz(v) { S.eu = v; S.ele = ""; S.fase = ""; S.foto = ""; falou(); N.mandar("voz", { v: "texto", texto: v }); }
  function falou() {
    const f = $("#fala"); if (!f) return; const hr = new Date().getHours(), c = S.clima;
    const oi = `${hr < 5 ? "Boa noite" : hr < 12 ? "Bom dia" : hr < 18 ? "Boa tarde" : "Boa noite"}${S.nome ? ", " + S.nome : ""}.`;
    const nada = S.lig === "recusado" ? "O PC não reconhece mais este celular. Pareie de novo nos ajustes." : no() ? oi : "Procurando o seu PC. O que você mandar como trabalho fica guardado.";
    const ele = S.ele || (S.eu ? "" : S.voz === "ouvindo" ? "Estou ouvindo" : nada), parado = no() && ele === oi;
    f.innerHTML = `${S.foto ? `<img class="tirada" src="${S.foto}" alt="Foto que acabei de tirar">` : ""}${S.eu ? `<p class="eu">${h(S.eu)}</p>` : ""}<p class="ele ${ele.length > 150 ? "longa" : ""} ${parado ? "oi" : ""}">${h(ele || S.fase || "…")}</p>${parado && c.temp != null ? `<p class="eu">${c.temp}°, ${h(c.ceu)}${c.chuva >= 40 && !/chuva|garoa|temporal/.test(c.ceu) ? `. Pode chover (${c.chuva}%)` : ""}</p>` : ""}`; f.scrollTop = f.scrollHeight;
  }
  function agora() { cena && cena.dados({ barcos: S.voz === "parado" ? deles().filter(anda).map((t) => ({ id: t.id, p: t.progresso })) : [], funcoes: S.funcoes, clima: S.clima }); }

  // ── funções que nasceram na conversa ──
  let pgFn = null;
  const opsFn = (m) => ({ pedir: (d) => N.pedir("funcoes", d), aviso: recado, lista: () => S.funcoes, abrir: abrirFuncao, confirmar, ...m });
  function abrirFuncao(id) { let p; const f = folha("", { cls: "cheia", fechou: () => { p.sair(); if (S.fn?.id === id) S.fn = null; } }); p = Partes.funcao(f.corpo, id, opsFn({ saiu: () => f.fecha() })); S.fn = { id, ver: p.ver }; }
  function confirmar(t, x, b) { return new Promise((ok) => { let r = false; const f = folha(`<h2>${h(t)}</h2><p class="sub">${h(x)}</p><div class="bts"><button class="bt largo" data-n>Não</button><button class="bt casca largo" data-s>${h(b)}</button></div>`, { fechou: () => ok(r) }); f.el.onclick = (e) => { const z = e.target.closest("button"); if (z) { r = "s" in z.dataset; f.fecha(); } }; }); }

  function voz(m) {
    if (m.e === "estado") {
      const antes = S.voz; S.voz = m.estado;
      if (m.estado === "ouvindo") { S.eu = ""; S.ele = ""; S.fase = ""; S.foto = ""; if (antes === "parado") ir("jarvis"); }
      if (m.estado === "pensando" && antes === "ouvindo") S.fase = "";
      document.documentElement.style.setProperty("--n", 0);
      $("#olhos").className = m.estado === "parado" ? (no() ? "" : "longe") : m.estado; $("#olhos").setAttribute("aria-label", { parado: "Falar com o Jarvis", ouvindo: "Terminei de falar", pensando: "Parar", falando: "Interromper e falar" }[m.estado]);
      $("#mascote").classList.toggle("voz", m.estado !== "parado"); masc.cara(m.estado === "parado" && !no() ? "dormindo" : CARA[m.estado]); $("#parar").hidden = m.estado === "parado"; $("#ver-conv").hidden = $("#olha").hidden = m.estado !== "parado"; agora(); ilha();
    } else if (m.e === "legenda") { if (m.de === "eu") S.eu += m.texto; else S.ele += m.texto; }
    else if (m.e === "fase" && m.modo === "trabalhando") S.fase = m.texto;
    else if (m.e === "resposta") { if (m.ouvi) S.eu = m.ouvi; if (m.texto) S.ele = m.texto; buscarConv(); }
    else if (m.e === "ligando") recado(m.texto);
    else if (m.e === "vazio") recado("Não ouvi nada. Fale depois do bipe.");
    else if (m.e === "erro" || m.e === "mudo") { S.ele = ""; S.eu = ""; recado(m.texto); }
    falou();
  }
  const tocar = () => { toque(); N.mandar("voz", { v: "tocar" }); };
  window.nivel = (n) => document.documentElement.style.setProperty("--n", n);
  const buscarConv = () => no() && N.pedir("conversa").then((r) => { S.conv = r.conversa; }).catch(() => {});
  function conversa() {
    folha(`<h2>Conversa</h2><div class="conv">${S.conv.length ? S.conv.map((m) => `<p class="${m.de === "eu" ? "eu" : ""}">${h(m.texto)}</p>`).join("") : `<p class="leve">Ainda não conversamos por aqui.</p>`}</div>`, { cls: "cheia", ao: (o) => { o.el.scrollTop = o.el.scrollHeight; } });
  }

  // ── PC: imagem ao vivo, controle e números ──
  let relPc;
  const V = { on: false, fonte: "tela" };
  P.pc = () => `<div class="cab"><h1>Seu PC</h1><button class="bt menor" data-pc="bloquear">${ic("cadeado")} Bloquear</button></div>
      <div class="vista" data-vista><img class="vivo-img" alt="" hidden><button class="bt casca" data-vivo="tela">${ic("olho")} Ver ao vivo</button></div>
      <div class="opcoes telas" data-telas hidden></div>
      <div class="bts"><button class="bt casca largo" data-controlar>${ic("mao")} Controlar</button><button class="bt largo" data-vivo="camera">${ic("camera")} Webcam</button></div>
      <div id="pc-n"></div>
      <h2 class="sec">Se algo sair do controle</h2><button class="bt perigo segura" data-parar-tudo><span>Segure para parar todos os trabalhos</span></button>`;
  function numeros() {
    const el = $("#pc-n"), p = S.pc || {}; if (!el || $("input:active", el)) return;
    const med = (n, v) => `<div><b>${v ?? "–"}${v == null ? "" : "%"}</b><span class="mini">${n}</span><div class="enche"><i style="width:${v || 0}%"></i></div></div>`;
    el.innerHTML = `<div class="volume"><button class="redondo" data-pc="mudo" aria-label="Mudo">${ic(p.mudo ? "mudo" : "som")}</button><input type="range" min="0" max="100" value="${p.volume ?? 50}" style="--v:${p.volume ?? 50}" aria-label="Volume do PC" ${p.volume == null ? "disabled" : ""}><output>${p.volume ?? "–"}</output></div><div class="medidas">${med("Processador", p.cpu)}${med("Memória", p.memoria)}${med("Disco", p.disco)}</div>`;
  }
  // mais de um monitor: escolhe qual ver, ou todos juntos; com um só, isto nem aparece
  const T = { lista: [], atual: "" };
  const nomeTela = () => T.atual === "todas" ? "Todas" : T.lista.find((m) => m.id === T.atual)?.nome || "Tela";
  function telas(d) {
    if (d) { T.lista = d.lista || []; T.atual = d.atual || T.lista[0]?.id || ""; }
    const el = $("[data-telas]"), varias = T.lista.length > 1;
    if (el) { el.hidden = !varias; el.innerHTML = varias ? [...T.lista, { id: "todas", nome: "Todas" }].map((m) => `<button class="op ${m.id === T.atual ? "on" : ""}" data-tela="${h(m.id)}">${h(m.nome)}</button>`).join("") : ""; }
    remoto?.telas();
  }
  function trocarTela(id) { if (id === T.atual) return; toque(8); T.atual = id; N.mandar("vivo", { trocar: id }); telas(); }
  const buscarPc = async () => { if (S.aba !== "pc" || !no() || document.hidden || V.on) return; const r = await N.pedir("pc").catch(() => null); if (r) { S.pc = r; numeros(); telas(r.telas); } };
  /** Controlar e webcam pedem a digital; vale 30 minutos. */
  async function liberar() { if (S.livre > Date.now()) return true; if (!no()) { recado("Sem ligação com o PC."); return false; } const r = await tenta(N.pedir("liberar")); if (r) S.livre = Date.now() + r.vale * 1000 - 5000; return !!r; }
  function vista() { const v = $("[data-vista]"); if (!v) return; const im = $("img", v), b = $("button", v); im.hidden = !V.on; b.hidden = false; b.className = V.on ? "aovivo" : "bt casca"; b.dataset.vivo = V.on ? "" : "tela"; b.innerHTML = V.on ? `${V.fonte === "camera" ? "Webcam" : "Tela"} ao vivo. Toque para parar` : `${ic("olho")} Ver ao vivo`; }
  async function vivo(fonte) { if (fonte === "camera" && !await liberar()) return false; if (!no()) { recado("Sem ligação com o PC."); return false; } V.on = true; V.fonte = fonte; V.veio = false; N.mandar("vivo", { on: true, fonte, ...(fonte === "tela" ? { tela: T.atual } : {}) }); vista(); return true; }
  function paraVivo() { if (V.on) N.mandar("vivo", { on: false }); V.on = false; vista(); remoto && remoto.fecha(); }
  function quadro(m) {
    const im = remoto ? remoto.img : $("#p-pc .vivo-img"); if (!V.on || !im) return N.mandar("vivo", { on: false });
    im.onload = () => { if (m.url) URL.revokeObjectURL(m.url); N.mandar("vivo", { ok: m.n }); if (remoto) remoto.medir(); }; im.onerror = () => N.mandar("vivo", { ok: m.n });
    im.src = m.url || "vivo.jpg?" + Date.now();
  }

  let remoto = null;
  const TECLAS = [["esc", "Esc"], ["tab", "Tab"], ["enter", "Enter"], ["backspace", "Apagar"], ["win", "Win"], ["alt+tab", "Alt Tab"], ["ctrl+c", "Copiar"], ["ctrl+v", "Colar"], ["ctrl+z", "Desfazer"], ["left", "←"], ["up", "↑"], ["down", "↓"], ["right", "→"], ["alt+f4", "Fechar janela"]];
  async function controlar() {
    if (!await liberar()) return; const era = V.on; if (!era || V.fonte !== "tela") await vivo("tela");
    const el = document.createElement("div"); el.id = "remoto"; let deitado = true, z = 1, px = 0, py = 0;
    el.innerHTML = `<div class="rm-tela"><img class="vivo-img" alt="Tela do PC"><p>Trazendo a tela do PC…</p></div><form class="rm-escreve" hidden><input placeholder="Digite e toque em mandar" autocapitalize="sentences" aria-label="Texto para o PC"><button class="bt casca menor">Mandar</button></form><div class="rm-barra"><button data-r="sai">${ic("x")} Sair</button><button data-r="tec">${ic("teclado")} Digitar</button><button data-r="tela" hidden></button><button data-r="gira" aria-label="Girar">${ic("gira")}</button>${TECLAS.map(([k, n]) => `<button data-k="${k}">${n}</button>`).join("")}</div>`;
    document.body.appendChild(el); const area = $(".rm-tela", el), img = $("img", el), mao = (g, d = {}) => N.mandar("mao", { g, ...d });
    const medir = () => { if (!img.naturalWidth) return; $("p", area)?.remove(); const w = area.clientWidth, a = area.clientHeight, r = img.naturalWidth / img.naturalHeight, lw = Math.min(w, a * r), lh = lw / r; px = Math.max(-lw * (z - 1) / 2, Math.min(lw * (z - 1) / 2, px)); py = Math.max(-lh * (z - 1) / 2, Math.min(lh * (z - 1) / 2, py)); Object.assign(img.style, { width: lw + "px", height: lh + "px", left: (w - lw) / 2 + "px", top: (a - lh) / 2 + "px", transform: `translate(${px}px, ${py}px) scale(${z})` }); };
    const xy = (e) => { const r = img.getBoundingClientRect(); return { x: +((e.clientX - r.left) / r.width).toFixed(4), y: +((e.clientY - r.top) / r.height).toFixed(4) }; };
    const dd = new Map(); let modo = "", t, ini, ult = 0, cl = null, d0, m0, z0, rola = 0;
    area.onpointerdown = (e) => {
      e.preventDefault(); area.setPointerCapture(e.pointerId); dd.set(e.pointerId, { x: e.clientX, y: e.clientY }); clearTimeout(t);
      if (dd.size === 1) { modo = "toque"; ini = { ...xy(e), cx: e.clientX, cy: e.clientY, px, py }; t = setTimeout(() => { if (modo === "toque") { modo = "segurou"; toque(25); } }, 430); }
      else if (dd.size === 2) { if (modo === "arrasta") mao("cima"); modo = "dois"; const [a, b] = [...dd.values()]; d0 = Math.hypot(a.x - b.x, a.y - b.y); m0 = (a.y + b.y) / 2; z0 = z; rola = 0; }
    };
    area.onpointermove = (e) => {
      if (!dd.has(e.pointerId)) return; dd.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (modo === "dois" && dd.size === 2) { const [a, b] = [...dd.values()], d = Math.hypot(a.x - b.x, a.y - b.y); if (Math.abs(d - d0) > 34 || z !== z0) { z = Math.max(1, Math.min(4, z0 * d / d0)); medir(); } else { const y = (a.y + b.y) / 2, n = Math.trunc((m0 - y) / 26) - rola; if (n) { rola += n; mao("rolar", { v: n }); } } return; }
      const lx = e.clientX - ini.cx, ly = e.clientY - ini.cy; if (["toque", "segurou"].includes(modo) && Math.hypot(lx, ly) < 9) return;
      if (modo === "segurou") { modo = "arrasta"; mao("baixo", { x: ini.x, y: ini.y }); } else if (modo === "toque") { clearTimeout(t); modo = z > 1.02 ? "anda" : "passa"; }
      if (modo === "anda") { px = ini.px + lx; py = ini.py + ly; medir(); } else if (Date.now() - ult > 32) { ult = Date.now(); mao("mover", xy(e)); }
    };
    const solta = (e) => {
      if (!dd.delete(e.pointerId)) return; clearTimeout(t); if (dd.size) return;
      if (modo === "arrasta") { mao("cima", xy(e)); } else if (e.type === "pointerup" && (modo === "toque" || modo === "segurou")) { let p = { x: ini.x, y: ini.y }; if (p.x < 0 || p.x > 1 || p.y < 0 || p.y > 1) return; if (cl && Date.now() - cl.t < 380 && Math.hypot(cl.cx - ini.cx, cl.cy - ini.cy) < 26) p = cl.p; cl = { t: Date.now(), cx: ini.cx, cy: ini.cy, p }; toque(8); mao("clicar", { ...p, ...(modo === "segurou" ? { botao: "dir" } : {}) }); marca(e.clientX, e.clientY); } modo = "";
    };
    const marca = (x, y) => { const i = document.createElement("i"); i.className = "rm-marca"; i.style.left = x + "px"; i.style.top = y + "px"; el.appendChild(i); setTimeout(() => i.remove(), 420); };
    area.onpointerup = solta; area.onpointercancel = solta;
    const cx = $(".rm-escreve", el), ro = new ResizeObserver(medir); ro.observe(area);
    cx.onsubmit = (e) => { e.preventDefault(); const i = $("input", cx); if (i.value) mao("texto", { texto: i.value }); i.value = ""; };
    $(".rm-barra", el).onclick = (e) => { const b = e.target.closest("button"); if (!b) return; toque(8); const D = b.dataset; if (D.k) mao("tecla", { tecla: D.k }); else if (D.r === "sai") remoto.fecha(); else if (D.r === "tela") { const l = [...T.lista.map((m) => m.id), "todas"]; z = 1; px = py = 0; trocarTela(l[(l.indexOf(T.atual) + 1) % l.length]); } else if (D.r === "tec") { cx.hidden = !cx.hidden; if (!cx.hidden) $("input", cx).focus(); } else { deitado = !deitado; N.mandar("girar", { deitado }); } };
    const bTela = $('[data-r="tela"]', el), pinTela = () => { bTela.hidden = T.lista.length < 2; bTela.innerHTML = `${ic("pc")} ${h(nomeTela())}`; };
    remoto = { img, medir, telas: pinTela, fecha() { remoto = null; ro.disconnect(); el.remove(); N.mandar("girar", { deitado: false }); if (era) vista(); else paraVivo(); } };
    N.mandar("girar", { deitado: true }); pinTela(); if (!T.lista.length) buscarTelas();
  }
  const buscarTelas = () => N.pedir("pc").then((r) => telas(r.telas)).catch(() => {});

  // ── Mais ──
  const ACOES = { falar: "Falar com o Jarvis", olhar: "Olhar pela câmera", status: "Contar como está tudo", parar_tudo: "Parar todos os trabalhos" };
  const liga = (k, t, d) => `<button class="item" data-liga="${k}" role="switch" aria-checked="${!!S.aj[k]}"><div><b>${t}</b><small>${d}</small></div><span class="liga ${S.aj[k] ? "on" : ""}"></span></button>`;
  const gestos = () => (S.aj.gestos || "").split(";").filter(Boolean).map((g) => g.split("="));
  const teclas = (s) => `<span class="gesto">${[...s].map((c) => `<i>${c === "-" ? "−" : "+"}</i>`).join("")}</span>`;
  const LIB = [["camera", "Câmera", "Para “olha isso” e para ver a câmera ao vivo no PC"], ["recados", "Ler mensagens", "O que chega no WhatsApp, Instagram e SMS"], ["tela", "Mexer na tela", "Ler, tocar e escrever em outros apps"], ["abrir", "Aparecer sobre outros apps", "Abrir apps, mapa e músicas sem você tocar"],
    ["contatos", "Contatos e ligações", "Ligar e mandar mensagem, sempre com o seu sim"], ["lugar", "Localização", "Onde você está e o caminho de casa"], ["agenda", "Agenda", "Ler e marcar compromissos"], ["fotos", "Fotos e vídeos", "Mandar para o PC a foto, o vídeo ou o print que você pedir"], ["silencio", "Não perturbe", "Silenciar pelo tempo que você pedir"], ["bateria", "Sempre ligado", "O Android não me desliga com a tela apagada"]];
  // o APK que instala direto vem sem as duas que o Android só aceita pelo cabo
  const lib = () => LIB.filter(([k]) => !(S.perm.direto && ["recados", "tela"].includes(k)));
  const faltam = () => lib().filter(([k]) => S.perm[k] === false).length;
  function celular() {
    const f = folha("", { cls: "cheia", fechou: () => { S.cel = null; } });
    S.cel = () => { f.corpo.innerHTML = `<h2>O que eu posso fazer neste celular</h2><p class="sub">Só ajo quando você pede. Ligue o que quiser usar.</p><div style="margin-top:14px">${lib().map(([k, n, d]) => `<button class="item" data-perm="${k}" ${S.perm[k] ? "disabled" : ""}><div><b>${n}</b><small>${d}</small></div><span class="${S.perm[k] ? "ok-lib" : "bt menor casca"}">${S.perm[k] ? ic("certo") : "Ligar"}</span></button>`).join("")}</div>
      ${S.perm.direto || (S.perm.recados && S.perm.tela) ? "" : `<h2 class="sec">Se aparecer “configuração restrita”</h2><p class="leve">O Android trava “Ler mensagens” e “Mexer na tela” em app que não veio da loja. Abra as informações do app, toque nos três pontinhos e em Permitir configurações restritas. Depois volte aqui.</p><div class="bts"><button class="bt" data-perm="info">Abrir informações do app</button></div>`}
      ${S.perm.recados ? `<h2 class="sec">Mensagens</h2>${liga("recados_pc", "Mostrar no PC", "Quando chega mensagem, ela aparece na ilha do PC")}` : ""}`; };
    S.cel(); f.el.onclick = (e) => { const b = e.target.closest("button"); if (b?.dataset.perm) N.mandar("permissao", { qual: b.dataset.perm }); else if (b?.dataset.liga) N.mandar("ajuste", { k: b.dataset.liga, v: !S.aj[b.dataset.liga] }); };
  }
  async function eu() { const f = folha(`<h2>Tudo que eu faço</h2><p class="sub">Conferindo…</p>`, { cls: "cheia" }); const r = await tenta(N.pedir("eu")); if (!r) return f.fecha(); f.corpo.innerHTML = `<h2>Tudo que eu faço</h2><p class="sub">Versão ${h(r.versao)}. É só pedir com as suas palavras.</p>${Partes.eu(r)}`; }
  P.mais = () => `<div class="cab"><h1>Ajustes</h1></div>
    ${S.perm.mic === false ? `<div class="aviso">Sem o microfone eu não ouço você.<br><button class="bt menor" data-perm="mic">Liberar o microfone</button></div>` : ""}
    ${S.perm.avisos === false ? `<div class="aviso">As notificações estão desligadas: você não vai ver quando eu precisar do seu sim.<br><button class="bt menor" data-perm="avisos">Ligar as notificações</button></div>` : ""}
    <button class="item" data-celular><div><b>Este celular</b><small>${faltam() ? `${faltam()} ${faltam() === 1 ? "coisa desligada" : "coisas desligadas"}` : "Tudo ligado"}</small></div>${ic("seta")}</button>
    <button class="item" data-eu><div><b>Tudo que eu faço</b><small>O que pedir, o que falta ligar e o que falhou</small></div>${ic("seta")}</button>
    <button class="item" data-memoria><div><b>Memória</b><small>O que eu sei sobre você, seus projetos e decisões</small></div>${ic("seta")}</button>
    ${S.uso.notas ? `<button class="item" data-notas><div><b>Notas do Obsidian</b><small>Procurar nas suas ${S.uso.notas} notas do Obsidian</small></div>${ic("seta")}</button>` : ""}
    ${S.uso.cofre ? `<button class="item" data-cofre><div><b>Cofre de senhas</b><small>O que eu posso usar sozinho e onde já usei</small></div>${ic("seta")}</button>` : ""}
    <h2 class="sec">Segurança</h2>
    ${liga("tranca", "Pedir a digital para abrir", "Toda vez que o app abre ou volta para a tela")}
    <h2 class="sec">Conversa</h2>
    ${liga("continua", "Conversa contínua", "Depois de responder, volto a ouvir sozinho")}
    ${liga("abre_ouvindo", "Abrir já ouvindo", S.aj.tranca ? "Passou a digital, pode falar" : "Abriu o app, pode falar")}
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

  // ── memória: o que o Jarvis sabe ──
  async function memoria() {
    const f = folha(`<h2>Memória</h2><p class="sub">Para guardar algo novo, é só falar: “lembra que…”.</p><form class="mem-b"><input class="caixa" placeholder="Procurar no que eu sei" aria-label="Procurar na memória" enterkeyhint="search" autocomplete="off"></form><div class="mem-r"><p class="leve">Lendo…</p></div>`, { cls: "cheia" });
    const i = $("input", f.corpo), r = $(".mem-r", f.corpo); let t, vez = 0;
    const busca = async (mais = {}) => {
      const v = ++vez, d = await tenta(N.pedir("memoria", { q: i.value.trim(), ...mais })); if (!d) { if (v === vez) r.innerHTML = `<p class="leve">Sem ligação com o PC.</p>`; return; } if (v !== vez) return;
      r.innerHTML = d.areas.map((a) => [a, d.itens.filter((m) => m.area === a.id)]).filter(([, l]) => l.length).map(([a, l]) => `<h2 class="sec">${h(a.nome)}</h2>${l.map((m) => `<div class="item"><div>${h(m.texto)}</div><button class="fino" data-esquece="${h(m.id)}" aria-label="Esquecer">${ic("x")}</button></div>`).join("")}`).join("") || `<p class="leve">${i.value.trim() ? "Não sei nada com isso." : "Ainda não guardei nada."}</p>`;
    };
    i.oninput = () => { clearTimeout(t); t = setTimeout(busca, 350); }; $("form", f.corpo).onsubmit = (e) => { e.preventDefault(); clearTimeout(t); busca(); i.blur(); };
    f.el.addEventListener("click", (e) => { const b = e.target.closest("[data-esquece]"); if (!b) return; if (b.dataset.certeza) return busca({ apagar: b.dataset.esquece }); b.dataset.certeza = 1; b.textContent = "Esquecer?"; });
    busca();
  }

  // ── as notas dele no Obsidian ──
  function notas() {
    const f = folha(`<h2>Notas do Obsidian</h2><form class="mem-b"><input class="caixa" placeholder="Receita, viagem, ideia…" aria-label="Procurar nas notas" enterkeyhint="search" autocomplete="off"></form><div class="mem-r"><p class="leve">Procure do seu jeito. Por voz é a mesma coisa: “qual meu tempo de cem costas?”.</p></div>`, { cls: "cheia" });
    const i = $("input", f.corpo), r = $(".mem-r", f.corpo); let vez = 0, t, ach = "";
    const limpa = (x) => x.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, a, b) => b || a).replace(/[*`>]/g, "");
    const busca = async () => {
      const q = i.value.trim(), v = ++vez; if (!q) return; if (!no()) return recado("Sem ligação com o PC."); const d = await tenta(N.pedir("notas", { q })); if (!d || v !== vez) return;
      ach = d.achados.length ? d.achados.map((a) => `<button class="item" data-ler="${h(a.rel)}"><div><b>${h(a.nome)}</b><small>${h(limpa(a.texto).replace(/[#|-]{1,}/g, " ").replace(/\s+/g, " ").slice(0, 130))}</small></div></button>`).join("") : `<p class="leve">Não achei nada com isso. Tente outra palavra do assunto.</p>`; r.innerHTML = ach;
    };
    i.oninput = () => { clearTimeout(t); t = setTimeout(busca, 350); }; $("form", f.corpo).onsubmit = (e) => { e.preventDefault(); clearTimeout(t); busca(); i.blur(); };
    f.el.addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return; if ("volta" in b.dataset) { r.innerHTML = ach; return; } if (!b.dataset.ler) return;
      const n = await tenta(N.pedir("notas", { nome: b.dataset.ler })); if (!n) return; vez++;
      r.innerHTML = `<button class="fino" data-volta>Voltar aos resultados</button><h2 class="sec">${h(n.nome)}</h2><div class="mem-t">${limpa(n.texto).split("\n").filter((l) => l.trim() && !/^[\s|:-]+$/.test(l)).map((l) => /^#/.test(l) ? `<b>${h(l.replace(/^#+\s*/, ""))}</b>` : /^\s*\|/.test(l) ? `<p>${l.trim().replace(/^\||\|$/g, "").split("|").map((c) => h(c.trim())).filter(Boolean).join("  ·  ")}</p>` : `<p>${h(l)}</p>`).join("")}</div>`; f.el.scrollTop = 0;
    });
    setTimeout(() => i.focus(), 380);
  }

  // ── parear ──
  function parear(sim) {
    let p = $("#parear"); if (!sim) { p?.remove(); return; } if (p) return;
    p = document.createElement("div"); p.id = "parear";
    p.innerHTML = `<div class="m">${Mascote.svg(S.masc, "feliz")}</div><h1>Vamos ligar este celular ao seu PC</h1><ol><li>No PC, abra o Jarvis e clique em Instalar no celular (ou em Celular).</li><li>Clique no botão com o celular.</li><li>Leia o QR que aparecer.</li></ol>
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
    $("[data-aba=fazer]").classList.toggle("tem", n > 0);
  }
  $("#ilha").onclick = () => { if (S.ped.length) return pedir(true); const p = deles().find(espera); if (p) return verTrabalho(p.id); if (S.lig === "recusado") return parear(true); const a = deles().filter(anda); if (a.length === 1) return verTrabalho(a[0].id); if (a.length) S.seg = "trabalhos"; ir(a.length ? "fazer" : "pc"); };
  function pintarAba() { if (S.aba === "pc" || S.aba === "funcoes" || $("#p-" + S.aba + " input:focus")) return; if (P[S.aba]) { const el = $("#p-" + S.aba), y = el.scrollTop; el.innerHTML = P[S.aba](); el.scrollTop = y; } }
  function pintar() { ilha(); agora(); pintarAba(); }
  function ir(aba) {
    if (!["jarvis", "funcoes", "fazer", "pc", "mais"].includes(aba)) return;
    if (aba !== "pc") { paraVivo(); clearInterval(relPc); }
    const mudou = S.aba !== aba; S.aba = aba; $$(".pagina").forEach((p) => p.hidden = p.id !== "p-" + aba); $$("[data-aba]").forEach((b) => { b.classList.toggle("on", b.dataset.aba === aba); b.setAttribute("aria-current", b.dataset.aba === aba ? "page" : "false"); }); document.body.dataset.aba = aba; pintarAba();
    if (mudou) { pgFn?.sair(); pgFn = null; if (aba === "funcoes") pgFn = Partes.funcoes($("#p-funcoes"), opsFn()); if (aba === "pc") { $("#p-pc").innerHTML = P.pc(); numeros(); telas(); } }
    if (aba === "pc" && mudou) { buscarPc(); clearInterval(relPc); relPc = setInterval(buscarPc, 5000); }
  }
  $("#ajustes").innerHTML = ic("mais"); $("#ajustes").onclick = () => { toque(8); ir(S.aba === "mais" ? "jarvis" : "mais"); };
  [["jarvis", "casa", "Ilha"], ["funcoes", "funcoes", "Funções"], ["fazer", "lista", "Fazer"], ["pc", "pc", "PC"]].forEach(([a, i, n]) => { const b = $(`[data-aba=${a}]`); b.innerHTML = ic(i) + `<span>${n}</span>`; b.onclick = () => { toque(8); ir(a); }; });

  // tocar = fala e ele percebe quando acabou; segurar = rádio, solta e manda
  { const o = $("#olhos"); let t, seg = false;
    o.onpointerdown = (e) => { o.setPointerCapture(e.pointerId); o.classList.add("aperta"); seg = false; t = setTimeout(() => { seg = true; toque(25); N.mandar("voz", { v: "segurar" }); }, 380); };
    const solta = (e) => { o.classList.remove("aperta"); clearTimeout(t); if (seg) N.mandar("voz", { v: "soltar" }); else if (e.type === "pointerup") tocar(); seg = false; };
    o.onpointerup = solta; o.onpointercancel = solta; o.onkeydown = (e) => { if (e.key === "Enter") tocar(); }; }

  $("#paginas").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return; const D = b.dataset;
    if (D.tr) verTrabalho(D.tr); else if ("novo" in D) novo();
    else if (D.filaTirar) N.mandar("fila", { unico: D.filaTirar, tirar: true }); else if (D.filaDeNovo) N.mandar("fila", { unico: D.filaDeNovo });
    else if ("vivo" in D) D.vivo && !(V.on && V.fonte === D.vivo) ? vivo(D.vivo) : paraVivo();
    else if ("controlar" in D) controlar(); else if (D.tela) trocarTela(D.tela);
    else if (D.seg) { S.seg = D.seg; pintarAba(); } else if ("qdo" in D) { S.rasT = $("[data-anota] input").value; S.qdo = D.qdo; document.activeElement?.blur(); pintarAba(); }
    else if (D.fez) { toque(); b.parentNode.classList.toggle("feito"); mudaAfazer({ o: "tarefa", acao: "alternar", id: D.fez }); } else if (D.tiraT) mudaAfazer({ o: "tarefa", acao: "apagar", id: D.tiraT }); else if (D.tiraL) mudaAfazer({ o: "lembrete", acao: "apagar", id: D.tiraL });
    else if ("celular" in D) celular(); else if ("eu" in D) eu();
    else if (D.pc) { toque(); const r = await tenta(N.pedir("pc_acao", { acao: D.pc })); if (r && D.pc === "bloquear") recado("PC bloqueado."); setTimeout(buscarPc, 500); }
    else if (D.liga) N.mandar("ajuste", { k: D.liga, v: !S.aj[D.liga] }); else if ("gesto" in D) editarGesto(D.gesto);
    else if (D.perm) N.mandar("permissao", { qual: D.perm }); else if ("cofre" in D) cofre(); else if ("notas" in D) notas(); else if ("memoria" in D) memoria(); else if ("parear" in D) N.mandar("ler_qr"); else if ("esquecer" in D) N.mandar("esquecer");
  });
  $("#p-fazer").addEventListener("submit", async (e) => {
    e.preventDefault(); const i = $("input", e.target), x = i.value.trim(); if (!x) return i.focus(); const d = new Date();
    if (S.qdo === "20h") { d.setHours(20, 0, 0, 0); if (d < Date.now()) d.setDate(d.getDate() + 1); } else if (S.qdo === "9h") { d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); } else d.setMinutes(d.getMinutes() + (+S.qdo || 0));
    i.blur(); S.rasT = ""; if (await mudaAfazer(S.qdo ? { o: "lembrete", acao: "novo", texto: x, quando: d / 1000 } : { o: "tarefa", acao: "nova", texto: x })) { S.qdo = ""; pintarAba(); }
  });
  $("#p-pc").addEventListener("input", (e) => { if (e.target.type === "range") { e.target.style.setProperty("--v", e.target.value); $("output", e.target.parentNode).textContent = e.target.value; } });
  $("#p-pc").addEventListener("change", (e) => { if (e.target.type === "range") tenta(N.pedir("pc_acao", { acao: "volume", valor: +e.target.value })); });
  { let t; const pc = $("#p-pc");
    pc.addEventListener("pointerdown", (e) => { const b = e.target.closest("[data-parar-tudo]"); if (!b) return; b.classList.add("vai"); t = setTimeout(async () => { b.classList.remove("vai"); toque(60); const r = await tenta(N.pedir("parar_tudo")); if (r) recado(r.parados ? `Parei ${r.parados === 1 ? "1 trabalho" : r.parados + " trabalhos"}.` : "Não tinha nada andando."); }, 900); });
    for (const ev of ["pointerup", "pointercancel", "pointerleave"]) pc.addEventListener(ev, () => { clearTimeout(t); $(".vai", pc)?.classList.remove("vai"); }, true); }

  // ── o que chega ──
  const M = {
    bordas: (m) => { const r = document.documentElement.style; r.setProperty("--cima", m.cima + "px"); r.setProperty("--baixo", Math.max(8, m.baixo) + "px"); r.setProperty("--teclado", m.teclado + "px"); r.setProperty("--esq", (m.esq || 0) + "px"); r.setProperty("--dir", (m.dir || 0) + "px"); document.body.classList.toggle("digitando", m.teclado > 0); },
    ajustes: (m) => { S.aj = m.d; S.pareado = m.d.pareado; parear(!S.pareado); if (S.aba === "mais") pintarAba(); S.cel && S.cel(); },
    permissoes: (m) => { S.perm = m; if (S.aba === "mais") pintarAba(); S.cel && S.cel(); $("#ajustes").classList.toggle("tem", ["mic", "avisos", "camera"].some((k) => m[k] === false)); },
    quadro, foto: (m) => { S.foto = m.url || "foto.jpg?" + Date.now(); falou(); },
    vivo: (m) => { V.on = false; if (m.fim) recado(m.fim); remoto ? remoto.fecha() : vista(); }, trancou: () => { S.livre = 0; if (V.fonte === "camera" || remoto) { paraVivo(); recado("Passou o tempo da digital. Toque de novo para continuar."); } },
    ligacao: (m) => { S.lig = m.estado; if (S.voz === "parado") { $("#olhos").className = no() ? "" : "longe"; masc.cara(no() ? "repouso" : "dormindo"); } falou(); pintar(); if (no() && S.aba === "pc") buscarPc(); },
    retrato: (m) => {
      const d = m.d; S.tr = Object.fromEntries(d.tarefas.map((t) => [t.id, t])); S.ped = m.velho ? [] : [...d.aprovacoes, ...d.envios]; S.perg = m.velho ? [] : d.perguntas; S.conv = d.conversa; S.uso = d.uso || {}; S.nome = d.perfil?.nome || S.nome;
      S.funcoes = d.funcoes || []; S.afazer = d.afazer || []; S.lemb = d.lembretes || []; S.clima = d.clima || {}; S.livre = m.velho ? 0 : Date.now() + (d.liberado || 0) * 1000; pgFn?.ver();
      if (d.mascote?.olhos) { S.masc = d.mascote; document.documentElement.style.setProperty("--acento", d.mascote.olhos); if (d.mascote.corpo) document.documentElement.style.setProperty("--casca", claro(d.mascote.corpo)); masc.config(d.mascote); }
      falou(); pintar(); fecharVelhos(); pedir();
    },
    fila: (m) => { S.fila = m.itens; if (S.aba === "fazer") pintarAba(); },
    mandou: (m) => { if (m.d?.feito) { toque(25); recado(m.d.feito); } else if (m.d?.id) { S.tr[m.d.id] = m.d; if (S.novoFoi) { S.seg = "trabalhos"; ir("fazer"); } recado("O PC já está fazendo."); } S.novoFoi = false; pintar(); },
    voz, aviso: (m) => recado(m.texto),
    ir: (m) => { if (m.aba === "novo") novo(); else if (m.aba === "pedido") pedir(true); else if (m.aba === "trabalho") { S.seg = "trabalhos"; ir("fazer"); verTrabalho(m.tarefa); } else ir(m.aba); },
    compartilhou: (m) => { novo(m.texto); }, anexou: (m) => novo().anexo(m.anexo),
    ev: (m) => {
      const d = m.d;
      if (m.e === "tarefa") { S.tr[d.id] = { ...S.tr[d.id], ...d }; if (!["perguntando", "esperando_resposta", "rodando"].includes(d.estado)) S.perg = S.perg.filter((p) => p.tarefa !== d.id); }
      else if (m.e === "aprovacao") { if (d.tipo === "pergunta") S.perg = [...S.perg.filter((p) => p.tarefa !== d.tarefa), { tarefa: d.tarefa, texto: d.titulo + (d.detalhe ? "\n" + d.detalhe : "") }]; else if (!S.ped.some((p) => p.id === d.id)) S.ped.push(d); }
      else if (m.e === "aprovacao_resolvida") { S.ped = S.ped.filter((p) => p.id !== d.id); if (d.tipo === "pergunta") S.perg = S.perg.filter((p) => p.tarefa !== d.tarefa); }
      else if (m.e === "envios") S.ped = [...S.ped.filter((p) => p.tipo !== "envio"), ...d.lista];
      else if (m.e === "entrega") { if (S.voz === "parado") { masc.cara("conseguiu"); setTimeout(() => S.voz === "parado" && masc.cara(no() ? "repouso" : "dormindo"), 3500); } recado(`Pronto: ${d.titulo}`); }
      else if (m.e === "telas") { telas(d); if (d.mudou === "saiu" && V.on) recado("Um monitor foi desligado. Mostrando " + nomeTela() + "."); return; }
      else if (m.e === "conversa") return buscarConv();
      else if (m.e === "afazer") return mudaAfazer({});
      else if (m.e === "clima") { S.clima = d; falou(); return agora(); }
      else if (m.e === "lembrete") { toque(60); return recado(d.texto || d.titulo); }
      else if (m.e === "funcoes") {
        S.funcoes = d.lista || []; agora(); pgFn?.ver(); S.fn?.ver();
        if (d.nova && d.id) { const f = S.funcoes.find((x) => x.id === d.id); if (S.aba === "jarvis") { $(`.marco[data-f="${d.id}"]`)?.classList.add("nasce"); toque(40); } if (f && S.aba !== "funcoes") recado(`Nasceu a função ${f.nome}. Toque no marco da ilha.`); }
        return;
      }
      if (ativo && (d.id === ativo.id || d.tarefa === ativo.id)) ativo.buscar();
      pintar(); fecharVelhos(); pedir();
    },
  };
  function fecharVelhos() { const f = pilha.pedido; if (f && !f.foi && !S.ped.some((p) => p.id === f.id)) f.fecha(); }     // já responderam no PC
  function claro(c) { const n = parseInt(c.slice(1), 16), l = ((n >> 16) & 255) * .299 + ((n >> 8) & 255) * .587 + (n & 255) * .114; return l > 170 ? c : "#F2F4F7"; }     // mascote escuro não pode apagar os botões
  N.ouvir = (m) => M[m.t] && M[m.t](m);
  jarvis(); ir("jarvis"); ilha(); N.mandar("pronta");
})();
