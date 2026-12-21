/* Só para ver e testar a tela no navegador do PC: faz o papel do motor Android, falando com o portão de verdade. */
(() => {
  const q = new URLSearchParams(location.search), id = q.get("i"), k = q.get("k"); let ws, s = 0, aj = { continua: false, volume: true, gestos: "--=falar;-+-=parar_tudo", avisos_fone: false, abre_ouvindo: false, aparelho: "Navegador", pareado: !!id }, fila = [];
  const env = (m) => window.deNativo(m), hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
  const chave = Uint8Array.from(atob((k || "").replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  const prova = async (t) => hex(await crypto.subtle.sign("HMAC", await crypto.subtle.importKey("raw", chave, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]), new TextEncoder().encode(t)));
  const estado = (e) => env({ t: "voz", e: "estado", estado: e }); let bytes = 0;
  function ligar() {
    env({ t: "ligacao", estado: "procurando" }); const meu = hex(crypto.getRandomValues(new Uint8Array(16))); let dele;
    ws = new WebSocket(`ws://${location.host}/cel`); ws.binaryType = "arraybuffer";
    ws.onmessage = async (e) => {
      if (typeof e.data !== "string") { bytes += e.data.byteLength; window.bytesDeVoz = bytes; return estado("falando"); }
      const m = JSON.parse(e.data);
      if (m.t === "ola") { dele = m.n; ws.send(JSON.stringify({ t: "entrar", id, n: meu, nome: "Navegador", prova: await prova(`cel|${dele}|${meu}`) })); }
      else if (m.t === "dentro") { if (m.prova !== await prova(`pc|${meu}|${dele}`)) return ws.close(); env({ t: "ligacao", estado: "ligado" }); inicio(); }
      else if (m.t === "resp" && m.i === "ini") env({ t: "retrato", d: m.d });
      else { env(m); if (m.t === "voz" && m.e === "fim") estado("parado"); }
    };
    ws.onclose = () => env({ t: "ligacao", estado: "procurando" });
  }
  const inicio = () => ws.send(JSON.stringify({ t: "pedir", i: "ini", r: "inicio", d: {} }));
  window.Teste = { mandar(m) {
    if (m.a === "pronta") { env({ t: "bordas", cima: +(q.get("cima") || 30), baixo: 14, teclado: 0 }); env({ t: "ajustes", d: aj }); env({ t: "permissoes", mic: true, bateria: q.has("bat") ? false : true, avisos: true }); if (id) ligar(); return; }
    if (m.a === "pedir") { if (m.d.sim && q.has("digital")) m.d.digital = true; return ws.send(JSON.stringify({ t: "pedir", i: m.i, r: m.r, d: m.d })); }
    if (m.a === "voz" && m.v === "texto") { s++; estado("pensando"); return ws.send(JSON.stringify({ t: "voz", a: "comecar", s, texto: m.texto })); }
    if (m.a === "voz" && m.v === "tocar") return estado("ouvindo");
    if (m.a === "voz") { ws.send(JSON.stringify({ t: "voz", a: "calar" })); return estado("parado"); }
    if (m.a === "trabalho") return ws.send(JSON.stringify({ t: "pedir", i: "t", r: "nova", d: { texto: m.texto, quem: m.quem } }));
    if (m.a === "ajuste") { aj = { ...aj, [m.k]: m.v }; return env({ t: "ajustes", d: aj }); }
    console.log("nativo:", JSON.stringify(m));
  } };
})();
