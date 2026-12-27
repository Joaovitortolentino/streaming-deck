# STREAMING DECK - parte da instalacao que precisa de administrador (roda elevado).
# Libera a porta 8765 so em redes PRIVADAS e, se pedido, marca a rede de casa como Privada.
param([string]$Privatizar = '', [string]$Python = '')

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $Root 'logs\rede_admin.txt'
$RULE = 'Streaming Deck (Wi-Fi)'
"==== $(Get-Date)" | Out-File $log -Encoding utf8
try {
    foreach ($idx in ($Privatizar -split ',' | Where-Object { $_ })) {
        Set-NetConnectionProfile -InterfaceIndex ([int]$idx) -NetworkCategory Private
        "rede $idx marcada como Privada" | Out-File $log -Append -Encoding utf8
    }
    Get-NetFirewallRule -DisplayName $RULE -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName $RULE -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 `
        -Profile Private -Description 'Celular do Streaming Deck (so redes privadas)' | Out-Null
    "regra '$RULE' criada (TCP 8765, Privada)" | Out-File $log -Append -Encoding utf8

    # Se alguem clicou "Cancelar" no aviso do firewall, o Windows cria regras que BLOQUEIAM o Python,
    # e bloqueio vence liberacao. Remove so os bloqueios desse pythonw.exe em redes privadas.
    if ($Python -and (Test-Path $Python)) {
        $alvos = @($Python, (Join-Path (Split-Path $Python) 'python.exe'))
        Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue |
            Where-Object { $alvos -contains $_.Program } | Get-NetFirewallRule |
            Where-Object { $_.Action -eq 'Block' -and $_.Direction -eq 'Inbound' -and $_.Profile -match 'Private|Any' } |
            ForEach-Object { "removido bloqueio: $($_.DisplayName) [$($_.Profile)]" | Out-File $log -Append -Encoding utf8; Remove-NetFirewallRule -Name $_.Name }
    }
    'ok' | Out-File $log -Append -Encoding utf8
    exit 0
} catch {
    "ERRO: $_" | Out-File $log -Append -Encoding utf8
    exit 1
}
