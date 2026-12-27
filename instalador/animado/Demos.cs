// Jarvis Ilha · criado por Gabriel Yamashita · grátis, venda proibida (veja LICENSE)
// As demonstrações do lado direito: cada uma mostra, em poucos segundos, uma coisa que ele faz.
using System;
using System.Windows;
using System.Windows.Media;

class Demo { public string Titulo, Texto; public Action<DrawingContext, Rect, double> Faz; }

static class Demos
{
#if FREE
    public static readonly Color Ac = D.Cor("#A78BFF"), Ac2 = D.Cor("#7A54FF");
#else
    public static readonly Color Ac = D.Cor("#5CE1FF"), Ac2 = D.Cor("#2E9BFF");
#endif
    static readonly Color Br = D.Cor("#F2F3F5"), Ci = D.Cor("#A3A5AD"), Ap = D.Cor("#6E7078"), Ca = D.Cor("#1B1C20"), Ca2 = D.Cor("#26282E"), Vd = D.Cor("#4BE38B"), Am = D.Cor("#FFC44D"), Vm = D.Cor("#FF6B72");
    public const double Dura = 5.6;

    public static readonly Demo[] Lista = {
#if FREE
        new Demo { Titulo = "Ele tem rosto e conversa com você", Texto = "Fale em português, do seu jeito. Ele responde na hora.", Faz = Voz },
        new Demo { Titulo = "Bata duas palmas", Texto = "Ele aparece na tela, pronto para ouvir.", Faz = Palmas },
        new Demo { Titulo = "Modo Olho de Deus", Texto = "Um globo ao vivo com aviões, satélites e terremotos.", Faz = Globo },
        new Demo { Titulo = "Faça o seu próprio Jarvis", Texto = "Abra a pasta dele no Claude e peça funções só suas.", Faz = Seu },
        new Demo { Titulo = "Ele olha a sua tela", Texto = "Pergunte o que está vendo e ele explica.", Faz = Tela },
        new Demo { Titulo = "Manda a mensagem por você", Texto = "Você confere e confirma antes de sair.", Faz = Mensagem },
        new Demo { Titulo = "Lembra do que você conta", Texto = "Junta com as suas notas do Obsidian, se você usar.", Faz = Memoria },
#else
        new Demo { Titulo = "Você fala, ele faz", Texto = "Aperte Ctrl + Espaço e peça do seu jeito.", Faz = Voz },
        new Demo { Titulo = "Ele cria o que você precisa", Texto = "Conte o que começou e nasce uma parte só disso.", Faz = Funcao },
        new Demo { Titulo = "Faça o seu próprio Jarvis", Texto = "Abra a pasta dele no Claude e peça funções só suas.", Faz = Seu },
        new Demo { Titulo = "Ele olha a sua tela", Texto = "Diga “olha isso” e ele vai direto ao ponto.", Faz = Tela },
        new Demo { Titulo = "Liga e atende por você", Texto = "Ele conversa no WhatsApp e conta o que ficou combinado.", Faz = Ligacao },
        new Demo { Titulo = "Vai com você no celular", Texto = "Converse, mande arquivos e veja o PC de longe.", Faz = Celular },
        new Demo { Titulo = "Lembra do que você anotou", Texto = "Pergunte e ele acha nas suas notas.", Faz = Memoria },
        new Demo { Titulo = "Trabalha enquanto você descansa", Texto = "Passe a tarefa. Ele avisa quando terminar.", Faz = Trabalho },
#endif
    };

    static void Pop(DrawingContext dc, double x, double y, double t, Action f)     // nasce com mola em volta de (x, y)
    {
        if (t <= 0) return; double s = .7 + .3 * D.Mola(t);
        dc.PushTransform(new ScaleTransform(s, s, x, y)); D.Some(dc, t / .16, f); dc.Pop();
    }
    static void Balao(DrawingContext dc, string t, double x, double y, bool dele, double tempo, double larg = 0)
    {
        var f = D.F(t, 14, D.Texto, false, dele ? Br : D.Cor("#08131A"), larg); double w = f.WidthIncludingTrailingWhitespace + 28, h = f.Height + 18, px = dele ? x : x - w;
        Pop(dc, dele ? px : px + w, y + h, tempo, () => { D.Caixa(dc, new Rect(px, y, w, h), 15, D.B(dele ? Ca2 : Ac)); dc.DrawText(f, new Point(px + 14, y + 9)); });
    }
    static void Janela(DrawingContext dc, Rect r, string nome)
    {
        D.Sombra(dc, r, 12, .5, 18, 8); D.Caixa(dc, r, 12, D.B(Ca), D.P(Color.FromArgb(26, 255, 255, 255), 1));
        string[] c = { "#FF6058", "#FFBE2F", "#2ACA44" }; for (int i = 0; i < 3; i++) dc.DrawEllipse(D.B(c[i]), null, new Point(r.X + 15 + i * 13, r.Y + 14), 4, 4);
        D.T(dc, nome, r.X + r.Width / 2, r.Y + 6, 11.5, Ci, false, 1);
    }
    static void Tecla(DrawingContext dc, string t, Rect r, double aperta)
    {
        double y = 5 * aperta; D.Caixa(dc, new Rect(r.X, r.Y + 6, r.Width, r.Height), 11, D.B("#0B0C0E")); 
        var q = new Rect(r.X, r.Y + y, r.Width, r.Height); D.Caixa(dc, q, 11, D.B(D.Mix(Ca2, Ac, aperta * .4)), D.P(D.Mix(D.Cor("#3A3D45"), Ac, aperta), 1.2));
        D.T(dc, t, q.X + q.Width / 2, q.Y + q.Height / 2 - 11, 16, Br, true, 1, 0, D.Titulo);
    }
    static void Onda(DrawingContext dc, double x, double y, double larg, double t, double forca, Color c)
    {
        int n = (int)(larg / 7);
        for (int i = 0; i < n; i++)
        {
            double e = Math.Sin(Math.PI * (i + .5) / n), a = 3 + 30 * forca * e * Math.Abs(D.Sen(t * 1.35 + i * .19) * .6 + D.Sen(t * 2.3 + i * .37) * .4);
            D.Caixa(dc, new Rect(x + i * 7, y - a / 2, 3.6, a), 1.8, D.B(D.Op(c, .45 + .55 * forca)));
        }
    }

