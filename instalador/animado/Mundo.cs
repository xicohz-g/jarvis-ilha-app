// Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
// O lado esquerdo do painel. Na Ilha, o mundo é construído enquanto instala; no Free, o rosto se junta ponto a ponto.
using System;
using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

#if !FREE
static class Mundo
{
    static readonly object[][] Ceu = {
        new object[]{0.0,"#070B1F","#101A3C","#22335E","#12224A","#060C1C"}, new object[]{4.6,"#0A1028","#1A2450","#3A4478","#182850","#080F22"},
        new object[]{5.7,"#1D2B5C","#7A5C8E","#F2A07B","#4A5680","#141C3A"}, new object[]{6.8,"#6DB1DC","#B9DCE8","#FCE7C4","#4E9DB8","#1C5F80"},
        new object[]{9.0,"#7CC4EA","#BFE5F2","#EAF7F4","#3E9FBF","#176488"}, new object[]{16.0,"#74BDE4","#C4E4EC","#F6EFD8","#3E9ABA","#185F82"},
        new object[]{17.6,"#3E5C9E","#C98AA0","#FFC27A","#5C6E9E","#263A66"}, new object[]{18.6,"#1F2A5E","#6E4E8C","#F0825E","#3E4678","#131B3C"},
        new object[]{24.0,"#070B1F","#101A3C","#22335E","#12224A","#060C1C"} };
    static readonly string[,] Placas = { { ".37", ".16", "raio", "#8F7BFF" }, { "-.56", ".16", "estrela", "#FF6B8E" }, { ".61", ".09", "casa", "#3FA9F5" },
                                         { "-.74", ".08", "livro", "#FFB74D" }, { ".25", ".36", "olho", "#35C6A8" }, { ".50", ".33", "fone", "#FF8A5B" } };

    static Color[] Cores(double h)
    {
        int i = 0; while (i < Ceu.Length - 2 && h >= (double)Ceu[i + 1][0]) i++;
        double k = (h - (double)Ceu[i][0]) / ((double)Ceu[i + 1][0] - (double)Ceu[i][0]);
        var c = new Color[5];
        for (int j = 0; j < 5; j++) c[j] = D.Mix(D.Cor((string)Ceu[i][j + 1]), D.Cor((string)Ceu[i + 1][j + 1]), k);
        return c;
    }
    static double N(string s) { return double.Parse(s, System.Globalization.CultureInfo.InvariantCulture); }
    static double Chao(double x) { return .34 * Math.Pow(Math.Max(0, 1 - Math.Pow(x / .9, 2)), .62); }

    static Geometry Curva(Func<double, double> f, double a, double b, Func<double, double> X, Func<double, double> Y, double y0)
    {
        var g = new StreamGeometry();
        using (var c = g.Open())
        {
            c.BeginFigure(new Point(X(a), y0), true, true);
            for (int i = 0; i <= 36; i++) { double x = a + (b - a) * i / 36; c.LineTo(new Point(X(x), Y(f(x))), false, true); }
            c.LineTo(new Point(X(b), y0), false, true);
        }
        g.Freeze(); return g;
    }
    static Geometry Lente(Func<double, double> f, double a, double b, Func<double, double> X, Func<double, double> Y, double bas, double fundo)
    {
        var g = new StreamGeometry();
        using (var c = g.Open())
        {
            c.BeginFigure(new Point(X(a), Y(Math.Max(bas, f(a)))), true, true);
            for (int i = 1; i <= 36; i++) { double x = a + (b - a) * i / 36; c.LineTo(new Point(X(x), Y(Math.Max(bas, f(x)))), false, true); }
            c.QuadraticBezierTo(new Point(X((a + b) / 2), Y(bas - fundo * 2)), new Point(X(a), Y(bas)), false, true);
        }
        g.Freeze(); return g;
    }

