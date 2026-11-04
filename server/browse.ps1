param([string]$Kind = 'file')
# Abre a janela do Windows para escolher um programa/arquivo ou uma pasta.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
$owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true; ShowInTaskbar = $false; WindowState = 'Minimized' }
$owner.Show(); $owner.Hide()
if ($Kind -eq 'folder') {
  $d = New-Object System.Windows.Forms.FolderBrowserDialog
  $d.Description = 'Escolha a pasta para o atalho'
  if ($d.ShowDialog($owner) -eq 'OK') { $d.SelectedPath }
} else {
  $d = New-Object System.Windows.Forms.OpenFileDialog
  $d.Title = 'Escolha o programa ou arquivo'
  $d.Filter = 'Programas e atalhos (*.exe;*.lnk;*.bat;*.cmd)|*.exe;*.lnk;*.bat;*.cmd|Todos os arquivos (*.*)|*.*'
  $d.DereferenceLinks = $false
  if ($d.ShowDialog($owner) -eq 'OK') { $d.FileName }
}
$owner.Dispose()