    static void Voz(DrawingContext dc, Rect r, double t)
    {
        double some = D.Liso(t, 2.7, 3.0), ap = D.Liso(t, .35, .5) * (1 - D.Liso(t, 2.2, 2.4)), cx = r.X + r.Width / 2;
        D.Some(dc, 1 - some, () =>
        {
#if !FREE
            Tecla(dc, "Ctrl", new Rect(cx - 122, r.Y + 44, 74, 50), ap); Tecla(dc, "Espaço", new Rect(cx - 36, r.Y + 44, 158, 50), ap);
#else
            dc.DrawEllipse(D.Halo(D.Op(Ac2, .5 * ap)), null, new Point(cx, r.Y + 70), 62, 62); dc.DrawEllipse(D.B(D.Mix(Ca2, Ac2, ap)), null, new Point(cx, r.Y + 70), 29, 29);
            D.Icone(dc, "mic", cx, r.Y + 70, 28, Br);
#endif
            Onda(dc, cx - 98, r.Y + 144, 196, t, D.Liso(t, .5, .8) * (1 - D.Liso(t, 2.2, 2.4)), Ac);
            D.T(dc, "“" + D.Digita("abre um vídeo de violão", t - .75, 17) + "”", cx, r.Y + 188, 18, Br, true, 1);
        });
        Pop(dc, cx, r.Y + 130, t - 2.85, () =>
        {
            var j = new Rect(cx - 158, r.Y + 26, 316, 194); Janela(dc, j, "YouTube"); var v = new Rect(j.X + 12, j.Y + 30, 292, 122);
            D.Corta(dc, v, 9, () =>
            {
                dc.DrawRectangle(D.Grad(D.Cor("#5B2E1E"), D.Cor("#1D1014")), null, v);
                for (int i = 0; i < 6; i++) { double y = v.Y + 26 + i * 14; var g = new StreamGeometry(); using (var c = g.Open()) { c.BeginFigure(new Point(v.X, y), false, false); for (int k = 1; k <= 40; k++) { double fx = k / 40.0; c.LineTo(new Point(v.X + v.Width * fx, y + 4.5 * Math.Sin(fx * Math.PI) * D.Sen(t * (2 + i * .4) + fx * 2) * Math.Exp(-((t - 2.9 - i * .12) % 1.4))), true, false); } } g.Freeze(); dc.DrawGeometry(null, D.P("#FFD9A8", 1.5, .75), g); }
            });
            double b = 1 - D.Liso(t, 3.7, 3.9); D.Some(dc, b, () => { dc.DrawEllipse(D.B("#FF0033"), null, new Point(cx, v.Y + 61), 24, 24); dc.DrawGeometry(D.B(Colors.White), null, Tri(cx + 2, v.Y + 61, 10)); });
            D.Caixa(dc, new Rect(j.X + 14, j.Y + 168, 288, 5), 2.5, D.B(Ca2)); D.Caixa(dc, new Rect(j.X + 14, j.Y + 168, Math.Max(5, 288 * D.Lim((t - 3.7) / 9)), 5), 2.5, D.B("#FF0033"));
        });
        Balao(dc, "Pronto, já está tocando.", r.X + 26, r.Y + r.Height - 50, true, t - 3.9);
    }
    static Geometry Tri(double x, double y, double s)
    {
        var g = new StreamGeometry(); using (var c = g.Open()) { c.BeginFigure(new Point(x - s * .7, y - s), true, true); c.LineTo(new Point(x + s, y), false, true); c.LineTo(new Point(x - s * .7, y + s), false, true); }
        g.Freeze(); return g;
    }

