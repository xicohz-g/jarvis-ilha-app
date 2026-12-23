// Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
// Peças de desenho usadas pela tela do instalador: curvas, formas, texto e o boneco do Jarvis.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using System.Windows.Media;

static class D
{
    public const string Titulo = "Bahnschrift, Segoe UI", Texto = "Segoe UI";
    static readonly Dictionary<string, Geometry> geos = new Dictionary<string, Geometry>();
    static readonly Dictionary<uint, Brush> brs = new Dictionary<uint, Brush>();
    static readonly Dictionary<string, FormattedText> txts = new Dictionary<string, FormattedText>();

    // ---- curvas ----
    public static double Lim(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
    public static double Mix(double a, double b, double k) { return a + (b - a) * k; }
    /// Quanto da faixa [a, b] já passou, com freada suave no fim.
    public static double Vai(double x, double a, double b) { double k = Lim((x - a) / (b - a)); return 1 - Math.Pow(1 - k, 4); }
    public static double Liso(double x, double a, double b) { double k = Lim((x - a) / (b - a)); return k * k * (3 - 2 * k); }
    /// Mola: passa um pouco do ponto e assenta. t em segundos desde o começo.
    public static double Mola(double t) { return t <= 0 ? 0 : 1 - Math.Exp(-7.5 * t) * Math.Cos(10.5 * t); }
    public static double Sen(double t) { return Math.Sin(t * Math.PI * 2); }

    // ---- cores ----
    public static Color Cor(string h) { return (Color)ColorConverter.ConvertFromString(h); }
    public static Color Mix(Color a, Color b, double k)
    {
        k = Lim(k);
        return Color.FromArgb((byte)Mix((double)a.A, b.A, k), (byte)Mix((double)a.R, b.R, k), (byte)Mix((double)a.G, b.G, k), (byte)Mix((double)a.B, b.B, k));
    }
    public static Color Op(Color c, double o) { return Color.FromArgb((byte)(c.A * Lim(o)), c.R, c.G, c.B); }
    public static Brush B(Color c)
    {
        uint k = (uint)(c.A << 24 | c.R << 16 | c.G << 8 | c.B);
        Brush b;
        if (brs.TryGetValue(k, out b)) return b;
        if (brs.Count > 6000) brs.Clear();
        b = new SolidColorBrush(c); b.Freeze(); brs[k] = b;
        return b;
    }
    public static Brush B(string h, double o = 1) { return B(Op(Cor(h), o)); }
    public static Pen P(Color c, double w)
    {
        var p = new Pen(B(c), w) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round };
        p.Freeze(); return p;
    }
    public static Pen P(string h, double w, double o = 1) { return P(Op(Cor(h), o), w); }
    public static Brush Grad(Color a, Color b) { var g = new LinearGradientBrush(a, b, 90); g.Freeze(); return g; }
    public static Brush Grad(Color a, Color m, Color b)
    {
        var g = new LinearGradientBrush(new GradientStopCollection { new GradientStop(a, 0), new GradientStop(m, .55), new GradientStop(b, 1) }, 90);
        g.Freeze(); return g;
    }
    public static Brush Halo(Color c)
    {
        var g = new RadialGradientBrush(c, Color.FromArgb(0, c.R, c.G, c.B)); g.Freeze(); return g;
    }

    // ---- formas ----
    public static Geometry G(string d)
    {
        Geometry g;
        if (geos.TryGetValue(d, out g)) return g;
        g = Geometry.Parse(d); g.Freeze(); geos[d] = g;
        return g;
    }
    public static void Em(DrawingContext dc, double x, double y, double s, Action f, double ang = 0)
    {
        dc.PushTransform(new TranslateTransform(x, y));
        dc.PushTransform(new ScaleTransform(s, s));
        if (ang != 0) dc.PushTransform(new RotateTransform(ang));
        f();
        if (ang != 0) dc.Pop();
        dc.Pop(); dc.Pop();
    }
    public static void Some(DrawingContext dc, double o, Action f) { if (o <= .004) return; dc.PushOpacity(Lim(o)); f(); dc.Pop(); }
    public static void Caixa(DrawingContext dc, Rect r, double raio, Brush b, Pen p = null) { dc.DrawRoundedRectangle(b, p, r, raio, raio); }
    public static void Corta(DrawingContext dc, Rect r, double raio, Action f) { dc.PushClip(new RectangleGeometry(r, raio, raio)); f(); dc.Pop(); }
    public static void Sombra(DrawingContext dc, Rect r, double raio, double forca, double tam = 26, double desce = 12)
    {
        const int n = 16;
        for (int i = n; i >= 1; i--)
        {
            double k = i / (double)n, e = tam * k;
            var q = new Rect(r.X - e, r.Y - e + desce * k, r.Width + e * 2, r.Height + e * 2);
            dc.DrawRoundedRectangle(B(Color.FromArgb((byte)(255 * forca * (1 - k) * (1 - k) * .17 + .6), 0, 0, 0)), null, q, raio + e, raio + e);
        }
    }
    public static void Arco(DrawingContext dc, double x, double y, double r, double de, double quanto, Pen p)
    {
        if (quanto <= .001) return;
        if (quanto >= .999) { dc.DrawEllipse(null, p, new Point(x, y), r, r); return; }
        double a = (de - .25) * Math.PI * 2, b = a + quanto * Math.PI * 2;
        var g = new StreamGeometry();
        using (var c = g.Open())
        {
            c.BeginFigure(new Point(x + Math.Cos(a) * r, y + Math.Sin(a) * r), false, false);
            c.ArcTo(new Point(x + Math.Cos(b) * r, y + Math.Sin(b) * r), new Size(r, r), 0, quanto > .5, SweepDirection.Clockwise, true, false);
        }
        g.Freeze(); dc.DrawGeometry(null, p, g);
    }