    /// p: quanto já instalou (0 a 1). t: relógio. festa: segundos desde que terminou (menor que 0 = ainda não).
    public static void Desenha(DrawingContext dc, Rect q, double p, double t, double festa, string cara, double boca)
    {
        double W = q.Width, H = q.Height, hz = H * .64, cx = W * .455, R = W * .425;
        double h = 4.95 + D.Lim(p) * 12.3;                       // o dia passa junto com a instalação
        var c = Cores(h);
        double noite = D.Lim(h < 12 ? (6.6 - h) / 1.6 : (h - 17.6) / 1.8);
        dc.PushTransform(new TranslateTransform(q.X, q.Y));
        dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, H)));
        dc.DrawRectangle(D.Grad(c[0], c[1], c[2]), null, new Rect(0, 0, W, hz + 1));

        var ac = new Random(7);
        for (int i = 0; i < 70; i++)
        {
            double x = ac.NextDouble() * W, y = ac.NextDouble() * hz * .86, r = .5 + ac.NextDouble() * .9, o = .3 + ac.NextDouble() * .7;
            if (noite > .02) dc.DrawEllipse(D.B(D.Op(Colors.White, noite * o * (.65 + .35 * D.Sen(t * .35 + i * .17)))), null, new Point(x, y), r, r);
        }
        // sol: o caminho dele é o progresso
        double k = D.Lim((h - 5.6) / 13.1), sx = W * (.1 + .8 * k), sy = hz - Math.Sin(Math.PI * k) * hz * .8 + 14 + (h < 5.6 ? (5.6 - h) * 60 : 0);
        var sol = D.Mix(D.Cor("#FFE9A8"), D.Cor("#FF9A5C"), Math.Pow(Math.Min(1, Math.Abs(k - .5) * 2), 3));
        dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, hz)));
        dc.DrawEllipse(D.Halo(D.Op(sol, .5)), null, new Point(sx, sy), 110 + 6 * D.Sen(t * .2), 110 + 6 * D.Sen(t * .2));
        dc.DrawEllipse(D.B(sol), null, new Point(sx, sy), 25, 25);
        dc.Pop();
        // nuvens
        var nuvem = D.G("M-46 12a14 14 0 0 1 4-27 22 22 0 0 1 42-7 17 17 0 0 1 27 10 12.500 12.500 0 0 1 4 24z");
        var corN = D.Mix(D.Mix(Colors.White, c[1], .22), D.Cor("#26304C"), noite * .75);
        for (int i = 0; i < 4; i++)
        {
            double x = ((i * .31 + .1) * (W + 160) + t * (5 + i * 2.2)) % (W + 160) - 80, y = hz * (.12 + (i * .29 % .46));
            int j = i; D.Some(dc, .32 + .1 * (i % 3), () => D.Em(dc, x, y, .5 + (j * .43 % .6), () => dc.DrawGeometry(D.B(corN), null, nuvem)));
        }
        // gaivotas depois que amanhece
        double dia = D.Lim((h - 7) / 1.5) * D.Lim((18.4 - h) / 1);
        for (int i = 0; i < 3 && dia > 0; i++)
        {
            double x = (t * 17 + i * 34 + (i % 2) * 20) % (W + 260) - 60, y = hz * .3 + i * 13 * (i % 2 == 0 ? 1 : -1) + 7 * D.Sen(t * .11 + i), a = 4.6 * D.Sen(t * 1.1 + i * .3);
            var g = new StreamGeometry();
            using (var s = g.Open()) { s.BeginFigure(new Point(x - 8, y - a), false, false); s.QuadraticBezierTo(new Point(x - 3, y - 3 - a * .3), new Point(x, y), true, false); s.QuadraticBezierTo(new Point(x + 3, y - 3 - a * .3), new Point(x + 8, y - a), true, false); }
            g.Freeze(); dc.DrawGeometry(null, D.P(D.Op(D.Cor("#38506B"), .75 * dia), 1.7), g);
        }
        dc.DrawRectangle(D.Grad(c[3], c[4]), null, new Rect(0, hz, W, H - hz));

        // a ilha sobe do mar
        double sobe = D.Vai(p, .02, .24), dy = (1 - sobe) * R * .62;
        Func<double, double> X = x => cx + x * R, Y = y => hz - y * R + dy;
        Func<string, Color> terra = x => D.Mix(D.Mix(D.Cor(x), c[2], .1), D.Cor("#0A1230"), noite * .52);
        Func<double, double> chaoY = x => Y(Chao(x));
        dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, hz + R * .046)));
        if (sobe > 0)
        {
            dc.DrawGeometry(D.B(terra("#3F8466")), null, Curva(x => .52 * Math.Exp(-Math.Pow((x - .3) / .3, 2)) + .3 * Math.Exp(-Math.Pow((x + .5) / .24, 2)), -.84, .86, X, Y, hz + 1 + dy));
            dc.DrawGeometry(D.B(terra("#EAD3A0")), null, Curva(x => .12 * Math.Sqrt(Math.Max(0, 1 - x * x)), -1, 1, X, Y, hz + 1 + dy));
            dc.DrawEllipse(D.B(terra("#D9BE86")), null, new Point(cx, hz + dy), R, R * .045);
            dc.DrawGeometry(D.B(terra("#6DB56C")), null, Lente(Chao, -.88, .88, X, Y, .04, .035));
            dc.DrawGeometry(D.B(terra("#83C878")), null, Lente(x => .17 * Math.Pow(Math.Max(0, 1 - Math.Pow((x - .05) / .76, 2)), .8), -.71, .81, X, Y, .03, .024));
            // coqueiro
            double cresce = D.Vai(p, .2, .34), vento = 2.2 * D.Sen(t * .16) + 1.1 * D.Sen(t * .37);
            if (cresce > 0) D.Em(dc, X(.86), Y(.05), R * cresce, () =>
            {
                dc.DrawGeometry(D.B(terra("#8A6242")), null, D.G("M-.012 0Q.03 -.16 .085 -.33L.107 -.325Q.06 -.15 .022 0Z"));
                double[,] fo = { { -150, 1 }, { -105, .92 }, { -62, .92 }, { -22, 1 }, { 18, .82 }, { -188, .8 } };
                for (int i = 0; i < 6; i++)
                    D.Em(dc, .096, -.33, fo[i, 1] * D.Vai(p, .26 + i * .012, .36 + i * .012), () => dc.DrawGeometry(D.B(terra("#3E9A5B")), null, D.G("M0 0Q.12 -.075 .27 .03Q.13 .015 0 0Z")), fo[i, 0] + vento * (1 + i * .2));
            }, vento * .4);
        }
        dc.Pop();
        // espuma enquanto sobe
        double onda = sobe * (1 - D.Lim((p - .16) / .1));
        for (int i = 0; i < 3 && onda > .02; i++)
        {
            double e = (t * .55 + i / 3.0) % 1;
            dc.DrawEllipse(null, D.P(D.Op(Colors.White, .5 * onda * (1 - e)), 2.2), new Point(cx, hz + 5), R * (.86 + .34 * e) * Math.Max(.35, sobe), 7 + 15 * e);
        }
        // reflexos
        for (int i = 0; i < 6; i++)
        {
            double w = 25 * (2 - i * .22) * (1 + .18 * D.Sen(t * .4 + i * .23)), y = hz + 6 + i * i * 2.6 + i * 4;
            dc.DrawLine(D.P(D.Op(D.Cor("#FFF3CF"), .5 * D.Lim((h - 5.4) / .5)), 2.4), new Point(sx - w / 2, y), new Point(sx + w / 2, y));
        }
        ac = new Random(11);
        for (int i = 0; i < 15; i++)
        {
            double y = hz + 10 + ac.NextDouble() * ac.NextDouble() * (H - hz) * .9, w = 8 + (y - hz) / (H - hz + 1) * 44, x = ac.NextDouble() * W + 7 * D.Sen(t * .13 + i * .31);
            dc.DrawLine(D.P(D.Op(Colors.White, (.24 - noite * .12) * (.6 + .4 * D.Sen(t * .21 + i * .4))), 1.6), new Point(x, y), new Point(x + w, y));
        }
        // um barco atravessa o mar
        double bx = -50 + ((t * 11) % (W + 130)), by = hz + (H - hz) * .5 + 2 * D.Sen(t * .3);
        D.Some(dc, D.Lim((p - .1) / .08), () => D.Em(dc, bx, by, 1, () =>
        {
            dc.DrawLine(D.P("#6B4A35", 2.2), new Point(21, 4), new Point(21, 26));
            dc.DrawGeometry(D.B(Colors.White), null, D.G("M23 5q14 8 13 19H23z")); dc.DrawGeometry(D.B("#5CE1FF"), null, D.G("M19 10q-10 6-11 14h11z"));
            dc.DrawGeometry(D.B("#8C4F3A"), null, D.G("M4 27h36l-6 9H10z"));
        }, 2.4 * D.Sen(t * .3 + .2)));

        // placas: uma para cada coisa que ele aprende
        for (int i = 0; i < 6; i++)
        {
            double nasce = .36 + i * .1; if (p < nasce) continue;
            double m = D.Mola((p - nasce) * 26 + (festa > 0 ? 2 : 0)), x = N(Placas[i, 0]), alt = Math.Max(N(Placas[i, 1]) * R, 27), px = X(x), pe = chaoY(x) + 5, ly = pe - alt * m;
            dc.DrawLine(D.P(terra("#6B4A35"), 3.4), new Point(px, pe), new Point(px, ly));
            double raio = 18.5 * m; if (raio <= 0) continue;
            dc.DrawEllipse(D.B(Colors.White), null, new Point(px, ly - 6), raio, raio); dc.DrawEllipse(D.B(Placas[i, 3]), null, new Point(px, ly - 6), raio * .83, raio * .83);
            D.Icone(dc, Placas[i, 2], px, ly - 6, 17 * m, Colors.White);
        }
        // o Jarvis espera numa jangada até ter chão
        double pulo = festa >= 0 && festa < 1.5 ? Math.Abs(Math.Sin(festa * Math.PI * 2)) * 24 * (1 - festa / 1.5) : 0;
        double lado = R * .62, mar = hz + 26 + 3.2 * D.Sen(t * .28), terraY = chaoY(-.13) + R * .1, jy = Math.Min(mar, terraY), balanca = jy < mar ? 0 : 3 * D.Sen(t * .28 + .2);
        D.Some(dc, 1 - D.Lim((p - .06) / .07), () =>
        {
            for (int i = 0; i < 4; i++) D.Caixa(dc, new Rect(X(-.13) - 62 + i * 3, mar - 9 + i * 5, 124 - i * 6, 7), 3.5, D.B(terra(i % 2 == 0 ? "#9A6B45" : "#83583A")));
        });
        double pisc = D.Sen(t * .07);
        D.Boneco(dc, X(-.13), jy - lado / 2 + 6 - pulo + 1.5 * D.Sen(t * .25), lado, cara, t, boca, pisc > .6 ? 1 : pisc < -.6 ? -1 : 0, 0, balanca);
        if (festa >= 0) Confete(dc, W, H, festa);
        dc.Pop(); dc.Pop();
    }

    static void Confete(DrawingContext dc, double W, double H, double f)
    {
        var ac = new Random(3); string[] cs = { "#FFC531", "#FF6B8E", "#5CE1FF", "#83C878", "#8F7BFF", "#FFFFFF" };
        for (int i = 0; i < 90; i++)
        {
            double atr = ac.NextDouble() * 1.1, x = ac.NextDouble() * W, v = 90 + ac.NextDouble() * 90, g = f - atr, w = 5 + ac.NextDouble() * 5, gi = ac.NextDouble();
            if (g < 0) continue;
            double y = -14 + v * g; if (y > H) continue;
            string c = cs[i % cs.Length];
            dc.PushTransform(new TranslateTransform(x + 16 * D.Sen(g * .5 + gi), y)); dc.PushTransform(new RotateTransform(360 * g * (gi - .5) * 2));
            D.Caixa(dc, new Rect(-w / 2, -w * .3 * Math.Abs(D.Sen(g + gi)), w, w * .6 * Math.Abs(D.Sen(g + gi)) + .6), 1.2, D.B(D.Op(D.Cor(c), 1 - D.Lim((y - H * .7) / (H * .3)))));
            dc.Pop(); dc.Pop();
        }
    }
}
#else
static class Mundo
{
    static float[] P, Nn, E; static int n; static float[] sorte; static WriteableBitmap img; static int[] buf; static float[] ca, cb, cc;
    const int L = 440, A = 600;