    static void Funcao(DrawingContext dc, Rect r, double t)
    {
        double cx = r.X + r.Width / 2, sobe = D.Vai(t, 1.6, 2.2);
        Balao(dc, D.Digita("comecei a treinar três vezes na semana", t - .3, 30) + (t < 1.7 && t % .5 < .25 ? "|" : ""), r.X + r.Width - 26, r.Y + D.Mix(110, 22, sobe), false, t - .1);
        Pop(dc, cx, r.Y + 170, t - 1.9, () =>
        {
            var c = new Rect(r.X + 34, r.Y + 78, r.Width - 68, 172); D.Sombra(dc, c, 20, .4, 16, 8); D.Caixa(dc, c, 20, D.B(Ca), D.P(Color.FromArgb(22, 255, 255, 255), 1));
            double k = D.Vai(t, 2.2, 3.4), ax = c.X + 78, ay = c.Y + 86; var cor = D.Cor("#FF8A5B");
            dc.DrawEllipse(null, D.P(Ca2, 11), new Point(ax, ay), 46, 46); D.Arco(dc, ax, ay, 46, 0, .667 * k, D.P(cor, 11));
            D.T(dc, Math.Round(2 * k).ToString(), ax, ay - 23, 30, Br, true, 1, 0, D.Titulo); D.T(dc, "de 3", ax, ay + 9, 12, Ci, false, 1);
            D.T(dc, "Treino", c.X + 156, c.Y + 22, 21, Br, true, 0, 0, D.Titulo); D.T(dc, "Falta 1 para bater a semana", c.X + 156, c.Y + 50, 13, Ci);
            double[] v = { .55, 0, .8, 0, .35, 0, 0 }; string dias = "STQQSSD";
            for (int i = 0; i < 7; i++)
            {
                double bx = c.X + 158 + i * 28, h = Math.Max(5, 54 * v[i] * D.Vai(t, 2.5 + i * .09, 3.3 + i * .09)); D.Caixa(dc, new Rect(bx, c.Y + 136 - h, 15, h), 5, D.B(v[i] > 0 ? cor : Ca2));
                D.T(dc, dias[i].ToString(), bx + 7.5, c.Y + 142, 11, Ap, false, 1);
            }
        });
        double nv = t - 3.9; if (nv > 0) Pop(dc, r.X + r.Width - 60, r.Y + 78, nv, () => { D.Caixa(dc, new Rect(r.X + r.Width - 138, r.Y + 64, 112, 30), 15, D.B(Vd)); D.T(dc, "Anotei o de hoje", r.X + r.Width - 82, r.Y + 70, 12.5, D.Cor("#06250F"), true, 1); });
    }

    static void Tela(DrawingContext dc, Rect r, double t)
    {
        var j = new Rect(r.X + 34, r.Y + 24, r.Width - 68, 196); Pop(dc, r.X + r.Width / 2, r.Y + 130, t + .1, () =>
        {
            Janela(dc, j, "lição.py"); double[] w = { 120, 190, 84, 230, 150, 60 }; string[] c = { "#C792EA", "#82AAFF", "#A3A5AD", "#C3E88D", "#82AAFF", "#A3A5AD" };
            for (int i = 0; i < 6; i++) { double y = j.Y + 44 + i * 23; D.T(dc, (i + 1).ToString(), j.X + 16, y - 8, 11, Ap); D.Caixa(dc, new Rect(j.X + 38 + (i % 3) * 14, y - 4, w[i] * .55, 8), 4, D.B(c[i], .85)); D.Caixa(dc, new Rect(j.X + 46 + (i % 3) * 14 + w[i] * .55, y - 4, w[i] * .4, 8), 4, D.B(D.Op(Ci, .4))); }
        });
        double v = D.Liso(t, .8, 2.2), y0 = j.Y + 28 + (j.Height - 34) * v;
        if (t > .7 && t < 2.4) D.Corta(dc, j, 12, () => { var g = new LinearGradientBrush(Color.FromArgb(0, Ac.R, Ac.G, Ac.B), Color.FromArgb(90, Ac.R, Ac.G, Ac.B), 90); dc.DrawRectangle(g, null, new Rect(j.X, y0 - 46, j.Width, 46)); dc.DrawLine(D.P(Ac, 2), new Point(j.X, y0), new Point(j.X + j.Width, y0)); });
        double a = D.Vai(t, 2.2, 2.6); if (a > 0) { double e = 14 * (1 - a), yy = j.Y + 44 + 3 * 23; D.Caixa(dc, new Rect(j.X + 32 - e, yy - 13 - e, 254 + e * 2, 26 + e * 2), 8, D.B(D.Op(Am, .12 * a)), D.P(D.Op(Am, a), 2)); }
        Balao(dc, "olha isso, por que não roda?", r.X + r.Width - 26, r.Y + r.Height - 98, false, t - .5 > 0 && t < 2.5 ? t - .5 : 0);
        Balao(dc, "Linha 4: faltou fechar o parêntese.", r.X + 26, r.Y + r.Height - 54, true, t - 2.8);
    }

