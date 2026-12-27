// Jarvis Ilha · criado por Gabriel Yamashita · grátis, venda proibida (veja LICENSE)
// Instalador animado. A ilha desce do topo da tela, abre num painel e mostra o que o Jarvis faz enquanto instala.
// O trabalho pesado é do instalador do Inno, guardado no fim deste mesmo .exe e rodado sem janela.
//   /TESTE=1        repassa para o Inno: não mexe na tarefa do Windows nem no Jarvis aberto, e não abre nada no fim
//   /DIR=pasta      instala em outra pasta
//   /DADOS=pasta    onde ficam os dados da pessoa (só a Ilha; sem isso, a pasta automática)
//   /AUTO=1         aperta os botões sozinho (para testar)
//   /FILME=pasta    desenha a animação quadro a quadro em .png, para os vídeos do README
//   /FOTOS=pasta    só desenha alguns momentos em .png, sem instalar
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
[assembly: AssemblyTitle(Cfg.Nome)] [assembly: AssemblyProduct(Cfg.Nome)] [assembly: AssemblyCompany("Gabriel Yamashita")] [assembly: AssemblyCopyright(Cfg.Autor)] [assembly: AssemblyDescription("Instalador do " + Cfg.Nome)] [assembly: AssemblyVersion(Cfg.VersaoWin)] [assembly: AssemblyFileVersion(Cfg.VersaoWin)]

static partial class Cfg
{
#if FREE
    public const string Nome = "Jarvis Free", Script = "main.py", Oi = "Eu sou o Jarvis.", Sub = "Um assistente com rosto, que conversa com você e mexe no computador.",
        Fim = "Estou pronto.", FimSub = "Vou abrir e te ajudar com o primeiro passo.", Bt = "Instalar", BtFim = "Abrir o Jarvis";
#else
    public const string Nome = "Jarvis Ilha", Script = "jarvis_ilha.py", Oi = "Oi, eu sou o Jarvis.", Sub = "Vou morar no topo da sua tela. Você fala e eu faço no computador.",
        Fim = "Pronto, cheguei!", FimSub = "Fico ali em cima, no meio da tela. Clique em mim quando precisar.", Bt = "Instalar", BtFim = "Abrir o Jarvis";
#endif
    public static readonly double Precisa = 2.6;       // GB livres
}

enum Fase { Pilula, Oi, Instalando, Pronto, Erro, Saindo }

