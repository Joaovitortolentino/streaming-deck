# STREAMING DECK - instalador completo (chamado pelo INSTALAR.bat)
#  1. acha o Python 3.10+ ou instala o oficial (python.org) so para este usuario, sem admin
#  2. libera a porta 8765 no firewall (redes privadas) e oferece marcar a rede de casa como Privada
#  3. cria o atalho na Area de Trabalho e (opcional) o inicio automatico
#  4. liga o servidor e abre o editor
# -Teste: so verifica e mostra o que faria (nao instala, nao pede admin, nao cria atalhos)
param([switch]$Teste)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$PORT = 8765
$RULE = 'Streaming Deck (Wi-Fi)'

function Titulo($n, $txt) { Write-Host ''; Write-Host "[$n/4] $txt" -ForegroundColor Cyan }
function Ok($txt) { Write-Host "      OK: $txt" -ForegroundColor Green }
function Aviso($txt) { Write-Host "      ATENCAO: $txt" -ForegroundColor Yellow }
function Perguntar($txt) {
    if ($Teste) { Write-Host "      (teste) perguntaria: $txt"; return $false }
    $r = Read-Host "      $txt [S/n]"
    return ($r -eq '' -or $r -match '^[sSyY]')
}

foreach ($d in 'config', 'config\icons', 'logs', 'tools') {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory $d | Out-Null }
}

Write-Host '============================================'
Write-Host '   STREAMING DECK - instalacao'
Write-Host '============================================'

# ---------------------------------------------------------------- 1. Python
function Find-Python {
    $code = "import sys,os;assert sys.version_info>=(3,10);print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"
    $cands = @(@('py', '-3'), @('python'), @('python3'))
    foreach ($base in "$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles") {
        Get-ChildItem -Path $base -Filter 'Python3*' -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending | ForEach-Object { $cands += , @(Join-Path $_.FullName 'python.exe') }
    }
    foreach ($c in $cands) {
        $exe = $c[0]; $pre = @($c | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        try {
            $out = & $exe @pre -c $code 2>$null
            if ($LASTEXITCODE -eq 0 -and $out -and (Test-Path ($out | Select-Object -Last 1))) { return ($out | Select-Object -Last 1).Trim() }
        } catch { }
    }
    return $null
}

function Install-Python {
    # versoes com instalador classico (.exe) no python.org, da mais nova para a mais antiga
    $versoes = '3.13.17', '3.13.12'
    $arq = Join-Path $env:TEMP 'streamingdeck-python.exe'
    foreach ($v in $versoes) {
        $url = "https://www.python.org/ftp/python/$v/python-$v-amd64.exe"
        try {
            Write-Host "      Baixando Python $v do python.org (~27 MB)..."
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -UseBasicParsing $url -OutFile $arq
        } catch { Write-Host "      (versao $v indisponivel, tentando outra)"; continue }
        $sig = Get-AuthenticodeSignature $arq
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
            Remove-Item $arq -Force
            throw 'O instalador baixado nao tem a assinatura da Python Software Foundation. Instalacao cancelada.'
        }
        Write-Host '      Instalando (so para o seu usuario, sem admin). Aguarde 1-2 minutos...'
        $p = Start-Process -FilePath $arq -Wait -PassThru -ArgumentList @(
            '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=0', 'Include_test=0',
            'Include_doc=0', 'Include_tcltk=1', 'Include_pip=0', 'Shortcuts=0', 'AssociateFiles=0')
        Remove-Item $arq -Force -ErrorAction SilentlyContinue
        if ($p.ExitCode -ne 0) { throw "O instalador do Python terminou com erro ($($p.ExitCode))." }
        return
    }
    throw 'Nao foi possivel baixar o Python. Verifique a internet ou instale em python.org e rode de novo.'
}

Titulo 1 'Python'
$pyw = Find-Python
if (-not $pyw) {
    if ($Teste) { Aviso 'Python 3.10+ nao encontrado: o instalador baixaria o oficial do python.org.' }
    else {
        Install-Python
        $pyw = Find-Python
        if (-not $pyw) { throw 'Python instalado, mas nao encontrado. Feche esta janela e rode o INSTALAR.bat de novo.' }
    }
}
if ($pyw) {
    Ok $pyw
    if (-not $Teste) { [IO.File]::WriteAllText((Join-Path $Root 'config\pythonw.txt'), $pyw, $Utf8) }
}

# ---------------------------------------------------------------- 2. Rede e firewall
Titulo 2 'Rede e firewall'
$nets = @(Get-NetConnectionProfile -ErrorAction SilentlyContinue | Where-Object {
        $_.IPv4Connectivity -in 'Internet', 'LocalNetwork' -and $_.InterfaceAlias -notmatch 'vEthernet|VirtualBox|VMware|WSL|Tailscale|ZeroTier|VPN' })
