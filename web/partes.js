/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Peças iguais no PC e no celular: página de uma função, lista de funções e "Tudo que eu faço". Quem usa diz como pedir ao PC. */
(function () {
  const h = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const I = {
    alvo: '<circle cx="12" cy="12" r="8.500"/><circle cx="12" cy="12" r="4"/><path d="M12 12h.01"/>', aviao: '<path d="M21 3 3 10.500l6.500 3L12.500 21z"/><path d="m9.500 13.500 5-5"/>',
    balanca: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M8 9.500a5.500 5.500 0 0 1 8 0l-2.500 2.500h-3z"/>', bike: '<circle cx="6" cy="16" r="3.700"/><circle cx="18" cy="16" r="3.700"/><path d="M6 16 9.500 9H15l3 7M9.500 9l3 7H6M15 9l-1-3h2.500M8 6.500h3"/>',
    bola: '<circle cx="12" cy="12" r="8.500"/><path d="m12 8 3.700 2.700-1.400 4.300H9.700l-1.400-4.300zM12 8V3.500M15.700 10.700l4.300-1.400M14.300 15l2.700 3.700M9.700 15 7 18.700M8.300 10.700 4 9.300"/>', calendario: '<rect x="3.500" y="5" width="17" height="15.500" rx="3"/><path d="M3.500 10h17M8 3v4M16 3v4"/>',
    camera: '<path d="M4 8h3.500L9 5.500h6L16.500 8H20a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.200" r="3.400"/>', carro: '<path d="M3.500 16v-3.500l2-5A2 2 0 0 1 7.400 6h9.200a2 2 0 0 1 1.900 1.500l2 5V16a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1zM4 12h16M6 17v2M18 17v2M7 14.500h.01M17 14.500h.01"/>',
    cartas: '<rect x="4" y="5" width="10" height="14" rx="2" transform="rotate(-9 9 12)"/><path d="m14.500 6 3.700.6a2 2 0 0 1 1.700 2.300l-1.500 9a2 2 0 0 1-2.300 1.700l-2-.3"/>', casa: '<path d="M4 11 12 4l8 7v8.500a1 1 0 0 1-1 1h-4.500V15h-5v5.500H5a1 1 0 0 1-1-1z"/>',
    chip: '<rect x="6.500" y="6.500" width="11" height="11" rx="2.500"/><path d="M10 3v3.500M14 3v3.500M10 17.500V21M14 17.500V21M3 10h3.500M3 14h3.500M17.500 10H21M17.500 14H21"/>', codigo: '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M13.500 5l-3 14"/>',
    cofre: '<path d="M4 10.500c0-3 3.500-4.500 8-4.500 5 0 8 2.700 8 6 0 2-1 3.600-2.500 4.700V20h-3v-1.700a14 14 0 0 1-5 0V20h-3v-3.200C5 15.500 4 14 4 12.500H2.500M9 9h4M16.500 11h.01"/>', conversa: '<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
    coracao: '<path d="M12 20C5 15 3 11.500 3 8.700A4.700 4.700 0 0 1 12 7a4.700 4.700 0 0 1 9 1.700c0 2.800-2 6.300-9 11.300z"/>', correr: '<circle cx="15" cy="4.500" r="1.900"/><path d="m5 12 3.500-4 4.500 1-2.500 5 3.500 2.500V21M13 9l2.500 3H19M10 15l-2 3.500H4"/>',
    escudo: '<path d="M12 3.500 19.500 6v6c0 4.500-3 7.500-7.500 9-4.500-1.500-7.500-4.500-7.500-9V6z"/>', estrela: '<path d="m12 3.500 2.600 5.400 5.900.8-4.300 4.100 1 5.900-5.200-2.800-5.200 2.800 1-5.900-4.300-4.100 5.900-.8z"/>',
    ferramenta: '<path d="M14.500 6.500a4.500 4.500 0 0 1 5.700-1.800l-2.900 2.900 1.600 1.600 2.600-2.600a4.500 4.500 0 0 1-6 5.400l-7 7a2 2 0 0 1-3-3l7-7a4.500 4.500 0 0 1 2-2.500z"/>', foguete: '<path d="M12 15.500 8.500 12C10 6.500 14 3.500 20.500 3.500 20.500 10 17.500 14 12 15.500zM8.500 12 5 11.500 7.500 8h4M12 15.500l.5 3.500 3.500-2.500v-4M5 19l2.500-2.500"/><path d="M15.500 8.500h.01"/>',
    folha: '<path d="M5 19C4 10 9 4.500 20 4.500 20 15 14.500 20 6 18.500M4.500 20.500C7 15 10.500 12 15 10"/>', garfo: '<path d="M7 3.500V9M4.500 3.500V7A2.500 2.500 0 0 0 7 9.500 2.500 2.500 0 0 0 9.500 7V3.500M7 9.500v11M17.500 20.500V14h-3c0-6 1-9.500 3-10.500z"/>',
    gota: '<path d="M12 3.500s6.500 6.700 6.500 11a6.500 6.500 0 0 1-13 0c0-4.300 6.500-11 6.500-11z"/>', janela: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M12 4v16M4 12h16"/>', jogo: '<path d="M7.500 7.500h9a5 5 0 0 1 4.800 6l-.7 3a2.300 2.300 0 0 1-4 .9L15 15.500H9l-1.600 1.900a2.300 2.300 0 0 1-4-.9l-.7-3a5 5 0 0 1 4.800-6zM8.500 10v3M7 11.500h3M15.500 10.500h.01M17 13h.01"/>',
    lapis: '<path d="M4.500 19.500 5.500 15 16 4.500l3.500 3.500L9 18.500zM13.500 7l3.500 3.500"/>', livro: '<path d="M12 6.500C10 5 7 4.500 3.500 4.500v14c3.500 0 6.500.5 8.500 2 2-1.500 5-2 8.500-2v-14C17 4.500 14 5 12 6.500zM12 6.500v14"/>', lua: '<path d="M20 14.500A8.300 8.300 0 0 1 9.500 4 8.300 8.300 0 1 0 20 14.500z"/>',
    moeda: '<circle cx="12" cy="12" r="8.500"/><path d="M14.700 9.200c-.6-.9-1.500-1.200-2.700-1.200-1.500 0-2.700.7-2.700 2s1.200 1.700 2.700 2 2.700.7 2.700 2-1.200 2-2.700 2c-1.300 0-2.200-.4-2.800-1.300M12 6.500V8M12 16v1.500"/>', nota: '<path d="M9 18V5.500l11-2V16"/><circle cx="6.500" cy="18" r="2.500"/><circle cx="17.500" cy="16" r="2.500"/>',
    onda: '<path d="M2.500 9c2.400 0 2.400 2 4.800 2s2.400-2 4.700-2 2.400 2 4.700 2 2.400-2 4.800-2M2.500 15c2.400 0 2.400 2 4.800 2s2.400-2 4.700-2 2.400 2 4.700 2 2.400-2 4.800-2"/>', pata: '<circle cx="6" cy="11" r="1.700"/><circle cx="9.700" cy="6.500" r="1.800"/><circle cx="14.300" cy="6.500" r="1.800"/><circle cx="18" cy="11" r="1.700"/><path d="M12 11.500c2.500 0 5 3 5 5.200 0 1.800-1.400 2.600-2.800 2.300a10 10 0 0 0-4.400 0C8.400 19.300 7 18.500 7 16.700c0-2.200 2.500-5.200 5-5.200z"/>',
    peso: '<path d="M7 7v10M17 7v10M4 9.500v5M20 9.500v5M7 12h10"/>', pessoa: '<circle cx="12" cy="8" r="4"/><path d="M4.500 20.500c.6-4 3.600-6 7.500-6s6.900 2 7.500 6"/>', pincel: '<path d="M19.500 4.500c-5 2-8.500 5.500-10 9l2 2c3.500-1.500 7-5 8-11zM9 14c-2.500 0-3.500 1.700-3.500 3.500S4 20 4 20c3.500 1 7 0 7-3.500"/>',
    pino: '<path d="M12 21s7-6.200 7-11.500a7 7 0 0 0-14 0C5 14.800 12 21 12 21z"/><circle cx="12" cy="9.500" r="2.500"/>', raio: '<path d="M13.500 3 5 13.500h6L10 21l8.500-10.500h-6z"/>', relogio: '<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5.500l3.500 2"/>', sacola: '<path d="M5.500 8h13l1 12.500h-15zM8.500 10.500V7a3.500 3.500 0 0 1 7 0v3.500"/>',
    sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400"/>', video: '<rect x="2.500" y="6" width="13" height="12" rx="3"/><path d="m15.500 10.500 6-3v9l-6-3"/>',
    x: '<path d="m7 7 10 10M17 7 7 17"/>', certo: '<path d="m5 12.500 4.500 4.500L19 7.500"/>', seta: '<path d="m9 5 7 7-7 7"/>',
  };
  const ic = (n) => `<svg class="ic2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.900" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n] || I.estrela}</svg>`;
  const escuro = (c) => { const n = parseInt(c.slice(1), 16); return ((n >> 16) & 255) * .299 + ((n >> 8) & 255) * .587 + (n & 255) * .114 > 128 ? "#0B0C0F" : "#fff"; };
  const cor = (f) => `--fc:${h(f.cor)};--fs:${escuro(f.cor)}`;
  const DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
  const quando = (ts) => { const d = new Date(ts * 1000), hj = new Date(), on = new Date(hj - 864e5), hm = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }); return d.toDateString() === hj.toDateString() ? "hoje, " + hm : d.toDateString() === on.toDateString() ? "ontem, " + hm : d.toLocaleDateString("pt-BR", { day: "numeric", month: "short" }).replace(".", "") + ", " + hm; };

  function campo(c) {
    const r = `<div class="fn-campo" data-c="${h(c.id)}" data-t="${c.tipo}"><span>${h(c.nome)}</span>`;
    if (c.tipo === "opcao") return r + `<div class="fn-ops">${c.opcoes.map((o) => `<button type="button" data-o="${h(o)}">${h(o)}</button>`).join("")}</div></div>`;
    if (c.tipo === "nota") return r + `<div class="fn-ops">${[1, 2, 3, 4, 5].map((n) => `<button type="button" data-o="${n}">${n}</button>`).join("")}</div></div>`;
    if (c.tipo === "sim") return r + `<div class="fn-ops"><button type="button" data-o="sim">Sim</button><button type="button" data-o="nao">Não</button></div></div>`;
    return r + `<label class="fn-cx"><input ${c.tipo === "numero" ? 'inputmode="decimal"' : ""} aria-label="${h(c.nome)}" autocomplete="off">${c.unidade ? `<em>${h(c.unidade)}</em>` : ""}</label></div>`;
  }
  // na ordem em que a função foi pensada; números seguidos ficam lado a lado
  const campos = (cs) => cs.map((c, i) => (c.tipo === "numero" && cs[i - 1]?.tipo !== "numero" ? `<div class="fn-nums">` : "") + campo(c) + (c.tipo === "numero" && cs[i + 1]?.tipo !== "numero" ? "</div>" : "")).join("");
  function htmlFuncao(f) {
    const g = f.grafico, mx = g ? Math.max(...g.barras.map((b) => b.v), .001) : 1;
    return `<div class="pt fn" style="${cor(f)}"><div class="fn-topo"><span class="bola">${ic(f.icone)}</span><div><h1>${h(f.nome)}</h1>${f.descricao ? `<p class="fraco">${h(f.descricao)}</p>` : ""}</div>${f.data ? `<div class="fn-data"><b>${f.data.dias < 0 ? "Foi" : f.data.dias === 0 ? "Hoje" : f.data.dias}</b><span class="fraco">${f.data.dias > 0 ? (f.data.dias === 1 ? "dia para " : "dias para ") : ""}${h(f.data.nome)}</span></div>` : ""}</div>
      ${f.metas.length ? `<div class="fn-metas">${f.metas.map((m) => `<div class="fn-meta" style="--p:${m.pct}"><div><b>${h(m.nome)}</b><span class="fraco">${h(m.texto)}</span></div><u><i></i></u></div>`).join("")}</div>` : ""}
      <form class="fn-form">${campos(f.campos)}<button class="forte">Anotar</button></form>
      ${f.botoes?.length ? `<div class="fn-bts">${f.botoes.map((b, i) => `<button class="calmo" data-bt="${i}">${h(b.nome)}</button>`).join("")}</div>` : ""}<div data-resp></div>
      ${g ? `<h2>${h(g.nome)}</h2><div class="fn-graf">${g.barras.map((b, i) => `<div class="${i === 7 ? "hoje" : ""}">${b.v ? `<b>${h(b.t)}</b>` : ""}<i style="--v:${(b.v / mx).toFixed(3)}"></i>${i === 7 ? "agora" : h(b.r)}</div>`).join("")}</div>` : ""}
      ${f.plano.length ? `<h2>Plano da semana</h2>${f.plano.slice().sort((a, b) => a.dia - b.dia).map((p) => `<div class="fn-lin ${p.hoje ? "hoje" : ""}"><div><b>${p.hoje ? "Hoje" : DIAS[p.dia]}</b><small>${h(p.texto)}</small></div></div>`).join("")}` : ""}
      ${f.lista?.length ? `<h2>Lista</h2>${f.lista.map((l, i) => `<div class="fn-lin ${l.feito ? "feito" : ""}"><button class="marca" data-marca="${i}" aria-label="Marcar">${ic("certo")}</button><div>${h(l.texto)}</div></div>`).join("")}<form class="fn-fala" data-fala="marcar" style="margin-top:12px"><label class="fn-cx"><input placeholder="Mais um item" aria-label="Mais um item"></label><button class="calmo">Pôr</button></form>` : ""}
      ${f.lembretes?.length ? `<h2>Eu aviso</h2>${f.lembretes.map((l) => `<div class="fn-lin"><div><b>${h(l.hora)}</b><small>${h(l.texto)}${l.dias.length < 7 ? ", " + l.dias.map((d) => DIAS[d].slice(0, 3).toLowerCase()).join(", ") : ""}</small></div></div>`).join("")}` : ""}
      ${f.registros.length ? `<h2>O que você anotou</h2>${f.registros.map((r) => `<div class="fn-lin"><div>${h(r.texto)}<small>${h([quando(r.t), ...r.contas.map((c) => c.nome.toLowerCase() + " " + c.texto)].join(", "))}</small></div><button data-apaga="${h(r.id)}" aria-label="Apagar">${ic("x")}</button></div>`).join("")}` : ""}
      <h2>Falar com esta função</h2><form class="fn-fala" data-fala="perguntar"><label class="fn-cx"><input placeholder="Como estou indo?" aria-label="Pergunta"></label><button class="calmo">Perguntar</button></form><div data-resp2></div>
      <form class="fn-fala" data-fala="mudar" style="margin-top:12px"><label class="fn-cx"><input placeholder="Coloca frequência cardíaca" aria-label="O que mudar"></label><button class="calmo">Mudar</button></form>
      <div class="fn-bts">${f.versoes ? `<button class="calmo" data-volta>Voltar como era antes da mudança</button>` : ""}<button class="calmo" data-tira>Tirar esta função</button></div></div>`;
  }
  /** ops: pedir(dados) devolve a resposta ou dá erro; aviso(texto); saiu(); confirmar(titulo, texto, botao) -> Promise<bool> */
  function funcao(el, id, ops) {
    let f = null, vivo = true;
    const ver = async (forca) => {
      const r = await ops.pedir({ acao: "ver", id }); if (!vivo || !el.isConnected) return;
      const mexendo = !forca && el.contains(document.activeElement) && document.activeElement.value;
      if (mexendo || (!forca && el.querySelector(".fn-ops .on"))) return;       // não apaga o que está preenchendo
      const resp = el.querySelector("[data-resp]")?.innerHTML || "", r2 = el.querySelector("[data-resp2]")?.innerHTML || "", y = el.scrollTop;
      f = r.funcao; el.innerHTML = htmlFuncao(f); el.querySelector("[data-resp]").innerHTML = resp; el.querySelector("[data-resp2]").innerHTML = r2; el.scrollTop = y;
    };
    const faz = async (b, d, fim) => { const era = b && b.textContent; if (b) { b.disabled = true; if (["perguntar", "mudar", "botao"].includes(d.acao)) b.textContent = "Pensando…"; } try { const r = await ops.pedir({ id, ...d }); await fim?.(r); return r; } catch (e) { ops.aviso(e.message); } finally { if (b && b.isConnected) { b.disabled = false; b.textContent = era; } } };
    const mostra = (q, t) => { const x = el.querySelector(q); if (x) x.innerHTML = t ? `<p class="fn-resp">${h(t)}</p>` : ""; };
    const clique = async (e) => {
      const b = e.target.closest("button"); if (!b || !f) return; const D = b.dataset;
      if (D.o) { const on = b.classList.contains("on"); b.parentNode.querySelectorAll(".on").forEach((x) => x.classList.remove("on")); b.classList.toggle("on", !on); }
      else if (D.bt) faz(b, { acao: "botao", i: +D.bt }, (r) => mostra("[data-resp]", r.texto));
      else if (D.marca) faz(null, { acao: "marcar", i: +D.marca }, () => ver(true));
      else if (D.apaga) faz(b, { acao: "apagar", registro: D.apaga }, () => ver(true));
      else if ("volta" in D) faz(b, { acao: "voltar" }, async (r) => { await ver(true); ops.aviso(r.texto); });
      else if ("tira" in D && await ops.confirmar(`Tirar ${f.nome}?`, "O que você anotou fica guardado. Se criar de novo, volta.", "Tirar")) faz(b, { acao: "tirar" }, () => ops.saiu());
    };
    const manda = (e) => {
      e.preventDefault(); const fm = e.target, b = fm.querySelector("button.forte, button.calmo");
      if (fm.dataset.fala) {
        const i = fm.querySelector("input"), t = i.value.trim(), a = fm.dataset.fala; if (!t) return i.focus();
        return faz(b, { acao: a, texto: t }, async (r) => { i.value = ""; i.blur(); if (a === "perguntar") mostra("[data-resp2]", r.texto); else { await ver(true); if (a === "mudar") ops.aviso("Mudei."); } });
      }
      const v = {}; fm.querySelectorAll("[data-c]").forEach((c) => { const x = c.querySelector("input"), y = c.querySelector(".on"); const s = x ? x.value.trim() : y ? y.dataset.o : ""; if (s) v[c.dataset.c] = s; });
      if (!Object.keys(v).length) return ops.aviso("Preencha pelo menos um campo.");
      faz(b, { acao: "registrar", valores: v }, async () => { document.activeElement?.blur(); await ver(true); ops.aviso("Anotado."); });
    };
    el.addEventListener("click", clique); el.addEventListener("submit", manda);
    ver(true).catch((e) => ops.aviso(e.message));
    return { ver: () => ver(false).catch(() => {}), sair() { vivo = false; el.removeEventListener("click", clique); el.removeEventListener("submit", manda); } };
  }

  /** Lista das que ele tem e as que dá para criar com um toque. */
  function funcoes(el, ops) {
    let lista = ops.lista() || [], ms = null, ocup = false;
    const pintar = () => {
      const t = el.querySelector(".fs-cria input")?.value || "", gs = {}; (ms || []).forEach((m) => (gs[m.grupo] ||= []).push(m));
      el.innerHTML = `<div class="pt"><form class="fs-cria"><b>Conte o que você começou</b><p>Eu monto uma parte só disso, com metas, contas e botões.</p><div class="fn-fala"><label class="fn-cx"><input placeholder="Comecei a treinar triatlo" value="${h(t)}" aria-label="O que você começou"></label><button class="forte" ${ocup ? "disabled" : ""}>${ocup ? "Criando…" : "Criar"}</button></div></form>
        ${lista.map((f) => `<button class="fs-l" data-f="${h(f.id)}" style="${cor(f)}"><span class="bola">${ic(f.icone)}</span><div><b>${h(f.nome)}</b><small>${h(f.ultimo ? `${f.ultimo.texto}, ${quando(f.ultimo.t)}` : "Nada anotado ainda")}</small></div>${f.meta ? `<strong>${f.meta.pct}%</strong>` : ""}</button>`).join("")}
        ${Object.entries(gs).map(([g, l]) => `<h2>${h(g)}</h2><div class="fs-ms">${l.map((m) => `<button data-m="${h(m.nome)}" style="--fc:${h(m.cor)}" ${ocup ? "disabled" : ""}>${ic(m.icone)}${h(m.nome)}</button>`).join("")}</div>`).join("")}</div>`;
    };
    const cria = async (t) => { if (!t || ocup) return; ocup = true; pintar(); try { const r = await ops.pedir({ acao: "criar", texto: t }); ocup = false; const i = el.querySelector(".fs-cria input"); if (i) i.value = ""; ops.abrir(r.id); } catch (e) { ocup = false; pintar(); ops.aviso(e.message); } };
    const modelos = () => ops.pedir({ acao: "modelos" }).then((r) => { ms = r.modelos; if (el.isConnected) pintar(); }).catch(() => {});
    const cl = (e) => { const b = e.target.closest("button"); if (b?.dataset.f) ops.abrir(b.dataset.f); else if (b?.dataset.m) cria(b.dataset.m); };
    const sb = (e) => { e.preventDefault(); cria(el.querySelector(".fs-cria input").value.trim()); };
    el.addEventListener("click", cl); el.addEventListener("submit", sb); pintar(); modelos();
    return { ver() { lista = ops.lista() || []; if (!ocup && !el.contains(document.activeElement)) pintar(); modelos(); }, sair() { el.removeEventListener("click", cl); el.removeEventListener("submit", sb); } };
  }

  function eu(r) {
    let g = "";
    return `<div class="pt">${r.falhas.length ? `<h2>O que falhou há pouco</h2><ul class="eu-l">${r.falhas.map((f) => `<li>${h(f)}</li>`).join("")}</ul>` : ""}
      ${r.capacidades.map((c) => `${c.grupo !== g ? `<h2>${h(g = c.grupo)}</h2>` : ""}<div class="eu-c"><b>${h(c.nome)}</b><p>${h(c.faz)}</p>${c.falta.length ? `<p class="falta">Agora não dá: ${h(c.falta[0])}</p>` : c.exemplo ? `<q>${h(c.exemplo)}</q>` : ""}</div>`).join("")}
      <h2>O que eu nunca faço</h2><ul class="eu-l">${r.nunca.map((x) => `<li>${h(x)}</li>`).join("")}</ul><h2>Meus limites</h2><ul class="eu-l">${r.limites.map((x) => `<li>${h(x)}</li>`).join("")}</ul></div>`;
  }
  window.Partes = { icone: ic, funcao, funcoes, eu, ICONES: Object.keys(I) };
})();
