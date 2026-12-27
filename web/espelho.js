/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* A tela do celular ao vivo no PC: o mouse é o dedo, o teclado escreve, a roda rola. E ligar a Depuração sem fio (sem cabo). */
(function () {
  const h = J.esc, ic = J.icone;
  const cel = (corpo) => J.api.post("/api/nucleo/celular", corpo).catch(() => ({ ok: false, erro: "O Jarvis não respondeu." }));
  const TECLA = { Enter: "enter", Backspace: "apagar", Delete: "del", Tab: "tab", ArrowUp: "cima", ArrowDown: "baixo", ArrowLeft: "esquerda", ArrowRight: "direita" };
  let atual = null;

  function abrir() {
    if (atual) return;
    const f = document.createElement("div"); f.className = "espelho"; f.setAttribute("role", "dialog"); f.setAttribute("aria-label", "Tela do celular");
    f.innerHTML = `<textarea class="esp-campo" aria-label="Escrever no celular" autocomplete="off" spellcheck="false"></textarea><div class="esp-meio"><div class="esp-fone"><img alt="Tela do celular ao vivo" draggable="false" hidden><p class="esp-diz">Pedindo ao celular…</p></div></div>
      <div class="esp-lado"><div class="esp-bts">
        <button class="icone-bt" data-t="voltar" title="Voltar (Esc)">${ic("voltar")}</button><button class="icone-bt" data-t="inicio" title="Início">${ic("casa")}</button>
        <button class="icone-bt" data-t="recentes" title="Apps abertos">${ic("copiar")}</button><button class="icone-bt" data-t="notificacoes" title="Notificações">${ic("sino")}</button></div>
        <p class="esp-aviso"></p><button class="botao sec" data-x="fechar">${ic("x")} Fechar</button></div>`;
    document.getElementById("janela").appendChild(f);
    const campo = f.querySelector(".esp-campo"); campo.focus();
    const img = f.querySelector("img"), diz = f.querySelector(".esp-diz"), aviso = f.querySelector(".esp-aviso");
    let est = {}, vivo = true, base = null, letras = "", relLetras = 0, roda = 0, relRoda = 0, ondeRoda = null, fila = Promise.resolve();

    const caixa = f.querySelector(".esp-meio");
    // a imagem fica do tamanho exato da tela dele: assim o clique cai no lugar certo, em pé ou deitado
    const ajeita = () => { const w = img.naturalWidth, a = img.naturalHeight; if (!w) return; const k = Math.min(caixa.clientWidth / w, caixa.clientHeight / a); img.style.width = Math.floor(w * k) + "px"; img.style.height = Math.floor(a * k) + "px"; };
    const mede = new ResizeObserver(ajeita); mede.observe(caixa);
    img.onload = () => { img.hidden = false; ajeita(); };
    img.src = "/api/espelho.mjpg?" + Date.now();
    // um gesto de cada vez, na ordem: a resposta do anterior chega antes de sair o próximo
    const dedo = (d) => { fila = fila.then(() => vivo && cel({ acao: "dedo", d })).then((r) => { if (r && !r.ok) aviso.textContent = r.erro || ""; }); };
    const ponto = (e) => { const r = img.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))]; };

    img.onpointerdown = (e) => { if (e.button === 2) return dedo({ a: "tecla", tecla: "voltar" }); if (e.button) return; e.preventDefault(); campo.focus(); img.setPointerCapture(e.pointerId); base = { t: Date.now(), x: e.clientX, y: e.clientY, ps: [ponto(e)], andou: false }; };
    img.onpointermove = (e) => { if (!base) return; if (Math.hypot(e.clientX - base.x, e.clientY - base.y) > 6) base.andou = true; if (base.andou && base.ps.length < 400) base.ps.push(ponto(e)); };
    img.onpointerup = (e) => {
      const b = base; base = null; if (!b) return; const ms = Date.now() - b.t, [x, y] = b.ps[0];
      if (!b.andou) return dedo({ a: ms > 450 ? "segurar" : "tocar", x, y });
      const p = Math.ceil(b.ps.length / 50), pontos = b.ps.filter((_, i) => i % p === 0); pontos.push(ponto(e));
      dedo({ a: "arrastar", pontos, ms: Math.max(80, Math.min(ms, 1500)) });
    };
    img.onpointercancel = () => { base = null; };
    img.oncontextmenu = (e) => e.preventDefault();
    f.addEventListener("wheel", (e) => {
      e.preventDefault(); if (img.hidden) return; roda += e.deltaY; ondeRoda = ponto(e); clearTimeout(relRoda);
      relRoda = setTimeout(() => { const v = Math.max(-.45, Math.min(.45, roda / 900)), [x] = ondeRoda; roda = 0; if (Math.abs(v) > .02) dedo({ a: "arrastar", pontos: [[x, .5 + v / 2], [x, .5 - v / 2]], ms: 180 }); }, 70);
    }, { passive: false });

    // o teclado cai num campo invisível: assim acento, emoji e Ctrl+V chegam prontos
    const soltarLetras = () => { clearTimeout(relLetras); if (letras) { dedo({ a: "texto", texto: letras.slice(0, 4000) }); letras = ""; } };
    const colher = () => { letras += campo.value; campo.value = ""; clearTimeout(relLetras); relLetras = setTimeout(soltarLetras, 180); };
    campo.addEventListener("input", (e) => { if (!e.isComposing) colher(); });
    campo.addEventListener("compositionend", colher);
    f.addEventListener("keydown", (e) => {
      if (e.isComposing || e.target.closest("button") && ["Enter", " ", "Tab"].includes(e.key)) return;
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); soltarLetras(); return dedo({ a: "tecla", tecla: "voltar" }); }
      if (e.ctrlKey || e.metaKey) return;
      if (TECLA[e.key]) { e.preventDefault(); soltarLetras(); dedo({ a: "tecla", tecla: TECLA[e.key] }); }
    });
    f.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.t) { dedo({ a: "tecla", tecla: b.dataset.t }); campo.focus(); }
      else if (b.dataset.x === "fechar") fechar();
      else if (b.dataset.x === "denovo") { diz.textContent = "Pedindo ao celular…"; cel({ acao: "espelhar" }); }
    });

    async function ver() {
      const r = await J.api.get("/api/nucleo/celular/espelho").catch(() => null); if (!vivo || !r) return; est = r;
      const on = r.estado === "aovivo"; f.classList.toggle("on", on);
      const novo = on ? "" : h(r.motivo || r.erro || "Procurando o celular…") + (["negou", "sem"].includes(r.estado) ? `<button class="botao" data-x="denovo">Pedir de novo</button>` : "");
      if (diz.dataset.era !== novo) { diz.innerHTML = novo; diz.dataset.era = novo; }
      if (!on) img.hidden = true; else if (img.naturalWidth) { img.hidden = false; ajeita(); }
      aviso.textContent = on ? r.recado || r.falta || "" : "";
    }
    const rel = setInterval(ver, 1000); ver();
    function fechar() { if (!vivo) return; vivo = false; clearInterval(rel); mede.disconnect(); img.src = ""; img.removeAttribute("src"); f.remove(); cel({ acao: "espelhar", fechar: true }); atual = null; }
    atual = { fechar };
  }

  // ---------- a câmera dele ao vivo ----------
  function camera(frente) {
    if (atual) atual.fechar();
    const f = document.createElement("div"); f.className = "espelho so-ver"; f.setAttribute("role", "dialog"); f.setAttribute("aria-label", "Câmera do celular ao vivo"); f.tabIndex = -1;
    f.innerHTML = `<div class="esp-meio"><div class="esp-fone"><img alt="Câmera do celular ao vivo" draggable="false" hidden><p class="esp-diz">Abrindo a câmera do celular…</p></div></div>
      <div class="esp-lado"><button class="botao sec" data-c="virar">${ic("camera")} <span>Câmera da frente</span></button><button class="botao sec" data-c="luz" aria-pressed="false">${ic("raio")} Luz</button><button class="botao sec" data-c="foto">${ic("baixar")} Guardar foto</button>
        <p class="esp-aviso" role="status"></p><button class="botao sec" data-c="fechar">${ic("x")} Fechar</button></div>`;
    document.getElementById("janela").appendChild(f); f.focus();
    const img = f.querySelector("img"), diz = f.querySelector(".esp-diz"), aviso = f.querySelector(".esp-aviso"), caixa = f.querySelector(".esp-meio"), bt = (c) => f.querySelector(`[data-c="${c}"]`);
    let est = { frente: !!frente }, vivo = true, ate = 0;
    // em pé ou deitado, a imagem ocupa o máximo que cabe; muda sozinha quando ele vira o celular
    const ajeita = () => { const w = img.naturalWidth, a = img.naturalHeight; if (!w) return; const k = Math.min(caixa.clientWidth / w, caixa.clientHeight / a); img.style.width = Math.floor(w * k) + "px"; img.style.height = Math.floor(a * k) + "px"; };
    const mede = new ResizeObserver(ajeita); mede.observe(caixa); img.onload = ajeita;
    const diga = (t) => { aviso.textContent = t; ate = Date.now() + 5000; };
    const mudar = async (d) => { const r = await cel({ acao: "camera", frente: est.frente, luz: est.luz, ...d }); if (!vivo) return; if (r.ok) pinta(r); else diga(r.erro || "Não deu certo."); };
    function pinta(r) {
      est = r; const on = r.estado === "aovivo"; f.classList.toggle("on", on);
      const novo = on ? "" : h(r.motivo || r.erro || "Procurando o celular…") + (["negou", "sem"].includes(r.estado) ? `<button class="botao" data-c="denovo">Abrir de novo</button>` : "");
      if (diz.dataset.era !== novo) { diz.innerHTML = novo; diz.dataset.era = novo; }
      if (!on) img.hidden = true; else if (img.naturalWidth) { img.hidden = false; ajeita(); }
      bt("virar").querySelector("span").textContent = r.frente ? "Câmera de trás" : "Câmera da frente";
      bt("luz").hidden = !on || !r.tem_luz; bt("luz").classList.toggle("ligada", !!r.luz); bt("luz").setAttribute("aria-pressed", !!r.luz); bt("virar").disabled = bt("foto").disabled = !on;
      if (on && r.parada) aviso.textContent = "A imagem parou. Esperando a internet do celular."; else if (Date.now() > ate) aviso.textContent = "";
    }
    f.onclick = async (e) => {
      const b = e.target.closest("button"); if (!b || b.disabled) return; const c = b.dataset.c;
      if (c === "fechar") fechar(); else if (c === "virar") mudar({ frente: !est.frente, luz: false }); else if (c === "luz") mudar({ luz: !est.luz });
      else if (c === "denovo") mudar({});
      else if (c === "foto") { b.disabled = true; const r = await J.api.post("/api/celular_mao", { acao: "foto", frente: est.frente }).catch(() => ({})); b.disabled = false; if (r.ok) document.dispatchEvent(new Event("foto-nova")); diga(r.ok ? "Foto guardada em Imagens, na pasta Jarvis." : r.erro || "A foto não saiu."); }
    };
    f.onkeydown = (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fechar(); } };
    const ver = async () => { const r = await J.api.get("/api/nucleo/celular/camera").catch(() => null); if (vivo && r) pinta(r); };
    // primeiro diz qual câmera, depois abre a imagem: assim não abre a de trás à toa
    cel({ acao: "camera", frente: !!frente }).then(() => { if (vivo) img.src = "/api/camera.mjpg?" + Date.now(); });
    const rel = setInterval(ver, 500);
    function fechar() { if (!vivo) return; vivo = false; clearInterval(rel); mede.disconnect(); img.src = ""; img.removeAttribute("src"); f.remove(); cel({ acao: "camera", fechar: true }); atual = null; }
    atual = { fechar };
  }

  // ---------- sem cabo ----------
  function semFio(el) {
    let vivo = true, vista = "";
    const mostra = (id, html) => { if (id !== vista) { vista = id; el.innerHTML = html; } };
    async function ver() {
      const r = await cel({ acao: "sem_fio" }); if (!vivo) return;
      if (r.wifi) return mostra("on" + r.wifi.modelo, `<h3 class="tit">Sem cabo</h3><p class="sub">${h(r.wifi.modelo)} ligado pelo Wi-Fi. Posso instalar o app completo e ligar de uma vez as permissões dele: câmera, microfone, contatos, lugar, agenda, mexer na tela, ler mensagens, aparecer sobre outros apps e mostrar a tela no PC sem perguntar toda vez.</p>
        <div class="chips" style="margin-top:12px"><button class="botao" data-sf="instalar">Instalar o app completo e liberar tudo</button><button class="botao sec" data-sf="liberar">Só liberar</button><button class="botao sec" data-sf="desligar">Desligar</button></div><p class="cel-resp" data-sf-diz></p>`);
      const par = r.par || {}; if (par.estado === "esperando") return;
      mostra("off" + par.erro, `<h3 class="tit">Sem cabo</h3><p class="sub">Ligando a “Depuração sem fio” do Android, eu mexo no celular pelo Wi-Fi e instalo o app completo sem cabo nenhum. ${par.erro ? "<b>" + h(par.erro) + ".</b>" : ""}</p>
        <div class="chips" style="margin-top:12px"><button class="botao sec" data-sf="qr">${ic("link")} Ligar sem cabo</button></div>`);
    }
    el.onclick = async (e) => {
      const b = e.target.closest("[data-sf]"); if (!b || b.disabled) return; const o = b.dataset.sf; b.disabled = true;
      if (o === "qr") {
        b.textContent = "Preparando…"; const r = await cel({ acao: "sem_fio", o });
        if (!vivo) return; if (!r.ok) { vista = ""; return mostra("erro", `<p class="sub"><b>${h(r.erro || "Não deu certo")}.</b></p><button class="botao sec" data-sf="qr">Tentar de novo</button>`); }
        return mostra("qr", `<h3 class="tit">Sem cabo</h3><div class="sf"><div class="sf-qr">${r.qr}</div><ol><li>No celular: <b>Configurações, Sobre o telefone, Informações do software</b>. Toque 7 vezes em “Número de compilação”.</li><li>Volte e abra <b>Opções do desenvolvedor</b>. Ligue a <b>Depuração sem fio</b>, no mesmo Wi-Fi do PC.</li><li>Toque no nome “Depuração sem fio” e em <b>Parear com QR code</b>. Aponte para este código.</li></ol></div>
          <form class="linha-campo" style="margin-top:12px"><input class="campo" inputmode="numeric" maxlength="7" placeholder="Ou o código de 6 números" aria-label="Código de pareamento"><button class="botao sec">Parear</button><button type="button" class="botao sec" data-sf="parar">Cancelar</button></form><p class="cel-resp" data-sf-diz></p>`);
      }
      const diz = el.querySelector("[data-sf-diz]"); if (diz) diz.textContent = o === "instalar" ? "Instalando no celular. Leva até um minuto…" : o === "liberar" ? "Liberando…" : "";
      const r = await cel({ acao: "sem_fio", o }); if (!vivo) return;
      if (["instalar", "liberar"].includes(o)) { b.disabled = false; if (diz) diz.textContent = r.ok ? "Pronto: " + r.feito.join(", ") + "." : (r.erro || "Não deu certo") + "."; return; }
      vista = ""; ver();
    };
    el.onsubmit = async (e) => {
      e.preventDefault(); const diz = el.querySelector("[data-sf-diz]"); diz.textContent = "Pareando…";
      const r = await cel({ acao: "sem_fio", o: "codigo", codigo: e.target.querySelector("input").value }); if (!vivo) return;
      if (r.ok) { vista = ""; ver(); } else diz.textContent = (r.erro || "Não deu certo") + ".";
    };
    const rel = setInterval(ver, 2500); ver();
    return { sair() { vivo = false; clearInterval(rel); if (vista === "qr") cel({ acao: "sem_fio", o: "parar" }); } };
  }
  window.Espelho = { abrir, camera, semFio, fechar: () => atual && atual.fechar(), aberto: () => !!atual };
})();
