param(
  [Parameter(Mandatory = $true)][string]$Target,
  [Parameter(Mandatory = $true)][string]$Out,
  [int]$Size = 256
)
# Extrai o icone real (alta resolucao, com transparencia) de um programa, atalho, pasta ou app da Store.
$ErrorActionPreference = 'Stop'
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @"
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public static class DeckIcon2 {
  [StructLayout(LayoutKind.Sequential)]
  public struct SIZE { public int cx; public int cy; }

  [StructLayout(LayoutKind.Sequential)]
  public struct BITMAP { public int bmType; public int bmWidth; public int bmHeight; public int bmWidthBytes; public ushort bmPlanes; public ushort bmBitsPixel; public IntPtr bmBits; }

  [StructLayout(LayoutKind.Sequential)]
  public struct BITMAPINFOHEADER {
    public int biSize; public int biWidth; public int biHeight; public short biPlanes; public short biBitCount;
    public int biCompression; public int biSizeImage; public int biXPelsPerMeter; public int biYPelsPerMeter; public int biClrUsed; public int biClrImportant;
  }

  [ComImport, Guid("bcc18b79-ba16-442f-80c4-8a59c30c463b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IShellItemImageFactory {
    [PreserveSig] int GetImage(SIZE size, int flags, out IntPtr phbm);
  }

  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHCreateItemFromParsingName(string pszPath, IntPtr pbc,
    [MarshalAs(UnmanagedType.LPStruct)] Guid riid,
    [MarshalAs(UnmanagedType.Interface)] out IShellItemImageFactory ppv);

  [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr hObject);
  [DllImport("gdi32.dll")] static extern int GetObject(IntPtr h, int c, out BITMAP bm);
  [DllImport("gdi32.dll")] static extern int GetDIBits(IntPtr hdc, IntPtr hbm, uint start, uint lines, [Out] byte[] bits, ref BITMAPINFOHEADER bi, uint usage);
  [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr hwnd);
  [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr hwnd, IntPtr hdc);

  public static void Save(string target, string outPath, int size) {
    IShellItemImageFactory f;
    SHCreateItemFromParsingName(target, IntPtr.Zero, typeof(IShellItemImageFactory).GUID, out f);
    SIZE s = new SIZE(); s.cx = size; s.cy = size;
    IntPtr hbm;
    int hr = f.GetImage(s, 0x4 | 0x1, out hbm); // SIIGBF_ICONONLY | SIIGBF_BIGGERSIZEOK
    if (hr != 0) Marshal.ThrowExceptionForHR(hr);
    try {
      BITMAP bm;
      GetObject(hbm, Marshal.SizeOf(typeof(BITMAP)), out bm);
      int w = bm.bmWidth, h = Math.Abs(bm.bmHeight);
      byte[] buf = new byte[w * h * 4];
      BITMAPINFOHEADER bi = new BITMAPINFOHEADER();
      bi.biSize = Marshal.SizeOf(typeof(BITMAPINFOHEADER));
      bi.biWidth = w; bi.biHeight = -h; bi.biPlanes = 1; bi.biBitCount = 32; bi.biCompression = 0;
      IntPtr hdc = GetDC(IntPtr.Zero);
      try { GetDIBits(hdc, hbm, 0, (uint)h, buf, ref bi, 0); } finally { ReleaseDC(IntPtr.Zero, hdc); }

      bool hasAlpha = false;
      for (int i = 3; i < buf.Length; i += 4) if (buf[i] != 0) { hasAlpha = true; break; }
      if (!hasAlpha) for (int i = 3; i < buf.Length; i += 4) buf[i] = 255;

      // limites do conteudo nao transparente (remove a "moldura" vazia de icones pequenos)
      int minX = w, minY = h, maxX = -1, maxY = -1;
      for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++)
          if (buf[(y * w + x) * 4 + 3] > 8) {
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }
      if (maxX < 0) { minX = 0; minY = 0; maxX = w - 1; maxY = h - 1; }

      GCHandle pin = GCHandle.Alloc(buf, GCHandleType.Pinned);
      try {
        using (Bitmap src = new Bitmap(w, h, w * 4, PixelFormat.Format32bppPArgb, pin.AddrOfPinnedObject())) {
          int cw = maxX - minX + 1, ch = maxY - minY + 1;
          int side = Math.Max(cw, ch);
          int pad = (int)(side * 0.04);
          int canvas = side + pad * 2;
          using (Bitmap outBmp = new Bitmap(canvas, canvas, PixelFormat.Format32bppArgb))
          using (Graphics g = Graphics.FromImage(outBmp)) {
            g.Clear(Color.Transparent);
            g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
            g.DrawImage(src,
              new Rectangle(pad + (side - cw) / 2, pad + (side - ch) / 2, cw, ch),
              new Rectangle(minX, minY, cw, ch), GraphicsUnit.Pixel);
            outBmp.Save(outPath, ImageFormat.Png);
          }
        }
      } finally { pin.Free(); }
    } finally { DeleteObject(hbm); }
  }
}
"@
[DeckIcon2]::Save($Target, $Out, $Size)
