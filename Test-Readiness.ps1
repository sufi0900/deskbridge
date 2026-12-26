$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run Setup.ps1 first.' }
$data = if ($env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA } else { Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
$report = Join-Path $data 'Diagnostics\readiness-3.20.json'
Write-Host 'Read-only readiness checks. Keep Start.ps1 running in another window.'
& $python -m companion.preflight --data $data --output $report
$code = $LASTEXITCODE
Write-Host 'This checks local readiness only. Complete the Stage 5 device checklist separately.'
exit $code
