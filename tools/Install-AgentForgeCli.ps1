# Lanzador por usuario para PowerShell y cmd. No modifica PATH.
param([string]$Directory=(Join-Path $HOME '.local\bin'))
$ErrorActionPreference='Stop'
$entry=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\agentforge.py')).Path
$python=(Get-Command python -CommandType Application|Select-Object -First 1).Source
$launch=Join-Path $Directory 'agentforge.cmd'
$content="@echo off`r`n`"$python`" -I -X utf8 `"$entry`" %*`r`n"
if(Test-Path -LiteralPath $launch) {
    if([IO.File]::ReadAllText($launch) -ne $content){throw 'Ya existe un lanzador distinto en la ruta elegida.'}
} else {
    if(Get-Command agentforge -ErrorAction SilentlyContinue){throw 'Ya hay un comando agentforge en PATH.'}
    [void][IO.Directory]::CreateDirectory($Directory)
    $stream=[IO.File]::Open($launch,'CreateNew','Write','None')
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes($content)
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
}
Write-Output $launch
if(-not (Get-Command agentforge -ErrorAction SilentlyContinue)) {
    Write-Warning 'La carpeta elegida no figura en PATH. Usa la ruta completa del lanzador.'
}