    static void Le()
    {
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("rosto.bin"))
        using (var r = new BinaryReader(s))
        {
            n = (int)(s.Length / 20); P = new float[n * 3]; Nn = new float[n * 3]; E = new float[n * 4];
            for (int i = 0; i < n; i++)
            {
                for (int j = 0; j < 3; j++) P[i * 3 + j] = r.ReadInt16() / 10000f;
                for (int j = 0; j < 3; j++) Nn[i * 3 + j] = r.ReadInt16() / 10000f;
                for (int j = 0; j < 3; j++) E[i * 4 + j] = r.ReadInt16() / 10000f;
                E[i * 4 + 3] = r.ReadInt16();
            }
        }
        sorte = new float[n * 4]; var ac = new Random(5); for (int i = 0; i < n * 4; i++) sorte[i] = (float)ac.NextDouble();
        img = new WriteableBitmap(L, A, 96, 96, PixelFormats.Bgr32, null); buf = new int[L * A]; ca = new float[L * A]; cb = new float[L * A]; cc = new float[(L / 8 + 2) * (A / 8 + 2)];
    }

    /// Os pontos giram soltos e, conforme instala, cada fileira do rosto encontra o seu lugar, do pescoço para cima.
    public static void Desenha(DrawingContext dc, Rect q, double p, double t, double festa, string cara, double boca)
    {
        if (P == null) Le();
        Array.Clear(ca, 0, ca.Length); Array.Clear(cb, 0, cb.Length); Array.Clear(cc, 0, cc.Length);
        double yaw = .42 * D.Sen(t * .055) + .1 * D.Sen(t * .13), pit = .05 * D.Sen(t * .08), cy = Math.Cos(yaw), sy = Math.Sin(yaw), cp = Math.Cos(pit), sp = Math.Sin(pit);
        double raio = 188, mx = L * .5, my = A * .455, mand = boca * .15, tt = t, brilho = festa >= 0 ? 1 + .7 * Math.Exp(-festa * 2.2) : 1;
        double varre = .95 - 2.35 * ((t * .16) % 1);
        int cl = L / 8 + 2;
        for (int i = 0; i < n; i++)
        {
            double x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2], nx = Nn[i * 3], ny = Nn[i * 3 + 1], nz = Nn[i * 3 + 2];
            double lugar = (y + 1.32) / 2.25, junta = D.Lim((p * 1.12 - lugar * .86 - sorte[i * 4] * .16) / .1);
            junta = junta * junta * (3 - 2 * junta);
            if (mand > 0) { double an = E[i * 4 + 2] * mand, dy0 = y - .06, dz0 = z + .34, c0 = Math.Cos(an), s0 = Math.Sin(an); y = .06 + dy0 * c0 - dz0 * s0; z = -.34 + dy0 * s0 + dz0 * c0; }
            double X = x * cy + z * sy, Y = sp * sy * x + cp * y - sp * cy * z, Z = -cp * sy * x + sp * y + cp * cy * z;
            double NX = nx * cy + nz * sy, NY = sp * sy * nx + cp * ny - sp * cy * nz, NZ = -cp * sy * nx + sp * ny + cp * cy * nz;
            double lam = Math.Pow(Math.Max(0, -.62 * NX + .55 * NY + .56 * NZ), 1.6), bo = Math.Pow(1 - D.Lim(NZ), 3) * (.35 + .85 * Math.Max(0, -.7 * NX + .7 * NY));
            double br = (.08 + .85 * lam + bo) * E[i * 4] * Math.Max(.06, Math.Min(1.7, 1 + Math.Max(-1, Math.Min(.8, E[i * 4 + 1] * .42)))) * D.Lim((NZ + .04) / .1);
            if (E[i * 4 + 3] > .5) br *= 1.45;
            br += .4 * Math.Exp(-Math.Pow((P[i * 3 + 1] - varre) / .05, 2)) * (NZ > 0 ? 1 : 0) * E[i * 4];
            if (junta < 1)
            {   // solto: uma galáxia lenta em volta do lugar do rosto
                double r = .35 + 1.0 * Math.Sqrt(sorte[i * 4 + 1]), an = sorte[i * 4 + 2] * 6.283 + tt * (.5 / (.35 + r)), ax = Math.Cos(an) * r, az = Math.Sin(an) * r;
                double gy = (sorte[i * 4 + 3] - .5) * .34 * (1.5 - r) + az * .34 - .12, solto = i % 3 == 0 ? .3 + .35 * sorte[i * 4 + 3] : .05;
                double curva = Math.Sin(junta * Math.PI) * .3;
                X = ax * (1 - junta) + X * junta + curva * (sorte[i * 4 + 2] - .5); Y = gy * (1 - junta) + Y * junta; Z = az * (1 - junta) + Z * junta;
                br = solto * (1 - junta) + br * junta + .9 * Math.Sin(junta * Math.PI);
            }
            if (br < .03) continue;
            br *= brilho;
            double k = 4.6 / Math.Max(4.6 - Z, .35) * raio, fx = mx + X * k, fy = my - Y * k; int ix = (int)fx, iy = (int)fy;
            if (ix < 1 || iy < 1 || ix >= L - 2 || iy >= A - 2) continue;
            float b = (float)Math.Min(br, 1.8), wx = (float)(fx - ix), wy = (float)(fy - iy); int o = iy * L + ix;
            float forte = Math.Max(0, b - .55f); forte = forte * forte * 1.1f;
            ca[o] += b * (1 - wx) * (1 - wy) * 1.5f; ca[o + 1] += b * wx * (1 - wy) * 1.5f; ca[o + L] += b * (1 - wx) * wy * 1.5f; ca[o + L + 1] += b * wx * wy * 1.5f;
            cb[o] += forte * (1 - wx) * (1 - wy); cb[o + 1] += forte * wx * (1 - wy); cb[o + L] += forte * (1 - wx) * wy; cb[o + L + 1] += forte * wx * wy;
            cc[(iy / 8) * cl + ix / 8] += b;
        }
        for (int v = 0; v < 2; v++) Borra(cc, cl, A / 8 + 2);
        for (int y = 0; y < A; y++)
        {
            double gy = Math.Max(0, y / 8.0 - .5); int y0 = (int)gy; float fy = (float)(gy - y0);
            for (int x = 0; x < L; x++)
            {
                double gx = Math.Max(0, x / 8.0 - .5); int x0 = (int)gx; float fx = (float)(gx - x0); int g = y0 * cl + x0, o = y * L + x;
                float glow = ((cc[g] * (1 - fx) + cc[g + 1] * fx) * (1 - fy) + (cc[g + cl] * (1 - fx) + cc[g + cl + 1] * fx) * fy) * .012f, a = Math.Min(1.25f, ca[o]) + glow, w = Math.Min(1f, cb[o]);
                int r = (int)(10 + 122 * a + 150 * w), gg = (int)(10 + 84 * a + 170 * w), bb = (int)(12 + 255 * a);
                buf[o] = (r > 255 ? 255 : r) << 16 | (gg > 255 ? 255 : gg) << 8 | (bb > 255 ? 255 : bb);
            }
        }
        img.WritePixels(new Int32Rect(0, 0, L, A), buf, L * 4, 0);
        dc.DrawImage(img.IsFrozen ? (ImageSource)img : img, new Rect(q.X, q.Y, L, A));
        var fim = new LinearGradientBrush(Color.FromArgb(0, 10, 10, 12), Color.FromArgb(255, 10, 10, 12), 0); dc.DrawRectangle(fim, null, new Rect(q.X + L - 60, q.Y, 60, A));
        for (int i = 0; i < 3 && festa >= 0; i++)
        {
            double e = (festa - i * .22) / 1.3; if (e <= 0 || e >= 1) continue;
            dc.DrawEllipse(null, D.P(D.Op(D.Cor("#A78BFF"), .55 * (1 - e)), 2), new Point(q.X + mx, q.Y + my), 90 + 170 * e, 90 + 170 * e);
        }
    }
    static void Borra(float[] a, int w, int h)
    {
        for (int y = 0; y < h; y++) { float ant = a[y * w]; for (int x = 1; x < w - 1; x++) { float eu = a[y * w + x]; a[y * w + x] = (ant + 2 * eu + a[y * w + x + 1]) / 4; ant = eu; } }
        for (int x = 0; x < w; x++) { float ant = a[x]; for (int y = 1; y < h - 1; y++) { float eu = a[y * w + x]; a[y * w + x] = (ant + 2 * eu + a[(y + 1) * w + x]) / 4; ant = eu; } }
    }
}
#endif
