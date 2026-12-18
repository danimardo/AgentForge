param(
 [Parameter(Mandatory)][ValidateSet('enable','disable','status')][string]$Action,
 [string]$Root = (Get-Location).Path
)
$ErrorActionPreference='Stop'
$rootPath=(Resolve-Path -LiteralPath $Root).Path
$folder=Join-Path $rootPath '.local/arnes'
$guard=Join-Path $folder 'guardia-e2e.ps1'
$reporter=Join-Path $PSScriptRoot 'agentforge.cjs'
$start='# AgentForge Playwright BEGIN'
$end='# AgentForge Playwright END'
$bytes=[IO.File]::ReadAllBytes($guard)
$utf8=[Text.UTF8Encoding]::new($false,$true)
$original=$utf8.GetString($bytes)
$pattern='(?ms)^# AgentForge Playwright BEGIN\r?\n.*?^# AgentForge Playwright END\r?\n'
$enabled=[regex]::IsMatch($original,$pattern)
if($Action -eq 'status'){ if($enabled){'Activo'}else{'Inactivo'};return }
if($enabled -eq ($Action -eq 'enable')){ 'Sin cambios';return }
if($Action -eq 'enable'){
 git -C $rootPath check-ignore -q -- .local/arnes/guardia-e2e.ps1
 if($LASTEXITCODE -ne 0){throw 'Se requiere una guardia local ignorada por Git.'}
 $line="& (Join-Path `$PSScriptRoot 'guardia-cargo.ps1') -Playwright -Fase verificacion -PwArgs `$args"
 if($original.Contains($start) -or !$original.Contains($line) -or
    ($original.TrimStart([char]0xfeff) -split '\r?\n' | Where-Object {$_ -and $_ -notmatch '^#' -and $_ -ne $line -and $_ -ne 'exit $LASTEXITCODE'})){
    throw 'Guardia incompatible. No se ha modificado.'
 }
 $code=(@(
    $start
    ('$afReporter='''+$reporter.Replace("'","''")+'''')
    'if (!$env:PW_TEST_REPORTER -and !$env:AGENTFORGE_PW_OFF -and (Test-Path -LiteralPath $afReporter -PathType Leaf) -and ($args -notcontains "--list")) {'
    '    $env:PW_TEST_REPORTER=$afReporter'
    '}'
    $end
    ''
 ) -join "`r`n")
 $next=$original.Replace($line,$code+$line)
}else{
 $next=[regex]::Replace($original,$pattern,'')
}
$temp=Join-Path $folder ([guid]::NewGuid().ToString()+'.tmp')
try{
 [IO.File]::WriteAllBytes($temp,$utf8.GetBytes($next))
 if([IO.File]::ReadAllText($guard) -cne $original.TrimStart([char]0xfeff)){throw 'La guardia ha cambiado.'}
 [IO.File]::Replace($temp,$guard,($temp+'.bak'))
}finally{
 if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp}
}
"Guardia actualizada. Respaldo $temp.bak"