    static void Celular(DrawingContext dc, Rect r, double t)
    {
        double my = r.Y + r.Height / 2, px = r.X + 118; var pc = new Rect(px - 82, my - 66, 164, 104);
        Pop(dc, px, my, t, () =>
        {
            D.Caixa(dc, pc, 11, D.B("#0B0C0F"), D.P("#3A3D45", 3)); D.Corta(dc, new Rect(pc.X + 4, pc.Y + 4, pc.Width - 8, pc.Height - 8), 8, () => dc.DrawRectangle(D.Grad(D.Cor("#2B4A7C"), D.Cor("#C98AA0")), null, pc));
            D.Caixa(dc, new Rect(px - 28, pc.Y + 2, 56, 15), 7, D.B(Colors.Black)); D.Boneco(dc, px - 14, pc.Y + 9, 13, "repouso", t); dc.DrawEllipse(D.B(Vd), null, new Point(px + 10, pc.Y + 9.5), 2.4, 2.4);
            D.Caixa(dc, new Rect(px - 14, pc.Bottom + 1, 28, 14), 0, D.B("#3A3D45")); D.Caixa(dc, new Rect(px - 38, pc.Bottom + 14, 76, 6), 3, D.B("#3A3D45"));
        });
        double e = D.Vai(t, .4, 1.2), fx = r.X + r.Width - 104 + 160 * (1 - e); var f = new Rect(fx - 51, my - 102, 102, 204);
        double liga = D.Liso(t, 1.2, 1.7);
        if (liga > 0) for (int i = 0; i < 11; i++) { double k = (i + (t * 1.6) % 1) / 11, x = D.Mix(pc.Right + 10, f.X - 10, k); if (k < liga) dc.DrawEllipse(D.B(D.Op(Ac, .25 + .75 * Math.Sin(Math.PI * k))), null, new Point(x, my - 14 - 16 * Math.Sin(Math.PI * k)), 2.6, 2.6); }
        D.Some(dc, e * 2, () =>
        {
            D.Sombra(dc, f, 20, .5, 14, 8); D.Caixa(dc, f, 20, D.B("#0B0C0F"), D.P("#3A3D45", 3)); D.Caixa(dc, new Rect(fx - 15, f.Y + 7, 30, 7), 3.5, D.B("#2A2C32"));
            D.Boneco(dc, fx, f.Y + 72, 66, t > 3.4 ? "feliz" : "falando", t, t > 3.4 ? 0 : .3 + .3 * D.Sen(t * 2)); Onda(dc, fx - 31, f.Y + 126, 64, t, t > 1.4 && t < 3.2 ? .5 : .06, Ac);
            D.Caixa(dc, new Rect(fx - 38, f.Y + 152, 76, 30), 15, D.B(Ac)); D.T(dc, "Falar", fx, f.Y + 158, 13, D.Cor("#08131A"), true, 1);
        });
        double v = D.Liso(t, 2.3, 3.3); if (t > 2.1) { double x = D.Mix(f.X + 20, px + 34, v), y = my - 6 - 74 * Math.Sin(Math.PI * v); Pop(dc, x, y, t - 2.1, () => { D.Sombra(dc, new Rect(x - 25, y - 30, 50, 60), 9, .4, 9, 5); D.Caixa(dc, new Rect(x - 25, y - 30, 50, 60), 9, D.B(Br)); D.Icone(dc, "arquivo", x, y - 6, 26, Ac2, 2); D.T(dc, "foto.jpg", x, y + 11, 9.5, D.Cor("#41444C"), true, 1); }); }
        Balao(dc, "Recebi a foto no PC.", r.X + 26, r.Y + r.Height - 50, true, t - 3.5);
    }

    static void Ligacao(DrawingContext dc, Rect r, double t)
    {
        double cx = r.X + r.Width / 2, atende = D.Vai(t, 1.0, 1.35), fala = D.Liso(t, 1.3, 1.5) * (1 - D.Liso(t, 4.4, 4.7));
        var c = new Rect(cx - 170, r.Y + 14, 340, 92);
        Pop(dc, cx, r.Y + 60, t, () =>
        {
            D.Sombra(dc, c, 22, .4, 18, 8); D.Caixa(dc, c, 22, D.B(Ca), D.P(Color.FromArgb(26, 255, 255, 255), 1));
            double toca = 1 - atende, bx = c.X + 48, by = c.Y + 46;
            for (int i = 0; i < 2; i++) { double q = (t * 1.1 + i * .5) % 1; dc.DrawEllipse(null, D.P(D.Op(Vd, (1 - q) * toca), 2), new Point(bx, by), 24 + 18 * q, 24 + 18 * q); }
            dc.DrawEllipse(D.B(Vd), null, new Point(bx, by), 24, 24);
            dc.PushTransform(new TranslateTransform(bx - 13, by - 13)); dc.PushTransform(new ScaleTransform(1.08, 1.08)); dc.PushTransform(new RotateTransform(14 * toca * D.Sen(t * 5), 12, 12));
            dc.DrawGeometry(D.B("#06250F"), null, D.G("M6.6 3.5H9.3L10.8 7.7 8.800 9.200A12 12 0 0 0 14.800 15.200L16.300 13.200 20.500 14.700V17.400A2.100 2.100 0 0 1 18.200 19.500A16.600 16.600 0 0 1 4.500 5.800A2.100 2.100 0 0 1 6.600 3.500Z")); dc.Pop(); dc.Pop(); dc.Pop();
            D.T(dc, "Oficina do Marcos", c.X + 90, c.Y + 20, 17, Br, true, 0, 0, D.Titulo);
            D.T(dc, atende > .5 ? "Em ligação  0:0" + Math.Min(9, (int)((t - 1) * 1.8)) : "Ligando…", c.X + 90, c.Y + 48, 13, atende > .5 ? Vd : Ci);
            if (atende > 0) Onda(dc, c.Right - 92, by, 70, t, fala * atende, Ac);
        });
        Balao(dc, "Oi! Sou o assistente virtual da Ana. O carro ficou pronto?", r.X + 26, r.Y + 124, true, t - 1.5, 300);
        Balao(dc, "Ficou, pode buscar até as 18h.", r.X + r.Width - 26, r.Y + 190, false, t - 2.9);
        Pop(dc, cx, r.Y + r.Height - 34, t - 4.2, () =>
        {
            var f = D.F("O carro está pronto, até as 18h", 15, D.Texto, true, Br); double w = f.Width + 58; var q = new Rect(cx - w / 2, r.Y + r.Height - 48, w, 38);
            D.Caixa(dc, q, 19, D.B("#0B0C0E"), D.P(D.Op(Vd, .5), 1.2)); D.Icone(dc, "ok", q.X + 22, q.Y + 19, 16, Vd, 3); dc.DrawText(f, new Point(q.X + 40, q.Y + 9));
        });
    }

