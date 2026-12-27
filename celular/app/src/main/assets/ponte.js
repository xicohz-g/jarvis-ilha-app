/* Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE) */
/* Conversa com o motor nativo. No navegador do PC (teste), quem responde é o /app-teste/teste.js, que não vai no APK. */
(() => {
  let i = 0; const esperas = {};
  const mandar = (m) => window.Android ? Android.mandar(JSON.stringify(m)) : window.Teste && Teste.mandar(m);
  const N = {
    ouvir: () => {},
    mandar(a, m = {}) { mandar({ ...m, a }); },
    pedir(r, d = {}) { return new Promise((ok, nao) => { const n = ++i; esperas[n] = [ok, nao]; mandar({ a: "pedir", i: n, r, d }); }); },
    olhar(anexo, texto) { return new Promise((ok, nao) => { const n = ++i; esperas[n] = [ok, nao]; mandar({ a: "olhar", i: n, anexo, texto }); }); },
    guardar(anexo) { return new Promise((ok, nao) => { const n = ++i; esperas[n] = [ok, nao]; mandar({ a: "guardar", i: n, anexo }); }); },
  };
  window.deNativo = (t) => {
    const m = typeof t === "string" ? JSON.parse(t) : t;
    if (m.t === "resp") { const e = esperas[m.i]; delete esperas[m.i]; if (e) m.ok ? e[0](m.d || {}) : e[1](new Error(m.erro || "Não deu certo.")); return; }
    N.ouvir(m);
  };
  window.N = N;
  if (!window.Android) document.write('<script src="/app-teste/teste.js"></' + "script>");
})();