    // ---- texto ----
    public static FormattedText F(string t, double tam, string fonte, bool forte, Color cor, double larg = 0, int linhas = 0)
    {
        string k = t + "|" + tam + fonte + forte + cor + larg;
        FormattedText f;
        if (txts.TryGetValue(k, out f)) return f;
        if (txts.Count > 500) txts.Clear();
        var tf = new Typeface(new FontFamily(fonte), FontStyles.Normal, forte ? FontWeights.SemiBold : FontWeights.Normal,
                              fonte == Titulo ? FontStretches.SemiCondensed : FontStretches.Normal);
#pragma warning disable 618
        f = new FormattedText(t, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight, tf, tam, B(cor));
#pragma warning restore 618
        if (larg > 0) { f.MaxTextWidth = larg; f.Trimming = TextTrimming.CharacterEllipsis; }
        if (linhas > 0) f.MaxLineCount = linhas;
        txts[k] = f;
        return f;
    }
    /// alinha: 0 esquerda, 1 meio, 2 direita. Devolve a altura.
    public static double T(DrawingContext dc, string t, double x, double y, double tam, Color cor, bool forte = false, int alinha = 0, double larg = 0, string fonte = Texto)
    {
        var f = F(t, tam, fonte, forte, cor, larg);
        double w = f.WidthIncludingTrailingWhitespace;
        dc.DrawText(f, new Point(alinha == 1 ? x - w / 2 : alinha == 2 ? x - w : x, y));
        return f.Height;
    }
    public static string Digita(string t, double tempo, double porSeg = 26) { int n = (int)Math.Max(0, tempo * porSeg); return n >= t.Length ? t : t.Substring(0, n); }

    // ---- ícones de traço, em 24 x 24 ----
    public static readonly Dictionary<string, string> Ic = new Dictionary<string, string> {
        { "raio", "M13 3L5 13.500H11L10 21L19 10H13Z" },
        { "estrela", "M12 3.500L14.600 9L20.500 9.700L16.200 13.800L17.300 19.800L12 16.800L6.700 19.800L7.800 13.800L3.500 9.700L9.400 9Z" },
        { "casa", "M4 11.500L12 5L20 11.500M6 10V19H18V10M10 19V14H14V19" },
        { "olho", "M2.500 12C5 7.500 8.500 5.500 12 5.500S19 7.500 21.500 12C19 16.500 15.500 18.500 12 18.500S5 16.500 2.500 12ZM12 9A3 3 0 1 1 12 15A3 3 0 1 1 12 9" },
        { "fone", "M8 3H16A2 2 0 0 1 18 5V19A2 2 0 0 1 16 21H8A2 2 0 0 1 6 19V5A2 2 0 0 1 8 3ZM11 18H13" },
        { "livro", "M4 5.500C7 4.500 10 5 12 6.500C14 5 17 4.500 20 5.500V18.500C17 17.500 14 18 12 19.500C10 18 7 17.500 4 18.500ZM12 6.500V19.500" },
        { "mic", "M12 4A3 3 0 0 1 15 7V11A3 3 0 0 1 9 11V7A3 3 0 0 1 12 4ZM6 11A6 6 0 0 0 18 11M12 17V20.500" },
        { "ok", "M5 12.500L10 17.500L19 7.500" },
        { "lupa", "M10.500 4.500A6 6 0 1 1 10.500 16.500A6 6 0 1 1 10.500 4.500M15 15L20 20" },
        { "arquivo", "M7 3.500H14L18 7.500V20.500H7ZM14 3.500V7.500H18" } };
    public static void Icone(DrawingContext dc, string nome, double x, double y, double lado, Color c, double traco = 1.9)
    {
        Em(dc, x - lado / 2, y - lado / 2, lado / 24, () => dc.DrawGeometry(null, P(c, traco), G(Ic[nome])));
    }