    static void Memoria(DrawingContext dc, Rect r, double t)
    {
        double[,] n = { { .2, .3, 0 }, { .36, .18, 0 }, { .5, .36, 0 }, { .3, .52, 1 }, { .64, .2, 2 }, { .78, .36, 2 }, { .66, .54, 1 }, { .48, .62, 3 }, { .16, .6, 3 }, { .86, .6, 0 } };
        int[,] l = { { 0, 1 }, { 1, 2 }, { 0, 3 }, { 2, 4 }, { 4, 5 }, { 2, 6 }, { 3, 7 }, { 7, 6 }, { 3, 8 }, { 5, 9 }, { 2, 3 }, { 6, 9 } }; Color[] cs = { Ac, D.Cor("#FF8A5B"), D.Cor("#83C878"), D.Cor("#FFC44D") };
        Func<int, Point> P = i => new Point(r.X + r.Width * n[i, 0] + 4 * D.Sen(t * .2 + i * .3), r.Y + (r.Height - 24) * n[i, 1] + 4 * D.Sen(t * .17 + i * .5));
        double acha = D.Vai(t, 2.4, 2.9);
        for (int i = 0; i < l.GetLength(0); i++) { double k = D.Vai(t, .3 + i * .09, .7 + i * .09); if (k <= 0) continue; Point a = P(l[i, 0]), b = P(l[i, 1]); bool c = i == 1 || i == 10 || i == 2; dc.DrawLine(D.P(D.Mix(D.Cor("#33363E"), Ac, c ? acha : 0), 1.4 + (c ? acha : 0)), a, new Point(D.Mix(a.X, b.X, k), D.Mix(a.Y, b.Y, k))); }
        for (int i = 0; i < 10; i++)
        {
            double m = D.Mola(t - .1 - i * .09); if (m <= 0) continue; Point a = P(i); double ra = (6 + (i * 3) % 5) * m; bool e = i == 3; if (e) ra += 6 * acha;
            if (e && acha > 0) { double q = (t * .8) % 1; dc.DrawEllipse(null, D.P(D.Op(Ac, (1 - q) * acha), 1.8), a, ra + 24 * q, ra + 24 * q); }
            dc.DrawEllipse(D.B(D.Op(e ? D.Mix(cs[(int)n[i, 2]], Ac, acha) : cs[(int)n[i, 2]], e ? 1 : 1 - .6 * acha)), null, a, ra, ra);
        }
        Balao(dc, "que dia é a consulta?", r.X + r.Width - 26, r.Y + r.Height - 92, false, t - 1.5); Balao(dc, "Quarta, às 15h. Está em “Saúde”.", r.X + 26, r.Y + r.Height - 50, true, t - 3.1);
    }

    static void Seu(DrawingContext dc, Rect r, double t)       // a pessoa pede para o Claude, ele escreve e o Jarvis aprende
    {
#if FREE
        const string Arq = "plugins \u203A dolar.py", Pede = "cria uma função que diz o dólar", Fala = "Aprendi! É só perguntar.";
#else
        const string Arq = "minhas_funcoes \u203A dolar.py", Pede = "me avisa quando o dólar passar de 6", Fala = "Aprendi! Eu te aviso.";
#endif
        double cx = r.X + r.Width / 2, fim = D.Vai(t, 3.5, 3.9); var j = new Rect(r.X + 34, r.Y + 20, r.Width - 68, 206); Color la = D.Cor("#E08A63");
        Pop(dc, cx, r.Y + 120, t, () =>
        {
            Janela(dc, j, "Claude"); Balao(dc, Pede, j.Right - 14, j.Y + 34, false, t - .35);
            double c = D.Vai(t, 1.1, 1.5); D.Some(dc, c, () =>
            {
                var q = new Rect(j.X + 14, j.Y + 84, j.Width - 28, 108); D.Caixa(dc, q, 11, D.B("#101115"), D.P(Color.FromArgb(22, 255, 255, 255), 1)); D.Icone(dc, "arquivo", q.X + 20, q.Y + 17, 14, la, 2); D.T(dc, Arq, q.X + 34, q.Y + 8, 12.5, Ci);
                if (fim <= 0) D.Arco(dc, q.Right - 20, q.Y + 17, 6.5, t * 1.3 % 1, .3, D.P(la, 2)); else D.Icone(dc, "ok", q.Right - 20, q.Y + 17, 14 * D.Mola(t - 3.5), Vd, 3);
                double[] w = { 92, 168, 126, 210 }; string[] cs = { "#C792EA", "#82AAFF", "#C3E88D", "#82AAFF" };
                for (int i = 0; i < 4; i++) { double k = D.Liso(t, 1.6 + i * .42, 2.0 + i * .42), y = q.Y + 40 + i * 17, x = q.X + 18 + (i == 0 ? 0 : 16); if (k <= 0) continue; D.Caixa(dc, new Rect(x, y, Math.Max(7, w[i] * .55 * k), 7), 3.5, D.B(cs[i], .85)); if (k > .6) D.Caixa(dc, new Rect(x + w[i] * .55 + 7, y, Math.Max(7, w[i] * .6 * (k - .6) / .4), 7), 3.5, D.B(D.Op(Ci, .4))); }
            });
        });
        Pop(dc, j.Right - 60, j.Bottom, t - 3.6, () => { D.Caixa(dc, new Rect(j.Right - 134, j.Bottom - 16, 126, 30), 15, D.B(Vd)); D.T(dc, "Função nova", j.Right - 71, j.Bottom - 10, 13, D.Cor("#06250F"), true, 1); });
        Balao(dc, Fala, r.X + 26, r.Y + r.Height - 50, true, t - 4.1);
    }