class Motor
{
    public volatile string Passo = "Preparando", Erro; public volatile bool Acabou; public double Alvo;
    readonly string extra; readonly bool teste; public string Pasta, Log;
    public Motor(string dir, bool teste) { this.teste = teste; Pasta = dir ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Cfg.Nome); extra = (teste ? " /TESTE=1" : "") + (dir != null ? " /DIR=\"" + dir + "\"" : "");
#if !FREE
        Dados = global::Pasta.Atual(Pasta);
#endif
    }
    public string Dados;       // só a Ilha
    public bool JaTem { get { return File.Exists(Path.Combine(Pasta, Cfg.Script)); } }
    public void Liga() { Erro = null; Acabou = false; Alvo = 0; new Thread(Faz) { IsBackground = true }.Start(); }

    void Faz()
    {
        string tmp = Path.Combine(Path.GetTempPath(), "jarvis-instalar-" + Guid.NewGuid().ToString("N").Substring(0, 8));
        try
        {
            var disco = new DriveInfo(Path.GetPathRoot(Pasta));
            if (disco.AvailableFreeSpace < Cfg.Precisa * 1e9) throw new Exception("Falta espaço no disco " + disco.Name.Substring(0, 2) + ". Libere uns " + Cfg.Precisa + " GB e tente de novo.");
            if (Dados != null)
            {
                try { Directory.CreateDirectory(Dados); string teste = Path.Combine(Dados, "teste-" + Guid.NewGuid().ToString("N")); File.WriteAllText(teste, ""); File.Delete(teste); }
                catch { throw new Exception("Não consigo gravar na pasta dos seus dados (" + Dados + "). Escolha outra e tente de novo."); }
            }
            Directory.CreateDirectory(tmp); string exe = Path.Combine(tmp, "carga.exe"), prog = Path.Combine(tmp, "p.txt"); Log = Path.Combine(Path.GetTempPath(), "instalar-" + Cfg.Nome.ToLower().Replace(' ', '-') + ".log");
            Tira(exe); Passo = "Copiando os arquivos";
            var p = Process.Start(new ProcessStartInfo(exe, "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /LOG=\"" + Log + "\" /PROGRESSO=\"" + prog + "\"" + extra + (Dados != null ? " /DADOS=\"" + Dados + "\"" : "")) { UseShellExecute = false, WorkingDirectory = tmp });
            while (!p.WaitForExit(120))
            {
                double v = Le(prog); if (v >= .995) { Passo = "Últimos ajustes"; Alvo = Math.Min(.985, Math.Max(Alvo, .95) + .0006); } else Alvo = Math.Max(Alvo, .06 + .89 * v);
            }
            if (p.ExitCode != 0) throw new Exception(p.ExitCode == 5 || p.ExitCode == 2 ? "A instalação foi cancelada." : "O Windows não deixou terminar (código " + p.ExitCode + "). Feche o antivírus por um instante e tente de novo.");
            if (!JaTem) throw new Exception("Os arquivos não chegaram na pasta. O antivírus pode ter bloqueado.");
            Alvo = 1; Passo = "Pronto"; Acabou = true;
        }
        catch (Exception e) { Erro = e.Message; }
        finally { try { Directory.Delete(tmp, true); } catch { } }
    }
    static double Le(string arq)
    {
        try { using (var f = new FileStream(arq, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var r = new StreamReader(f)) { int n; return int.TryParse(r.ReadToEnd().Trim(), out n) ? D.Lim(n / 1000.0) : 0; } }
        catch { return 0; }
    }
    void Tira(string destino)       // o fim do .exe é: [instalador do Inno][8 bytes com o tamanho]["JARVIS01"]
    {
        using (var f = new FileStream(Assembly.GetExecutingAssembly().Location, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
        {
            var r = new byte[16]; f.Seek(-16, SeekOrigin.End); f.Read(r, 0, 16); if (Encoding.ASCII.GetString(r, 8, 8) != "JARVIS01") throw new Exception("Este arquivo veio incompleto. Baixe o instalador de novo.");
            long tam = BitConverter.ToInt64(r, 0), falta = tam; f.Seek(-16 - tam, SeekOrigin.End); var b = new byte[1 << 20];
            using (var o = new FileStream(destino, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
                while (falta > 0) { int n = f.Read(b, 0, (int)Math.Min(b.Length, falta)); if (n <= 0) throw new Exception("Este arquivo veio incompleto. Baixe o instalador de novo."); o.Write(b, 0, n); falta -= n; Alvo = .06 * (1 - falta / (double)tam); }
        }
    }
    public void AbrePasta()       // mostra o guia "faça o seu" já marcado na pasta do programa
    {
        if (teste) return;
        try { string g = Path.Combine(Pasta, "FACA-O-SEU.txt"); Process.Start("explorer.exe", File.Exists(g) ? "/select,\"" + g + "\"" : "\"" + Pasta + "\""); } catch { }
    }
    public void Abre()
    {
        if (teste) return;
        try { Process.Start(new ProcessStartInfo(Path.Combine(Pasta, "runtime", "pythonw.exe"), "\"" + Path.Combine(Pasta, Cfg.Script) + "\"") { UseShellExecute = false, WorkingDirectory = Pasta }); } catch { }
    }
}

class Tela : FrameworkElement
{
    const double PW = 960, PH = 600, LE = 440, DX = 478, DW = 444;       // painel, lado do mundo, coluna da direita
    public const double W = PW + 80; public readonly double Topo; public double H { get { return Topo + PH + 60; } }
    public Fase F = Fase.Pilula; public double Desde, Agora, Pr; public Motor M; public Action Fecha, Minimiza; public bool Auto; public int Quadros;
    readonly Stopwatch rel = Stopwatch.StartNew(); double ultimo, demoT0, hover; string sobre = ""; Rect rBt, rX, rMin, rPa = Rect.Empty, rSeu = Rect.Empty;
    static readonly Color Br = D.Cor("#F4F5F7"), Ci = D.Cor("#A3A5AD"), Fu = D.Cor("#0A0A0C");

    public Tela(double topo, Motor m) { Topo = topo; M = m; Width = W; Height = H; Focusable = true; }
    public void Vai(Fase f) { F = f; Desde = Agora; if (f == Fase.Instalando) demoT0 = Agora; }
    public void Anda()
    {
        double t = rel.Elapsed.TotalSeconds, dt = Math.Min(.1, t - ultimo); ultimo = t; Agora = t; Quadros++; double e = t - Desde;
        if (Auto && (F == Fase.Oi && e > 3 || F == Fase.Pronto && e > 3)) { Clica("bt"); return; }
        if (F == Fase.Pilula && e > 1.15) Vai(Fase.Oi);
        if (F == Fase.Instalando)
        {
            Pr += (M.Alvo - Pr) * Math.Min(1, dt * 2.2); if (M.Alvo - Pr < .0004) Pr = M.Alvo;
            if (M.Erro != null) Vai(Fase.Erro); else if (M.Acabou && Pr > .998) { Pr = 1; Vai(Fase.Pronto); }
        }
        if (F == Fase.Saindo && e > 1.25) { Fecha(); return; }
        hover += ((sobre == "bt" ? 1 : 0) - hover) * Math.Min(1, dt * 14); InvalidateVisual();
    }

    void Clica(string q)
    {
        if (q == "x") { if (F == Fase.Instalando) return; if (F == Fase.Pronto) Vai(Fase.Saindo); else Fecha(); }
        else if (q == "min") Minimiza();
        else if (q == "seu") M.AbrePasta();
#if !FREE
        else if (q == "pasta") { string p = Pasta.Escolhe(new System.Windows.Interop.WindowInteropHelper(Window.GetWindow(this)).Handle); if (p != null) M.Dados = Pasta.Arruma(p); }
#endif
        else if (q == "bt") { if (F == Fase.Erro && M.Dados != null && M.Erro.StartsWith("Não consigo gravar")) { Vai(Fase.Oi); return; } if (F == Fase.Oi || F == Fase.Erro) { Pr = 0; M.Liga(); Vai(Fase.Instalando); } else if (F == Fase.Pronto) { M.Abre(); Vai(Fase.Saindo); } }
    }
    string Onde(Point p) { if (F != Fase.Pilula && F != Fase.Saindo) { if (rX.Contains(p) && F != Fase.Instalando) return "x"; if (rMin.Contains(p)) return "min"; if (F == Fase.Oi && rPa.Contains(p)) return "pasta"; if (F == Fase.Pronto && rSeu.Contains(p)) return "seu"; if (rBt.Contains(p) && F != Fase.Instalando) return "bt"; } return ""; }
    protected override void OnMouseMove(MouseEventArgs e) { sobre = Onde(e.GetPosition(this)); Cursor = sobre == "" ? Cursors.Arrow : Cursors.Hand; }
    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e) { string q = Onde(e.GetPosition(this)); if (q != "") Clica(q); else if (F != Fase.Pilula && F != Fase.Saindo) try { Window.GetWindow(this).DragMove(); } catch { } }
    protected override void OnKeyDown(KeyEventArgs e) { if (e.Key == Key.Enter || e.Key == Key.Space) Clica("bt"); else if (e.Key == Key.Escape) Clica("x"); }

    protected override void OnRender(DrawingContext dc)
    {
        double t = Agora, e = t - Desde; Rect pil = new Rect(W / 2 - 100, -10, 200, 46), pan = new Rect(40, Topo, PW, PH); double k = 1, topo = 0;       // k: 0 pílula, 1 painel
        if (F == Fase.Pilula) { k = 0; topo = -50 * (1 - D.Mola(e)); }
        else if (F == Fase.Oi) k = e > 1.6 ? 1 : D.Mola(e * .72); else if (F == Fase.Saindo) k = 1 - D.Vai(e, 0, .62);
        double kl = Math.Max(0, k), largo = D.Mix(pil.Width, pan.Width, kl), alto = D.Mix(pil.Height, pan.Height, kl), y = D.Mix(pil.Y + topo, pan.Y, kl); var q = new Rect(W / 2 - largo / 2, y, largo, alto); double raio = D.Mix(19, 26, D.Lim(k)), dentro = D.Liso(k, .72, .98);
        double some = F == Fase.Saindo ? 1 - D.Liso(e, .95, 1.25) : 1;
        D.Some(dc, some, () =>
        {
            if (kl > .05) D.Sombra(dc, q, raio, .75 * D.Lim(kl), 34, 14);
            D.Caixa(dc, q, raio, D.B(Fu)); D.Corta(dc, q, raio, () =>
            {
                if (dentro < 1) D.Some(dc, 1 - D.Liso(k, .1, .5), () => { double cy = q.Y + 27 + (q.Height - 46) / 2; D.Boneco(dc, W / 2 - 66, cy, 26, "feliz", t); D.T(dc, Cfg.Nome, W / 2 - 42, cy - 10, 15, Br, true, 0, 0, D.Titulo); dc.DrawEllipse(D.B("#4BE38B"), null, new Point(W / 2 + 74, cy), 3.2, 3.2); });
                D.Some(dc, dentro, () => { dc.PushTransform(new TranslateTransform(pan.X, pan.Y)); Painel(dc, t, e); dc.Pop(); });
            });
            if (kl > .5) D.Caixa(dc, new Rect(q.X + .5, q.Y + .5, q.Width - 1, q.Height - 1), raio, null, D.P(Color.FromArgb((byte)(30 * dentro), 255, 255, 255), 1));
        });
    }

    void Painel(DrawingContext dc, double t, double e)
    {
        bool pronto = F == Fase.Pronto || F == Fase.Saindo; double boca = 0; string cara = pronto ? "estrela" : F == Fase.Erro ? "repouso" : "feliz";
        if (F == Fase.Oi && e > .5 && e < 3.2) { cara = "falando"; boca = Math.Abs(D.Sen(t * 1.9) * .6 + D.Sen(t * 3.1) * .4); }
        double noDemo = (t - demoT0) % Demos.Dura; if (F == Fase.Instalando) cara = noDemo < .9 ? "feliz" : "repouso";
        dc.DrawRectangle(D.B(Fu), null, new Rect(0, 0, PW, PH));
        Mundo.Desenha(dc, new Rect(0, 0, LE, PH), F == Fase.Oi ? 0 : pronto ? 1 : Pr, t, pronto ? (F == Fase.Pronto ? e : 9) : -1, cara, boca);
        rMin = new Rect(40 + PW - 82, Topo + 12, 32, 32); rX = new Rect(40 + PW - 46, Topo + 12, 32, 32); var tr = D.P(sobre == "min" ? Br : D.Cor("#6E7078"), 1.6); dc.DrawLine(tr, new Point(PW - 71, 28), new Point(PW - 61, 28));
        if (F != Fase.Instalando) { tr = D.P(sobre == "x" ? Br : D.Cor("#6E7078"), 1.6); dc.DrawLine(tr, new Point(PW - 35, 23), new Point(PW - 25, 33)); dc.DrawLine(tr, new Point(PW - 25, 23), new Point(PW - 35, 33)); }
        if (F == Fase.Oi) Oi(dc, e); else if (F == Fase.Instalando) Instalando(dc, t, e); else if (F == Fase.Erro) Deu(dc, e, "Não deu certo desta vez.", M.Erro ?? "", "Tentar de novo", 34); else { Deu(dc, F == Fase.Saindo ? 9 : e, Cfg.Fim, Cfg.FimSub, Cfg.BtFim, 44); Seu(dc, F == Fase.Saindo ? 9 : e); }
    }
    void Entra(DrawingContext dc, double e, double quando, Action f) { double k = D.Vai(e, quando, quando + .7); if (k <= 0) return; dc.PushTransform(new TranslateTransform(0, 22 * (1 - k))); D.Some(dc, k, f); dc.Pop(); }
    void Botao(DrawingContext dc, string s, double y, bool cheio)
    {
        double w = Math.Max(170, D.F(s, 17, D.Titulo, true, Br).Width + 58), z = 1 + .025 * hover; rBt = new Rect(40 + DX, Topo + y, w, 52); dc.PushTransform(new ScaleTransform(z, z, DX + w / 2, y + 26));
#if FREE
        Color c = D.Cor("#F4F5F7");
#else
        Color c = Demos.Ac;
#endif
        dc.DrawRoundedRectangle(D.B(D.Op(c, .10 + .14 * hover)), null, new Rect(DX - 5, y - 5, w + 10, 62), 31, 31); D.Caixa(dc, new Rect(DX, y, w, 52), 26, D.B(D.Mix(c, Colors.White, .3 * hover))); D.T(dc, s, DX + w / 2, y + 15, 17, D.Cor("#07141A"), true, 1, 0, D.Titulo); dc.Pop();
    }
#if FREE
    const double Y = 0, CR = 416;
#else
    const double Y = -36, CR = 556;       // sobe tudo para caber a pasta dos dados
#endif
    void Oi(DrawingContext dc, double e)
    {
        bool tem = M.JaTem; Entra(dc, e, .45, () => D.T(dc, Cfg.Oi, DX, Y + 176, 42, Br, true, 0, DW, D.Titulo)); Entra(dc, e, .6, () => D.T(dc, tem ? "Você já me tem neste PC. Vou só me atualizar: seus dados continuam aqui." : Cfg.Sub, DX, Y + 238, 18, Ci, false, 0, DW - 40));
        Entra(dc, e, .78, () => Botao(dc, tem ? "Atualizar" : Cfg.Bt, Y + 322, true)); Entra(dc, e, .95, () => D.T(dc, "Grátis. Fica só neste PC e ocupa " + Cfg.Tamanho + ".", DX, Y + 394, 13.5, D.Cor("#8B8E98")));
        Entra(dc, e, 1.2, () => D.T(dc, Cfg.Autor, DX, Y + CR, 12.5, D.Cor("#8B8E98")));
#if !FREE
        Entra(dc, e, 1.1, () =>
        {
            var r = new Rect(DX, Y + 462, DW - 24, 50); rPa = new Rect(40 + r.X, Topo + r.Y, r.Width, r.Height); bool em = sobre == "pasta"; D.T(dc, "Seus dados ficam só nesta pasta do seu PC:", DX, Y + 436, 13.5, Ci);
            D.Caixa(dc, r, 16, D.B(D.Cor(em ? "#1B1D22" : "#131418")), D.P(Color.FromArgb((byte)(em ? 60 : 26), 255, 255, 255), 1)); D.T(dc, Pasta.Curta(M.Dados, 38), DX + 18, Y + 478, 14, Br); D.T(dc, "Trocar", r.Right - 18, Y + 478, 14, Demos.Ac, true, 2);
            if (Pasta.NaNuvem(M.Dados)) D.T(dc, "Essa pasta também é copiada para a nuvem pelo programa dela.", DX, Y + 520, 13, D.Cor("#FFB547"));
        });
#endif
    }
    void Deu(DrawingContext dc, double e, string a, string b, string bt, double tam) { Entra(dc, e, .1, () => D.T(dc, a, DX, 190, tam, Br, true, 0, DW, D.Titulo)); Entra(dc, e, .25, () => D.T(dc, b, DX, 252, 18, Ci, false, 0, DW - 30)); Entra(dc, e, .4, () => Botao(dc, bt, 344, true)); }

    void Seu(DrawingContext dc, double e)      // no fim: o convite para a pessoa criar as funções dela
    {
        Entra(dc, e, .7, () =>
        {
            var r = new Rect(DX, 440, DW - 24, 96); rSeu = new Rect(40 + r.X, Topo + r.Y, r.Width, r.Height); bool em = sobre == "seu";
            D.Caixa(dc, r, 18, D.B(D.Cor(em ? "#1B1D22" : "#131418")), D.P(Color.FromArgb((byte)(em ? 60 : 26), 255, 255, 255), 1));
            D.T(dc, "Faça o seu", DX + 18, 453, 17, Br, true, 0, 0, D.Titulo); D.T(dc, "Abrir a pasta", r.Right - 18, 455, 14, Demos.Ac, true, 2);
            D.T(dc, "Abra a pasta do Jarvis no Claude e peça uma função só sua. Não precisa saber programar.", DX + 18, 481, 14, Ci, false, 0, DW - 64);
        });
    }

    void Instalando(DrawingContext dc, double t, double e)
    {
        double td = t - demoT0; int i = (int)(td / Demos.Dura), n = Demos.Lista.Length; double u = td - i * Demos.Dura; var d = Demos.Lista[i % n]; var palco = new Rect(DX, 60, DW, 300);
        double entra = D.Vai(u, 0, .55), sai = D.Liso(u, Demos.Dura - .3, Demos.Dura);
        D.Some(dc, D.Liso(e, 0, .5), () =>
        {
            D.Caixa(dc, palco, 24, D.Grad(D.Cor("#131418"), D.Cor("#0E0F12")), D.P(Color.FromArgb(20, 255, 255, 255), 1));
            D.Corta(dc, palco, 24, () =>
            {
                double g = .5 + .5 * D.Sen(t * .1); dc.DrawEllipse(D.Halo(D.Op(Demos.Ac2, .17)), null, new Point(palco.X + 90 + 250 * g, palco.Y + 40), 250, 190);
                D.Some(dc, 1 - sai, () => { dc.PushTransform(new TranslateTransform(-26 * sai, 0)); d.Faz(dc, palco, u); dc.Pop(); });
            });
            for (int j = 0; j < n; j++) { bool on = j == i % n; double w = on ? 30 : 7, x = DX; for (int z = 0; z < j; z++) x += (z == i % n ? 30 : 7) + 6; D.Caixa(dc, new Rect(x, 378, w, 5), 2.5, D.B("#2A2C33")); if (on) D.Caixa(dc, new Rect(x, 378, Math.Max(5, w * u / Demos.Dura), 5), 2.5, D.B(Demos.Ac)); }
            dc.PushTransform(new TranslateTransform(24 * (1 - entra) - 18 * sai, 0)); D.Some(dc, entra * (1 - sai), () => { D.T(dc, d.Titulo, DX, 396, 26, Br, true, 0, DW, D.Titulo); D.T(dc, d.Texto, DX, 432, 15.5, Ci, false, 0, DW); }); dc.Pop();
            var nu = D.F(((int)Math.Floor(Pr * 100 + .001)).ToString(), 58, D.Titulo, true, Br); dc.DrawText(nu, new Point(DX - 2, 478)); D.T(dc, "%", DX + nu.Width + 5, 495, 24, Ci, true, 0, 0, D.Titulo); D.T(dc, M.Passo, DX + DW, 512, 14, Ci, false, 2);
            var tr = new Rect(DX, 552, DW, 8); D.Caixa(dc, tr, 4, D.B("#1E2025")); double lw = Math.Max(8, DW * Pr); var ch = new Rect(DX, 552, lw, 8);
            D.Corta(dc, ch, 4, () => { dc.DrawRectangle(new LinearGradientBrush(Demos.Ac2, Demos.Ac, 0), null, ch); double b = ((t * .55) % 1.3 - .15) * lw; dc.DrawRectangle(new LinearGradientBrush(new GradientStopCollection { new GradientStop(Color.FromArgb(0, 255, 255, 255), 0), new GradientStop(Color.FromArgb(190, 255, 255, 255), .5), new GradientStop(Color.FromArgb(0, 255, 255, 255), 1) }, 0), null, new Rect(b - 45, 552, 90, 8)); });
            dc.DrawEllipse(D.Halo(D.Op(Demos.Ac, .7)), null, new Point(DX + lw - 3, 556), 15, 15); dc.DrawEllipse(D.B(Colors.White), null, new Point(DX + lw - 4, 556), 3, 3);
        });
    }

    // ---- fotos para conferir sem abrir janela ----
    public void Filme(string pasta, int fps)
    {   // a instalação inteira resumida: abre, passa pelas demonstrações e termina
        double oi = 1.15, ins = oi + 3.4, dura = Demos.Dura * Demos.Lista.Length, fim = ins + dura, total = fim + 3.4; int i = 0;
        for (double t = 0; t < total; t += 1.0 / fps, i++)
        {
            Fase f = t < oi ? Fase.Pilula : t < ins ? Fase.Oi : t < fim ? Fase.Instalando : Fase.Pronto; double de = t < oi ? 0 : t < ins ? oi : t < fim ? ins : fim;
            Foto(Path.Combine(pasta, i.ToString("0000") + ".png"), f, t - de, D.Lim((t - ins) / dura), t - ins, t);
        }
    }
    public void Foto(string arq, Fase f, double e, double pr, double demo, double agora = 40)
    {
        F = f; Pr = pr; Agora = agora; Desde = agora - e; demoT0 = agora - demo; Measure(new Size(W, H)); Arrange(new Rect(0, 0, W, H)); InvalidateVisual(); UpdateLayout();
        var fundo = new DrawingVisual(); using (var c = fundo.RenderOpen()) c.DrawRectangle(D.B(agora == 40 ? "#5A7390" : "#0D1117"), null, new Rect(0, 0, W, H));
        var b = new RenderTargetBitmap((int)W, (int)H, 96, 96, PixelFormats.Pbgra32); b.Render(fundo); b.Render(this); var enc = new PngBitmapEncoder(); enc.Frames.Add(BitmapFrame.Create(b)); using (var s = File.Create(arq)) enc.Save(s);
    }
}

static class Programa
{
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    static string Arg(string[] a, string n) { foreach (var x in a) if (x.StartsWith("/" + n + "=", StringComparison.OrdinalIgnoreCase)) return x.Substring(n.Length + 2).Trim('"'); return null; }

    [STAThread]
    static void Main(string[] a)
    {
        var m = new Motor(Arg(a, "DIR"), Arg(a, "TESTE") == "1"); string fotos = Arg(a, "FOTOS");
#if !FREE
        if (Arg(a, "DADOS") != null) m.Dados = Arg(a, "DADOS").TrimEnd('\\'); if (fotos != null || Arg(a, "FILME") != null) m.Dados = @"C:\Users\Ana\Dados do Jarvis";
#endif
        if (Arg(a, "FILME") != null) { Directory.CreateDirectory(Arg(a, "FILME")); m.Passo = "Copiando os arquivos"; m.Pasta = "x"; new Tela(40, m).Filme(Arg(a, "FILME"), 12); return; }
        if (fotos != null)
        {
            Directory.CreateDirectory(fotos); var f = new Tela(150, m); Func<string, string> n = s => Path.Combine(fotos, s + ".png");
            f.Foto(n("00-pilula"), Fase.Pilula, .9, 0, 0); f.Foto(n("01-abrindo"), Fase.Oi, .12, 0, 0); f.Foto(n("02-oi"), Fase.Oi, 2.6, 0, 0);
            for (int i = 0; i < Demos.Lista.Length; i++) { f.Foto(n("1" + i + "-a"), Fase.Instalando, 9, .04 + i * .16, i * Demos.Dura + 2.1); f.Foto(n("1" + i + "-b"), Fase.Instalando, 9, .12 + i * .16, i * Demos.Dura + 4.9); }
            f.Foto(n("20-pronto"), Fase.Pronto, 1.6, 1, 0); m.Erro = "Falta espaço no disco C:. Libere uns 2,6 GB e tente de novo."; f.Foto(n("21-erro"), Fase.Erro, 2, .4, 0); f.Foto(n("22-saindo"), Fase.Saindo, .2, 1, 0); return;
        }
        bool novo; using (new Mutex(true, "Instalador " + Cfg.Nome, out novo))
        {
            if (!novo) return;
            var app = new Application(); double sw = SystemParameters.PrimaryScreenWidth, sh = SystemParameters.PrimaryScreenHeight; var tela = new Tela(Math.Max(16, (SystemParameters.WorkArea.Height - 600) / 2), m) { Auto = Arg(a, "AUTO") == "1" };
            var win = new Window { WindowStyle = WindowStyle.None, AllowsTransparency = true, Background = Brushes.Transparent, ResizeMode = ResizeMode.CanMinimize, Title = "Instalar o " + Cfg.Nome, Width = Tela.W, Height = tela.H, Left = (sw - Tela.W) / 2, Top = 0, Topmost = true, Content = tela, WindowStartupLocation = WindowStartupLocation.Manual };
            try { win.Icon = BitmapFrame.Create(Assembly.GetExecutingAssembly().GetManifestResourceStream("icone.ico")); } catch { }
            tela.Fecha = () => { if (tela.Auto) File.WriteAllText(Path.Combine(Path.GetTempPath(), "instalar-auto.txt"), "quadros/s " + (tela.Quadros / tela.Agora).ToString("0.0") + " tempo " + tela.Agora.ToString("0") + " erro " + m.Erro); app.Shutdown(); }; tela.Minimiza = () => win.WindowState = WindowState.Minimized; double esq = win.Left; EventHandler anda = (s, e) => { if (win.WindowState != WindowState.Minimized || tela.F == Fase.Instalando) tela.Anda(); if (tela.F == Fase.Saindo) { win.Left = D.Mix(win.Left, esq, .2); win.Top = D.Mix(win.Top, 0, .2); } };
            win.Loaded += (s, e) => { CompositionTarget.Rendering += anda; win.Activate(); Keyboard.Focus(tela); var d = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromSeconds(3) }; d.Tick += (x, y) => { win.Topmost = false; d.Stop(); }; d.Start(); };
            app.Run(win);
        }
    }
}
