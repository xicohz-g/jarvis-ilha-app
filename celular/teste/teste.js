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
      if (typeof e.data !== "string") { const b = new Uint8Array(e.data); if (b[0] === 5) return env({ t: "quadro", n: b[1], url: URL.createObjectURL(new Blob([b.slice(2)], { type: "image/jpeg" })) }); bytes += e.data.byteLength; window.bytesDeVoz = bytes; return estado("falando"); }
      const m = JSON.parse(e.data);
      if (m.t === "ola") { dele = m.n; ws.send(JSON.stringify({ t: "entrar", id, n: meu, nome: "Navegador", prova: await prova(`cel|${dele}|${meu}`) })); }
      else if (m.t === "dentro") { if (m.prova !== await prova(`pc|${meu}|${dele}`)) return ws.close(); env({ t: "ligacao", estado: "ligado" }); inicio(); ws.send(JSON.stringify({ t: "sobre", versao: "2.0", bateria: 82, carregando: false, permissoes: perm })); }
      else if (m.t === "comando") comando(m);
      else if (m.t === "resp" && m.i === "ini") env({ t: "retrato", d: m.d });
      else { env(m); if (m.t === "voz" && m.e === "fim") estado("parado"); }
    };
    ws.onclose = () => env({ t: "ligacao", estado: "procurando" });
  }
  // faz o papel das mãos no celular: responde sem mexer em nada; a foto é desenhada aqui
  const perm = { camera: true, contatos: true, lugar: false, agenda: false, recados: false, tela: false, abrir: true, silencio: false };
  async function comando(m) {
    window.comandos = [...(window.comandos || []), m];
    if (m.acao === "foto" || m.acao === "print") {
      const c = document.createElement("canvas"); c.width = 640; c.height = 480; const x = c.getContext("2d"); x.fillStyle = "#d9b38c"; x.fillRect(0, 0, 640, 480); x.fillStyle = "#c0392b"; x.beginPath(); x.arc(320, 250, 120, 0, 7); x.fill(); x.fillStyle = "#2e7d32"; x.fillRect(312, 90, 14, 60);
      const b = await new Promise((r) => c.toBlob(r, "image/jpeg", .8)), j = new Uint8Array(await b.arrayBuffer()), p = new Uint8Array(j.length + 3); p.set([4, m.i >> 8, m.i & 255]); p.set(j, 3); ws.send(p); env({ t: "foto", url: URL.createObjectURL(b) });
    }
    ws.send(JSON.stringify({ t: "feito", i: m.i, ok: true, texto: "Feito no celular (teste)." }));
  }
  const inicio = () => ws.send(JSON.stringify({ t: "pedir", i: "ini", r: "inicio", d: {} }));
  window.Teste = { mandar(m) {
    if (m.a === "pronta") { env({ t: "bordas", cima: +(q.get("cima") || 30), baixo: 14, teclado: 0 }); env({ t: "ajustes", d: aj }); env({ t: "permissoes", mic: true, bateria: q.has("bat") ? false : true, avisos: true, ...perm }); if (id) ligar(); return; }
    if (m.a === "pedir") { if ((m.d.sim || m.r === "liberar") && q.has("digital")) m.d.digital = true; return ws.send(JSON.stringify({ t: "pedir", i: m.i, r: m.r, d: m.d })); }
    if (m.a === "voz" && m.v === "texto") { s++; estado("pensando"); return ws.send(JSON.stringify({ t: "voz", a: "comecar", s, texto: m.texto })); }
    if (m.a === "voz" && m.v === "tocar") return estado("ouvindo");
    if (m.a === "voz") { ws.send(JSON.stringify({ t: "voz", a: "calar" })); return estado("parado"); }
    if (m.a === "vivo" || m.a === "mao") { const { a, g, ...r } = m; return ws.send(JSON.stringify({ ...r, t: a, ...(a === "mao" ? { a: g } : {}) })); }
    if (m.a === "trabalho") return ws.send(JSON.stringify({ t: "pedir", i: "t", r: "nova", d: { texto: m.texto, quem: m.quem } }));
    if (m.a === "ajuste") { aj = { ...aj, [m.k]: m.v }; return env({ t: "ajustes", d: aj }); }
    console.log("nativo:", JSON.stringify(m));
  } };
})();