    static void Trabalho(DrawingContext dc, Rect r, double t)
    {
        string[] p = { "Escolher as cores", "Montar as páginas", "Pôr o botão do WhatsApp", "Testar no celular" }; double fim = D.Vai(t, 3.5, 4.0);
        var c = new Rect(r.X + 34, r.Y + 26, r.Width - 68, 216); Pop(dc, r.X + r.Width / 2, r.Y + 130, t, () =>
        {
            D.Caixa(dc, c, 18, D.B(Ca), D.P(Color.FromArgb(22, 255, 255, 255), 1)); D.T(dc, "Site da pizzaria", c.X + 20, c.Y + 16, 19, Br, true, 0, 0, D.Titulo);
            double k = D.Liso(t, .5, 3.4); D.T(dc, Math.Round(k * 100) + "%", c.Right - 20, c.Y + 17, 17, Ac, true, 2, 0, D.Titulo); D.Caixa(dc, new Rect(c.X + 20, c.Y + 49, c.Width - 40, 7), 3.5, D.B(Ca2)); D.Caixa(dc, new Rect(c.X + 20, c.Y + 49, Math.Max(7, (c.Width - 40) * k), 7), 3.5, D.B(Ac));
            for (int i = 0; i < 4; i++)
            {
                double f = t - 1.05 - i * .72, y = c.Y + 82 + i * 32; bool ok = f > 0, vez = !ok && f > -.72;
                if (ok) { double m = D.Mola(f); dc.DrawEllipse(D.B(Vd), null, new Point(c.X + 31, y), 10 * m, 10 * m); D.Icone(dc, "ok", c.X + 31, y, 14 * m, D.Cor("#06250F"), 3); }
                else { dc.DrawEllipse(null, D.P(Ca2, 2.2), new Point(c.X + 31, y), 9, 9); if (vez) D.Arco(dc, c.X + 31, y, 9, t * 1.2 % 1, .3, D.P(Ac, 2.2)); }
                D.T(dc, p[i], c.X + 52, y - 10, 14, ok ? Ci : vez ? Br : Ap);
            }
        });
        Pop(dc, r.X + r.Width - 110, r.Y + 160, t - 3.6, () =>
        {
            var j = new Rect(r.X + r.Width - 206, r.Y + 84, 188, 138); Janela(dc, j, "Bella Massa"); D.Corta(dc, new Rect(j.X + 8, j.Y + 26, j.Width - 16, 68), 7, () => { dc.DrawRectangle(D.Grad(D.Cor("#7A1F1A"), D.Cor("#2A0D0B")), null, new Rect(j.X + 8, j.Y + 26, j.Width - 16, 68)); double q = j.X + j.Width - 48, w = j.Y + 62; dc.DrawEllipse(D.B("#E8A94F"), null, new Point(q, w), 26, 26); dc.DrawEllipse(D.B("#F6CF6B"), null, new Point(q, w), 21, 21); double[,] s = { { -8, -7 }, { 7, -9 }, { 10, 6 }, { -4, 9 } }; for (int i = 0; i < 4; i++) dc.DrawEllipse(D.B("#C8372D"), null, new Point(q + s[i, 0], w + s[i, 1]), 4.6, 4.6); });
            D.T(dc, "A melhor da rua", j.X + 18, j.Y + 42, 12.5, Colors.White, true); D.Caixa(dc, new Rect(j.X + 18, j.Y + 64, 52, 17), 8.5, D.B(Vd)); D.T(dc, "Pedir", j.X + 44, j.Y + 65, 10.5, D.Cor("#06250F"), true, 1);
            for (int i = 0; i < 3; i++) D.Caixa(dc, new Rect(j.X + 8 + i * 59, j.Y + 101, 54, 28), 6, D.B(Ca2));
        });
        Balao(dc, "Terminei o site. Quer ver?", r.X + 26, r.Y + r.Height - 50, true, t - 4.0);
    }