    // ---- o boneco: mesmo desenho de web/mascote.js, em 120 x 120 ----
    public static void Boneco(DrawingContext dc, double x, double y, double lado, string cara, double t, double boca = 0, double olharX = 0, double olharY = 0, double ang = 0)
    {
        var olho = Cor("#5CE1FF");
        dc.PushTransform(new TranslateTransform(x - lado / 2, y - lado / 2));
        dc.PushTransform(new ScaleTransform(lado / 120, lado / 120));
        dc.PushTransform(new RotateTransform(ang, 60, 90));
        bool gorro = DateTime.Now.Month == 12;
        var esc = Cor("#CBCDD0");
        if (!gorro)
        {
            dc.DrawLine(P(esc, 3.4), new Point(60, 31), new Point(60, 19));
            dc.DrawEllipse(Halo(Op(olho, .5 + .3 * Sen(t * .6))), null, new Point(60, 15), 13, 13);
            dc.DrawEllipse(B(olho), null, new Point(60, 15), 4.6, 4.6);
        }
        Caixa(dc, new Rect(4, 58, 11, 26), 5.5, B(esc)); Caixa(dc, new Rect(105, 58, 11, 26), 5.5, B(esc));
        Caixa(dc, new Rect(11, 30, 98, 82), 36, Grad(Cor("#F8F9FB"), Cor("#F2F4F7"), esc));
        Caixa(dc, new Rect(22, 44, 76, 54), 23, Grad(Cor("#2F3134"), Cor("#14161A")));
        dc.DrawGeometry(null, P(Colors.White, 5).CloneOp(.07), G("M34 50 Q60 44 86 50"));
        double pisca = cara == "repouso" || cara == "falando" ? (t % 3.7 < .13 ? .12 : 1) : 1;
        dc.PushTransform(new TranslateTransform(olharX * 5, olharY * 4));
        Action<double, Color> rosto = (gordo, c) =>
        {
            foreach (double ex in new[] { 46.0, 74.0 })
            {
                if (cara == "feliz") dc.DrawGeometry(null, P(c, 4.2 + gordo), G(ex < 60 ? "M39 73 Q46 62 53 73" : "M67 73 Q74 62 81 73"));
                else if (cara == "estrela") Em(dc, ex, 70, 1, () => dc.DrawGeometry(B(c), gordo > 0 ? P(c, gordo) : null, G("M0 -8L2.400 -2.400L8.400 -2.200L3.600 1.600L5.200 7.600L0 4.200L-5.200 7.600L-3.600 1.600L-8.400 -2.200L-2.400 -2.400Z")), 6 * Sen(t));
                else dc.DrawEllipse(B(c), null, new Point(ex, 70), 7 + gordo / 2, (7 + gordo / 2) * pisca);
            }
            if (cara == "falando" || boca > 0) { double h = 3 + 9 * boca; Caixa(dc, new Rect(54 - gordo / 2, 86 - h / 2 - gordo / 2, 12 + gordo, h + gordo), Math.Min(6, h / 2), B(c)); }
            else if (cara != "repouso") dc.DrawGeometry(null, P(c, 2.6 + gordo), G("M55 82 Q60 87 65 82"));
        };
        rosto(7, Op(olho, .13)); rosto(3.4, Op(olho, .2)); rosto(0, olho);
        dc.Pop();
        double cora = cara == "repouso" ? .35 : cara == "falando" ? .2 : .9;
        dc.DrawEllipse(B("#ff7aa8", cora), null, new Point(31, 90), 6, 3.4); dc.DrawEllipse(B("#ff7aa8", cora), null, new Point(89, 90), 6, 3.4);
        if (gorro)
        {
            dc.DrawGeometry(B("#E5383B"), null, G("M18 44 C22 18 52 4 78 8 C92 10 100 18 96 26 C104 32 104 40 102 44Z"));
            Caixa(dc, new Rect(10, 36, 100, 15), 7.5, B("#FAFAFA")); dc.DrawEllipse(B("#FAFAFA"), null, new Point(99, 25), 7.5, 7.5);
        }
        dc.Pop(); dc.Pop(); dc.Pop();
    }
    public static Pen CloneOp(this Pen p, double o) { var c = ((SolidColorBrush)p.Brush).Color; return P(Op(c, o), p.Thickness); }
}
