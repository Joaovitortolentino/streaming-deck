# Lista os programas do Menu Iniciar (inclui apps da Microsoft Store) em JSON.
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$sh = New-Object -ComObject WScript.Shell
$lnk = @{}
$dirs = @(
  "$env:ProgramData\Microsoft\Windows\Start Menu\Programs",
  "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
)
foreach ($d in $dirs) {
  Get-ChildItem -LiteralPath $d -Recurse -Filter *.lnk | ForEach-Object {
    $t = $sh.CreateShortcut($_.FullName).TargetPath
    if ($t -and $t.ToLower().EndsWith('.exe')) { $lnk[$_.BaseName] = $t }
  }
}
$out = @(Get-StartApps | ForEach-Object {
  $exe = ''
  if ($lnk.ContainsKey($_.Name)) { $exe = $lnk[$_.Name] }
  elseif ($_.AppID -match '^[A-Za-z]:\\.*\.exe$') { $exe = $_.AppID }
  [pscustomobject]@{ name = $_.Name; appid = $_.AppID; exe = $exe }
})
ConvertTo-Json -InputObject $out -Compress