    // ---- só do Free ----
    static void Palmas(DrawingContext dc, Rect r, double t)
    {
        double cx = r.X + r.Width / 2, cy = r.Y + 116; double[] b = { .7, 1.15 }; double some = D.Liso(t, 1.7, 2.0);
        D.Some(dc, 1 - some, () =>
        {
            double ab = 1; foreach (double q in b) { double d = Math.Abs(t - q); if (d < .2) ab = Math.Min(ab, d / .2); }
            foreach (int l in new[] { -1, 1 }) { dc.PushTransform(new TranslateTransform(cx + l * (10 + 34 * ab), cy)); dc.PushTransform(new ScaleTransform(l * 2.5, 2.5)); dc.PushTransform(new RotateTransform(14 * ab)); dc.DrawGeometry(D.B("#F3C7A5"), null, D.G("M-3 14C-6 6 -5 0 -4 -6V-15A2.300 2.300 0 0 1 .6 -15V-19A2.300 2.300 0 0 1 5.200 -19V-17A2.300 2.300 0 0 1 9.600 -17V-12A2.100 2.100 0 0 1 13.600 -12V4C13.600 10 11 14 9 16Z")); dc.Pop(); dc.Pop(); dc.Pop(); }
        });
        foreach (double q in b) for (int i = 0; i < 3; i++) { double e = (t - q - i * .09) / .8; if (e > 0 && e < 1) dc.DrawEllipse(null, D.P(D.Op(Ac, .8 * (1 - e)), 2.4), new Point(cx, cy), 30 + 130 * e, 30 + 130 * e); }
        if (t > 1.8) Pop(dc, cx, cy, t - 1.8, () => { double p = .5 + .5 * D.Sen(t * .5); dc.DrawEllipse(D.Halo(D.Op(Ac2, .55)), null, new Point(cx, cy), 104 + 8 * p, 104 + 8 * p); Orbe(dc, cx, cy, 58, t); });
        if (t > 2.5) { var f = D.F("Estou aqui. O que você precisa?", 16, D.Texto, true, Br); D.Some(dc, D.Liso(t, 2.5, 2.8), () => dc.DrawText(f, new Point(cx - f.Width / 2, r.Y + r.Height - 58 + 8 * (1 - D.Vai(t, 2.5, 3))))); }
    }
    static void Orbe(DrawingContext dc, double x, double y, double r, double t)
    {
        for (int i = 0; i < 260; i++) { double fi = Math.Acos(1 - 2 * (i + .5) / 260), th = i * 2.39996 + t * .7, X = Math.Sin(fi) * Math.Cos(th), Z = Math.Sin(fi) * Math.Sin(th), Y = Math.Cos(fi), k = 1 + .07 * D.Sen(t * .9 + Y * 1.3); dc.DrawEllipse(D.B(D.Op(D.Mix(Ac2, Colors.White, D.Lim(Z * .6 + .1)), .22 + .78 * D.Lim(Z * .5 + .5))), null, new Point(x + X * r * k, y - Y * r * k), 1 + .7 * D.Lim(Z), 1 + .7 * D.Lim(Z)); }
    }
    static void Globo(DrawingContext dc, Rect r, double t)
    {
        double R = 102 * (.8 + .2 * D.Mola(t)) * (1 + .5 * D.Liso(t, 2.4, 3.4)), cx = r.X + r.Width / 2, cy = r.Y + 134 + 14 * D.Liso(t, 2.4, 3.4), vai = D.Liso(t, 1.6, 3.4), gi = D.Mix(-1.6 + t * .35, Math.PI / 2 + .035, vai), inclina = .84 * vai + .2, ci = Math.Cos(inclina), si = Math.Sin(inclina); var mar = D.Cor("#101B33");
        dc.DrawEllipse(D.Halo(D.Op(D.Cor("#3E7BFF"), .42)), null, new Point(cx, cy), R * 1.45, R * 1.45); dc.DrawEllipse(D.Grad(D.Cor("#1B3563"), mar), null, new Point(cx, cy), R, R);
        for (int i = 0; i < 1500; i++)
        {
            double fi = Math.Acos(1 - 2 * (i + .5) / 1500), th = i * 2.39996, la = Math.PI / 2 - fi, lo = th % (Math.PI * 2); if (!Terra(la * 57.3, (lo * 57.3 + 180) % 360 - 180)) continue;
            double X = Math.Sin(fi) * Math.Cos(-th + gi), Z0 = Math.Sin(fi) * Math.Sin(-th + gi), Y0 = Math.Cos(fi), Y = Y0 * ci - Z0 * si, Z = Y0 * si + Z0 * ci; if (Z < 0) continue; dc.DrawEllipse(D.B(D.Op(D.Cor("#7FE3B0"), .3 + .7 * Z)), null, new Point(cx + X * R, cy - Y * R), 2.1, 2.1);
        }
        for (int i = 0; i < 7; i++)
        {   // aviões em arco
            double a = i * .9 + t * (.32 + .05 * (i % 3)), inc = -1.1 + i * .36, X = Math.Cos(a), Z = Math.Sin(a) * Math.Cos(inc), Y = Math.Sin(a) * Math.Sin(inc); if (Z < .05) continue; double x = cx + X * R * 1.04, y = cy - Y * R * 1.04;
            double a2 = a + .05, dx = (Math.Cos(a2) - X), dy = -(Math.Sin(a2) * Math.Sin(inc) - Y); D.Em(dc, x, y, .62, () => dc.DrawGeometry(D.B("#FFD166"), null, D.G("M12 0L3 -2L-2 -10H-5L-2 -2L-8 -1.500L-10 -4H-12L-11 0L-12 4H-10L-8 1.500L-2 2L-5 10H-2L3 2Z")), Math.Atan2(dy, dx) * 57.3);
        }
        double s = t * .22; for (int i = 0; i < 2; i++) { double a = s * 6.283 + i * 2.4, X = Math.Cos(a) * 1.32, Y = Math.Sin(a) * .42; if (Math.Sin(a) > 0 || Math.Abs(X) > 1) { double x = cx + X * R, y = cy + Y * R * (i == 0 ? 1 : -1); D.Caixa(dc, new Rect(x - 3, y - 3, 6, 6), 1, D.B(Br)); D.Caixa(dc, new Rect(x - 13, y - 2, 8, 4), 1, D.B("#7CC8FF")); D.Caixa(dc, new Rect(x + 5, y - 2, 8, 4), 1, D.B("#7CC8FF")); } }
        double m = D.Vai(t, 3.3, 3.7); if (m > 0) { double e = 30 + 40 * (1 - m); var pn = D.P(D.Op(Vm, m), 2); for (int i = 0; i < 4; i++) { int sx = i % 2 == 0 ? -1 : 1, sy = i < 2 ? -1 : 1; dc.DrawLine(pn, new Point(cx + sx * e, cy + sy * e), new Point(cx + sx * (e - 11), cy + sy * e)); dc.DrawLine(pn, new Point(cx + sx * e, cy + sy * e), new Point(cx + sx * e, cy + sy * (e - 11))); } }
        Balao(dc, "me leva para Paris", r.X + r.Width - 26, r.Y + 18, false, t - 1.5); Balao(dc, "Chegando em Paris. 14 aviões por perto.", r.X + 26, r.Y + r.Height - 50, true, t - 3.5);
    }
    static bool Terra(double la, double lo)       // manchas que lembram os continentes
    {
        double[,] m = { { 48, -100, 20, 34 }, { 62, -105, 12, 42 }, { 20, -100, 10, 9 }, { -12, -58, 21, 17 }, { -36, -67, 17, 7 }, { 12, 12, 18, 26 }, { -14, 24, 21, 13 }, { 50, 14, 11, 20 }, { 56, 75, 17, 58 }, { 32, 92, 14, 32 }, { 20, 78, 12, 8 }, { 14, 102, 9, 8 }, { -25, 134, 11, 19 }, { 73, -40, 9, 15 }, { -1, 113, 6, 13 }, { 64, 16, 8, 12 }, { 37, 138, 6, 4 } };
        for (int i = 0; i < m.GetLength(0); i++) if (Math.Pow((la - m[i, 0]) / m[i, 2], 2) + Math.Pow((lo - m[i, 1]) / m[i, 3], 2) < 1) return true; return la < -76;
    }
    static void Mensagem(DrawingContext dc, Rect r, double t)
    {
        double cx = r.X + r.Width / 2; Balao(dc, "avisa a Ana que chego às oito", r.X + r.Width - 26, r.Y + 20, false, t - .2);
        var c = new Rect(r.X + 40, r.Y + 74, r.Width - 80, 130); bool foi = t > 3.0;
        Pop(dc, cx, c.Y + 60, t - 1.1, () =>
        {
            D.Sombra(dc, c, 18, .4, 14, 7); D.Caixa(dc, c, 18, D.B(Ca), D.P(Color.FromArgb(22, 255, 255, 255), 1)); dc.DrawEllipse(D.B("#25D366"), null, new Point(c.X + 34, c.Y + 32), 15, 15); D.T(dc, "A", c.X + 34, c.Y + 20, 16, Colors.White, true, 1);
            D.T(dc, "Ana", c.X + 58, c.Y + 13, 15, Br, true); D.T(dc, "WhatsApp", c.X + 58, c.Y + 32, 12, Ci); D.T(dc, D.Digita("Oi, Ana! Chego às oito.", t - 1.4, 26), c.X + 20, c.Y + 60, 15, Br);
            double ap = Math.Max(0, 1 - Math.Abs(t - 2.95) / .14), m = 1 - .06 * ap; dc.PushTransform(new ScaleTransform(m, m, c.Right - 62, c.Y + 104)); D.Caixa(dc, new Rect(c.Right - 108, c.Y + 88, 92, 30), 15, D.B(foi ? D.Cor("#25D366") : Br)); D.T(dc, foi ? "Enviada" : "Enviar", c.Right - 62, c.Y + 94, 13, D.Cor("#0A0A0C"), true, 1); dc.Pop();
            D.T(dc, foi ? "Mandei agora" : "Posso mandar?", c.X + 20, c.Y + 95, 12.5, Ci);
        });
        if (t > 2.2 && t < 3.6) { double k = D.Vai(t, 2.2, 2.85), x = D.Mix(r.X + r.Width - 20, c.Right - 56, k), y = D.Mix(r.Y + r.Height, c.Y + 106, k); D.Some(dc, 1 - D.Liso(t, 3.3, 3.55), () => D.Em(dc, x, y, 1.15, () => dc.DrawGeometry(D.B(Colors.White), D.P(Colors.Black, 1.2), D.G("M0 0V15L4 11.500L6.600 17.500L9.200 16.300L6.700 10.600H12Z")))); }
        Balao(dc, "Pronto, a Ana já recebeu.", r.X + 26, r.Y + r.Height - 50, true, t - 3.5);
    }
}
