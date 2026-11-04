# Controlador persistente de volume, microfone e brilho do Windows.
# Fica aberto recebendo comandos (uma linha por comando) e responde uma linha JSON.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolumeDeck {
  int f(); int g(); int h(); int i();
  int SetMasterVolumeLevelScalar(float fLevel, Guid pguidEventContext);
  int j();
  int GetMasterVolumeLevelScalar(out float pfLevel);
  int k(); int l(); int m(); int n();
  int SetMute([MarshalAs(UnmanagedType.Bool)] bool bMute, Guid pguidEventContext);
  int GetMute([MarshalAs(UnmanagedType.Bool)] out bool pbMute);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceDeck {
  int Activate(ref Guid id, int clsCtx, int activationParams, out IAudioEndpointVolumeDeck aev);
}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumeratorDeck {
  int f();
  int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDeviceDeck endpoint);
}
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class MMDeviceEnumeratorDeck { }

public static class DeckAudio {
  static IAudioEndpointVolumeDeck Ep(int flow, int role) {
    var e = new MMDeviceEnumeratorDeck() as IMMDeviceEnumeratorDeck;
    IMMDeviceDeck d = null;
    Marshal.ThrowExceptionForHR(e.GetDefaultAudioEndpoint(flow, role, out d));
    IAudioEndpointVolumeDeck v = null;
    var id = typeof(IAudioEndpointVolumeDeck).GUID;
    Marshal.ThrowExceptionForHR(d.Activate(ref id, 23, 0, out v));
    return v;
  }
  // flow: 0 = saida (alto-falante), 1 = entrada (microfone) | role: 0 = console, 1 = multimidia, 2 = comunicacao
  public static int GetVol() { float f; Ep(0, 1).GetMasterVolumeLevelScalar(out f); return (int)Math.Round(f * 100); }
  public static int SetVol(int p) {
    p = Math.Max(0, Math.Min(100, p));
    var v = Ep(0, 1);
    v.SetMasterVolumeLevelScalar(p / 100f, Guid.Empty);
    if (p > 0) v.SetMute(false, Guid.Empty);
    return p;
  }
  public static bool GetMute() { bool m; Ep(0, 1).GetMute(out m); return m; }
  public static void SetMute(bool m) { Ep(0, 1).SetMute(m, Guid.Empty); }
  public static bool MicMuted() { bool m; Ep(1, 0).GetMute(out m); return m; }
  public static void SetMic(bool mute) {
    foreach (int role in new int[] { 0, 2 }) { try { Ep(1, role).SetMute(mute, Guid.Empty); } catch { } }
  }
}
"@

function Get-Bright {
  (Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Select-Object -First 1).CurrentBrightness
}
function Set-Bright([int]$v) {
  $v = [Math]::Max(0, [Math]::Min(100, $v))
  $m = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Select-Object -First 1
  Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = [uint32]1; Brightness = [byte]$v } | Out-Null
  return $v
}

while ($true) {
  $line = [Console]::In.ReadLine()
  if ($null -eq $line) { break }
  $p = $line.Trim().Split(' ')
  $out = @{}
  try {
    switch ($p[0]) {
      'vol'    { [void][DeckAudio]::SetVol([DeckAudio]::GetVol() + [int]$p[1]) }
      'mute'   { [DeckAudio]::SetMute(-not [DeckAudio]::GetMute()) }
      'mic'    {
        if ($p[1] -eq 'toggle') { [DeckAudio]::SetMic(-not [DeckAudio]::MicMuted()) }
        else { [DeckAudio]::SetMic($p[1] -eq 'off') }
      }
      'bright' { $out.bright = Set-Bright ((Get-Bright) + [int]$p[1]) }
    }
  } catch { $out.err = $_.Exception.Message }
  try { $out.vol = [DeckAudio]::GetVol(); $out.mute = [DeckAudio]::GetMute() } catch { }
  try { $out.mic = -not [DeckAudio]::MicMuted() } catch { }
  if ($p[0] -eq 'state') { try { $out.bright = Get-Bright } catch { } }
  [Console]::Out.WriteLine(($out | ConvertTo-Json -Compress))
  [Console]::Out.Flush()
}
