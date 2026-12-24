/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Ligar o celular: baixa, instala e conecta com um QR só. Usada na página Celular e nas boas-vindas. */
(function () {
  const h = J.esc, ic = J.icone;
  const PASSOS_PAGINA = [["Aponte a câmera do celular para o código", "Abre uma página com o app do Jarvis."], ["Toque em Baixar e instale", "Se o Android perguntar, permita instalar pelo navegador."], ["Volte na página e toque em Conectar", "Pronto: o app abre ligado a este PC."]];
  const PASSOS_APP = [["Abra o app do Jarvis no celular", "Ele se chama Jarvis Ilha."], ["Toque em Ler o QR do PC", ""], ["Aponte para este código", "Ele conecta sozinho."]];

  function montar(el, { aoLigar } = {}) {
    let par = null, venceEm = 0, vista = "", vivo = true, pedindo = false;
    const cel = (corpo) => J.api.post("/api/nucleo/celular", corpo).catch(() => ({}));
    const tela = (id, html) => { if (id !== vista) { vista = id; el.innerHTML = `<div class="lg entrando">${html}</div>`; } };
    const fone = (dentro, cls = "") => `<div class="lg-fone ${cls}"><i></i>${dentro}</div>`;

    function esperando(txt) {
      tela("espera" + txt, `${fone(`<div class="lg-liga"><span></span><span></span><span></span></div>`, "ligando")}
        <div class="lg-txt"><h3>${h(txt)}</h3><p>Estou abrindo um caminho seguro entre este PC e o seu celular. Leva uns segundos.</p></div>`);
    }
    async function ver() {
      if (!vivo) return;
      const n = await J.api.get("/api/nucleo/celular").catch(() => null);
      if (!vivo) return;
      if (!n || (n.erro && !n.tunel)) return esperando("Me ajeitando…");
      const novo = par && (n.aparelhos || []).find((a) => a.id === par.id);
      if (novo) {
        tela("pronto", `${fone(`<div class="lg-ok">${Mascote.svg({}, "conseguiu")}</div>`, "ok")}<div class="lg-txt"><h3>${h(novo.nome || "Celular")} conectado</h3><p>Agora é só falar comigo por lá, até no 4G. O PC precisa estar ligado.</p></div>`);
        vivo = false; clearInterval(rel); return aoLigar && aoLigar(novo);
      }
      if (!n.ligado) return tela("comeco", `${fone(`<div class="lg-m">${Mascote.svg({}, "feliz")}</div>`)}
        <div class="lg-txt"><h3>Fale comigo de qualquer lugar</h3><p>No app você conversa por voz, vê a tela do PC, manda foto e arquivo e me pede trabalho. Só para Android.</p>
        <button class="botao grande" data-lg-liga>${ic("celular")} Instalar no celular</button></div>`);
      if (n.tunel === "erro") return tela("erro" + n.erro, `${fone(`<div class="lg-m">${Mascote.svg({}, "triste")}</div>`)}<div class="lg-txt"><h3>Não consegui ligar</h3><p>${h(n.erro || "Confira a internet.")}</p><button class="botao sec" data-lg-liga>Tentar de novo</button></div>`);
      if (n.tunel !== "no_ar") return esperando(n.tunel === "baixando" ? "Baixando o que falta…" : "Ligando…");
      if ((!par || Date.now() > venceEm) && !pedindo) {
        pedindo = true; const r = await cel({ acao: "parear" }); pedindo = false;
        if (!r.ok || !vivo) return;
        par = r; venceEm = Date.now() + (r.vale - 60) * 1000; vista = "";
      }
      if (par) tela("qr" + par.id, `${fone(`<div class="lg-qr">${par.qr}</div>`, "qr-on")}
        <div class="lg-txt"><ol>${(par.pagina ? PASSOS_PAGINA : PASSOS_APP).map(([a, b]) => `<li><b>${a}</b>${b ? `<span>${b}</span>` : ""}</li>`).join("")}</ol>
        <button class="link" data-lg-copia>Copiar o link</button></div>`);
    }
    el.addEventListener("click", clique);
    async function clique(e) {
      const l = e.target.closest("[data-lg-liga]"), c = e.target.closest("[data-lg-copia]");
      if (l) { esperando("Ligando…"); await cel({ acao: "ligar" }); ver(); }
      if (c && par) { navigator.clipboard?.writeText(par.pagina || par.link); c.textContent = "Copiado. Só abra no seu celular."; }
    }
    const rel = setInterval(ver, 1800); ver();
    return { sair() { vivo = false; clearInterval(rel); el.removeEventListener("click", clique); } };
  }
  window.Ligar = { montar };
})();
