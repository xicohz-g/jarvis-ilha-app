// Jarvis Ilha · criado por Gabriel Yamashita (@criadoordesites) · grátis, venda proibida (veja LICENSE)
// A pasta onde ficam os dados da pessoa: a automática, a que ela já usa ou a que ela escolher. Só a Ilha usa.
#if !FREE
using System;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;

static class Pasta
{
    const string Nome = "Dados do Jarvis";

    // Quem já tem o Jarvis continua na pasta que usa. Pessoa nova: uma pasta na casa dela, fora do que o OneDrive copia.
    public static string Atual(string app)
    {
        string onde = Path.Combine(app, "onde.txt"), dentro = Path.Combine(app, "dados");
        try { if (File.Exists(onde)) { string p = File.ReadAllText(onde).Trim(); if (p != "") return p; } } catch { }
        if (File.Exists(Path.Combine(dentro, "estado.json"))) return dentro;
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), Nome);
    }

    // Pasta com outras coisas dentro ganha uma subpasta, para não misturar com os arquivos da pessoa.
    public static string Arruma(string p)
    {
        p = p.TrimEnd('\\'); if (p.EndsWith(":")) return p + "\\" + Nome;
        try { if (File.Exists(Path.Combine(p, "estado.json")) || Path.GetFileName(p) == Nome || !Directory.EnumerateFileSystemEntries(p).Any()) return p; } catch { }
        return Path.Combine(p, Nome);
    }

    public static string Curta(string p, int n) { if (p.Length <= n) return p; string f = Path.GetFileName(p), r = Path.GetPathRoot(p) + "…\\"; return f.Length + r.Length > n ? r + f.Substring(0, Math.Max(1, n - r.Length - 1)) + "…" : r + f; }
    public static bool NaNuvem(string p) { return new[] { "OneDrive", "Dropbox", "Google Drive", "Meu Drive" }.Any(x => p.IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0); }

    // A janela de escolher pasta do próprio Windows.
    public static string Escolhe(IntPtr dona)
    {
        var d = (IDialogo)new Dialogo(); uint o; d.GetOptions(out o); d.SetOptions(o | 0x20 | 0x40);       // só pastas, e que sejam de disco
        d.SetTitle("Onde o Jarvis guarda os seus dados?"); d.SetOkButtonLabel("Usar esta pasta"); if (d.Show(dona) != 0) return null;
        IItem i; d.GetResult(out i); string s; i.GetDisplayName(0x80058000, out s); return s;
    }

    [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")] class Dialogo { }
    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IItem { void BindToHandler(); void GetParent(); void GetDisplayName(uint tipo, [MarshalAs(UnmanagedType.LPWStr)] out string nome); }
    [ComImport, Guid("42F85136-DB7E-439C-85F1-E4075D135FC8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDialogo      // a ordem é a do Windows; as que não uso ficam só para guardar o lugar
    {
        [PreserveSig] int Show(IntPtr dona);
        void SetFileTypes(); void SetFileTypeIndex(); void GetFileTypeIndex(); void Advise(); void Unadvise();
        void SetOptions(uint o); void GetOptions(out uint o);
        void SetDefaultFolder(); void SetFolder(); void GetFolder(); void GetCurrentSelection(); void SetFileName(); void GetFileName();
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string s); void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string s);
        void SetFileNameLabel(); void GetResult(out IItem i);
    }
}
#endif
