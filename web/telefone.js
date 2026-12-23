/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Entra na página do WhatsApp Web que o Jarvis abre escondida (ligacoes.py) e faz três coisas:
   1. no lugar do microfone do PC, entrega a voz do Jarvis (o microfone de verdade nunca é tocado);
   2. escuta o som da outra pessoa e manda para o Jarvis;
   3. conta o que está acontecendo: precisa de QR, está tocando, atendeu, acabou. */
(() => {
  if (window.__jv || window.top !== window || !navigator.mediaDevices) return;
  const jv = window.__jv = { ouvindo: false };
  const b64 = (u8) => { let s = ""; for (let i = 0; i < u8.length; i += 8192) s += String.fromCharCode.apply(null, u8.subarray(i, i + 8192)); return btoa(s); };

  // ---------- 1. a voz do Jarvis vira o microfone ----------
  let boca = null;
  function abrirBoca() {
    if (boca && boca.ctx.state !== "closed") return boca;
    const ctx = new AudioContext({ sampleRate: 24000 }), saida = ctx.createMediaStreamDestination(), chao = ctx.createConstantSource();
    chao.offset.value = 0; chao.connect(saida); chao.start();      // mantém o "microfone" vivo quando ele está calado
    boca = { ctx, saida, fim: 0, nos: new Set() };
    return boca;
  }
  jv.tocar = (dado) => {
    const b = abrirBoca(), cru = Uint8Array.from(atob(dado), (c) => c.charCodeAt(0)), n = new Int16Array(cru.buffer, 0, cru.length >> 1);
    if (b.ctx.state === "suspended") b.ctx.resume();
    const som = b.ctx.createBuffer(1, n.length, 24000), f = som.getChannelData(0);
    for (let i = 0; i < n.length; i++) f[i] = n[i] / 32768;
    const no = b.ctx.createBufferSource(); no.buffer = som; no.connect(b.saida);
    const em = Math.max(b.ctx.currentTime + .04, b.fim);
    no.start(em); b.fim = em + som.duration; b.nos.add(no); no.onended = () => b.nos.delete(no);
  };
  jv.calar = () => { if (!boca) return; boca.nos.forEach((n) => { try { n.stop(); } catch (_) {} }); boca.nos.clear(); boca.fim = 0; };
  jv.resta = () => boca ? Math.max(0, boca.fim - boca.ctx.currentTime) : 0;

  const md = navigator.mediaDevices, listar = md.enumerateDevices.bind(md);
  md.getUserMedia = async (c) => {
    if (!c || !c.audio) throw new DOMException("sem câmera", "NotFoundError");      // a câmera nunca abre
    return new MediaStream(abrirBoca().saida.stream.getAudioTracks().map((t) => t.clone()));
  };
  md.enumerateDevices = async () => [{ deviceId: "default", kind: "audioinput", label: "Jarvis", groupId: "jarvis", toJSON() { return this; } },
    ...(await listar()).filter((d) => d.kind === "audiooutput")];

  // ---------- 2. o som da outra pessoa ----------
  const ligar = AudioNode.prototype.connect, fontes = new WeakSet();
  let dona = null;
  function escutar(no) {
    if (fontes.has(no)) return; fontes.add(no);
    const ctx = no.context, taxa = ctx.sampleRate, ouvido = ctx.createScriptProcessor(2048, 1, 1), mudo = ctx.createGain();
    mudo.gain.value = 0;
    ouvido.onaudioprocess = (e) => {
      if (!jv.ouvindo) return;
      const x = e.inputBuffer.getChannelData(0);
      let pico = 0; for (let i = 0; i < x.length; i += 8) pico = Math.max(pico, Math.abs(x[i]));
      if (pico > .003) dona = no; else if (dona !== no) return;       // só uma fonte por vez: a que tem voz
      const passo = taxa / 16000, n = Math.floor(x.length / passo), out = new Int16Array(n);
      for (let i = 0; i < n; i++) {
        const a = Math.floor(i * passo), b = Math.max(a + 1, Math.floor((i + 1) * passo));
        let s = 0; for (let k = a; k < b; k++) s += x[k];
        out[i] = Math.max(-1, Math.min(1, s / (b - a))) * 32767;
      }
      window.__jvSom(b64(new Uint8Array(out.buffer)));
    };
    ligar.call(no, ouvido); ligar.call(ouvido, mudo); ligar.call(mudo, ctx.destination);
  }
  AudioNode.prototype.connect = function (alvo, ...r) {
    const volta = ligar.call(this, alvo, ...r);
    if (alvo instanceof AudioDestinationNode && !(boca && this.context === boca.ctx)) try { escutar(this); } catch (_) {}
    return volta;
  };
  let ouvidoCtx = null;
  const fluxo = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "srcObject");
  Object.defineProperty(HTMLMediaElement.prototype, "srcObject", {
    configurable: true, enumerable: true, get: fluxo.get,
    set(v) {
      fluxo.set.call(this, v);
      try {
        if (v instanceof MediaStream && v.getAudioTracks().length) {
          ouvidoCtx = ouvidoCtx || new AudioContext({ sampleRate: 16000 });
          if (ouvidoCtx.state === "suspended") ouvidoCtx.resume();
          escutar(ouvidoCtx.createMediaStreamSource(v));
        }
      } catch (_) {}
    },
  });

  // a janelinha separada da ligação atrapalharia achar os botões: fica tudo na mesma página
  try { delete window.documentPictureInPicture; } catch (_) {}
  const abrir = window.open.bind(window);
  window.open = (u, ...r) => (!u || u === "about:blank" ? null : abrir(u, ...r));

  // ---------- 3. o que está acontecendo ----------
  const pega = (n) => { try { return window.require(n); } catch (_) { return null; } };
  const nomeDe = (c) => (c && (c.name || c.verifiedName || c.pushname || c.displayName)) || "";
  const numeroDe = (c) => { const p = c && (c.phoneNumber || c.id); return p && p.server !== "lid" ? p.user || "" : ""; };
  const contatos = () => { const m = pega("WAWebContactCollection"), col = m && (m.ContactCollection || m); return col && col.getModelsArray ? col.getModelsArray() : []; };
  const contato = (jid) => contatos().find((c) => String(c.id) === String(jid) || (c.phoneNumber && String(c.phoneNumber) === String(jid)));
  jv.qr = () => [...document.querySelectorAll("canvas")].find((c) => c.width > 100 && /qr/i.test(c.getAttribute("aria-label") || "")) || null;
  jv.botao = (rx) => {
    const r = new RegExp(rx, "i");
    return [...document.querySelectorAll('button,[role="button"],[role="menuitem"]')].reverse().find((b) => {
      const n = (b.getAttribute("aria-label") || b.getAttribute("title") || b.innerText || "").trim();
      return r.test(n) && !b.disabled && b.getAttribute("aria-disabled") !== "true" && b.getClientRects().length;
    }) || null;
  };
  jv.ver = () => {
    const st = pega("WAWebStreamModel"), g = pega("WAWebVoipGatingUtils"), col = pega("WAWebCallCollection");
    const tela = (st && st.Stream && st.Stream.mode) || (jv.qr() ? "QR" : document.querySelector("#pane-side") ? "MAIN" : "SYNCING");
    let pode = true, chamada = null;
    try { pode = !g || (g.isCallingEnabled() && !g.getUnsupportedBrowserReason()); } catch (_) {}
    const c = col && col.activeCall;
    if (c) {
      const ct = c.isGroup ? null : contato(c.peerJid);
      chamada = { id: String(c.id), estado: c.getState(), minha: !!c.outgoing, video: !!c.isVideo, grupo: !!c.isGroup, muda: !!c.isSilenced,
        nome: nomeDe(ct), numero: numeroDe(ct) || (c.peerJid && c.peerJid.server !== "lid" ? c.peerJid.user : "") || "" };
    }
    return { tela, qr: !!jv.qr(), pode, discando: !!(col && col.pendingOutgoingCall), chamada };
  };
  const limpo = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  jv.achar = (nome) => {
    const alvo = limpo(nome), vistos = new Set(), out = [];
    for (const c of contatos()) {
      const n = nomeDe(c), num = numeroDe(c), l = limpo(n);
      if (!l || !num || vistos.has(num) || (c.id && ["g.us", "newsletter", "broadcast"].includes(c.id.server))) continue;
      const nota = l === alvo ? 3 : (" " + l).includes(" " + alvo) ? 2 : l.includes(alvo) ? 1 : 0;
      if (nota) { vistos.add(num); out.push({ nome: n, numero: num, nota: nota + (c.name ? .5 : 0) }); }
    }
    return out.sort((a, b) => b.nota - a.nota).slice(0, 6);
  };
})();
