# Windows 11 / PowerShell 7. No autorun registration or elevated permissions.
param([switch]$TestOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$root = Split-Path -Parent $PSScriptRoot
$entry = Join-Path $root 'agentforge.py'
$dashboard = 'http://127.0.0.1:18743/'
$python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
$icon = [System.Windows.Forms.NotifyIcon]::new()
$menu = [System.Windows.Forms.ContextMenuStrip]::new()
$context = [System.Windows.Forms.ApplicationContext]::new()
$icon.Icon = [System.Drawing.SystemIcons]::Information
$icon.Text = 'AgentForge · Observación local'
$icon.ContextMenuStrip = $menu
function Test-AgentForgeObserver {
    try {
        $state = Invoke-RestMethod -Uri ($dashboard+'data/2') -TimeoutSec 3 -MaximumRedirection 0
        return $state.mode -eq 'observación'
    } catch { return $false }
}
function Show-AgentForgeDashboard {
    if (Test-AgentForgeObserver) {
        $icon.ShowBalloonTip(3000,'Dashboard local',$dashboard,[System.Windows.Forms.ToolTipIcon]::Info)
    } else {
        $icon.ShowBalloonTip(3000,'AgentForge','Sin respuesta del observador. Comprueba el servicio local.',[System.Windows.Forms.ToolTipIcon]::Warning)
    }
}
$icon.add_DoubleClick({ Show-AgentForgeDashboard })
$menu.Items.Add('Dirección del dashboard').add_Click({ Show-AgentForgeDashboard })
$menu.Items.Add('Estado del observador').add_Click({
    $message = if (Test-AgentForgeObserver) { 'Disponible' } else { 'Inicia python -I agentforge.py resources serve desde AgentForge' }
    $icon.ShowBalloonTip(3000,'AgentForge',$message,[System.Windows.Forms.ToolTipIcon]::Info)
})
$menu.Items.Add('Detener observador').add_Click({
    & $python -I $entry resources stop
})
$menu.Items.Add('Salir del icono').add_Click({ $context.ExitThread() })
try {
    if ($TestOnly) {
        if ($menu.Items.Count -ne 4 -or -not (Test-Path -LiteralPath $entry)) { throw 'Bandeja incompleta' }
        Write-Output 'Bandeja preparada'
    } else {
        $icon.Visible = $true
        [System.Windows.Forms.Application]::Run($context)
    }
} finally {
    $icon.Visible = $false
    $icon.Dispose()
    $menu.Dispose()
    $context.Dispose()
}