$publicas = @($nets | Where-Object NetworkCategory -eq 'Public')
foreach ($n in $nets) { Write-Host ("      Rede '{0}' ({1}): {2}" -f $n.Name, $n.InterfaceAlias, $n.NetworkCategory) }
if (-not $nets) { Aviso 'Nenhuma rede conectada agora. Conecte o PC na rede de casa e rode tools\liberar_wifi.bat depois.' }

$regra = Get-NetFirewallRule -DisplayName $RULE -ErrorAction SilentlyContinue |
    Where-Object { $_.Enabled -eq 'True' -and $_.Profile -match 'Private' }
$privatizar = @()
if ($publicas) {
    Aviso "A rede '$($publicas[0].Name)' esta como PUBLICA. Nela o Windows bloqueia o celular."
    if (Perguntar 'Esta e a rede da sua casa? Marcar como Privada') { $privatizar = @($publicas.InterfaceIndex) }
}

if ($regra -and -not $privatizar) { Ok 'porta liberada no firewall (redes privadas)' }
elseif ($Teste) { Write-Host '      (teste) pediria admin para liberar a porta no firewall' }
else {
    Write-Host '      O Windows vai pedir permissao de administrador (uma vez)...'
    $args2 = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSScriptRoot\rede.ps1`"", '-Python', "`"$pyw`"")
    if ($privatizar) { $args2 += @('-Privatizar', ($privatizar -join ',')) }
    try {
        $p = Start-Process powershell -Verb RunAs -Wait -PassThru -ArgumentList $args2
        if ($p.ExitCode -eq 0) { Ok ('porta liberada no firewall' + $(if ($privatizar) { ' e rede marcada como Privada' })) }
        else { Aviso 'nao deu certo. Veja logs\rede_admin.txt e rode tools\liberar_wifi.bat depois.' }
    } catch {
        Aviso 'permissao negada. Sem isso o celular nao conecta pelo Wi-Fi. Rode tools\liberar_wifi.bat quando quiser.'
    }
}
if (-not $privatizar -and $publicas) { Aviso 'Com a rede como Publica o celular nao conecta. Mude em Configuracoes > Rede e Internet.' }

# ---------------------------------------------------------------- 3. Atalhos
Titulo 3 'Atalhos'
if ($Teste) { Write-Host '      (teste) criaria o atalho STREAMING DECK na Area de Trabalho' }
else {
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\STREAMING DECK.lnk')
    $lnk.TargetPath = Join-Path $Root 'INICIAR.bat'; $lnk.WorkingDirectory = $Root
    $lnk.IconLocation = "$env:SystemRoot\System32\shell32.dll,15"; $lnk.Save()
    Ok 'atalho STREAMING DECK na Area de Trabalho'
    $startup = [Environment]::GetFolderPath('Startup') + '\STREAMING DECK.lnk'
    if (Perguntar 'Ligar o deck sozinho quando o Windows iniciar? (usa ~25 MB de RAM parado)') {
        $lnk = $sh.CreateShortcut($startup)
        $lnk.TargetPath = 'wscript.exe'; $lnk.Arguments = "`"$Root\server\iniciar_oculto.vbs`""
        $lnk.WorkingDirectory = $Root; $lnk.Save()
        Ok 'inicio automatico ligado (desligue com DESLIGAR INICIO AUTOMATICO.bat)'
    }
}

# ---------------------------------------------------------------- 4. Ligar
Titulo 4 'Ligando o servidor'
function Ping-Deck { try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$PORT/api/ping").StatusCode -eq 200 } catch { $false } }
if ($Teste) {
    if (Ping-Deck) { Ok 'servidor ja esta rodando' } else { Write-Host '      (teste) ligaria o servidor e abriria o editor' }
} elseif ($pyw) {
    if (-not (Ping-Deck)) {
        Start-Process -FilePath $pyw -ArgumentList "`"$Root\server\server.py`"" -WorkingDirectory $Root
        for ($i = 0; $i -lt 20 -and -not (Ping-Deck); $i++) { Start-Sleep -Milliseconds 500 }
    }
    if (Ping-Deck) {
        Ok 'servidor ligado'
        Start-Process "http://localhost:$PORT/editor"
    } else { Aviso 'o servidor nao respondeu. Veja logs\server.log' }
}

Write-Host ''
Write-Host '============================================' -ForegroundColor Green
Write-Host ' Pronto! Agora, no celular:' -ForegroundColor Green
Write-Host '============================================' -ForegroundColor Green
Write-Host ' Siga o painel "Conexao Wi-Fi" do editor que abriu no navegador:'
Write-Host '  1. conecte o celular no mesmo Wi-Fi do PC;'
Write-Host '  2. faca o ajuste do Chrome (chrome://flags) mostrado no editor;'
Write-Host '  3. leia o QR code (ou digite o endereco) e informe o PIN;'
Write-Host '  4. no Chrome, menu (3 pontinhos) > Instalar app.'
