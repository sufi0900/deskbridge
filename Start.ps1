$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA = Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
$config = Join-Path $env:PC_ASSISTANT_DATA 'connection.json'
if (Test-Path $config) { $env:PC_ASSISTANT_ORIGINS = (Get-Content $config -Raw | ConvertFrom-Json).origins -join ',' }
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run Setup.ps1 first.' }
$health = $null
try { $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 3 } catch { }
if ($health -and $health.status -eq 'online' -and $health.phase -eq 3) {
    if ($health.release -eq '3.20') {
        Write-Host 'PC Assistant v3.20 is already running. Use the existing instance.'
        return
    }
    throw "PC Assistant v$($health.release) is already running. End the PC Assistant scheduled task or stop its terminal before restarting this release."
}
$listener = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
if ($listener) { throw 'Port 8765 is occupied. Check the running PC Assistant task or existing terminal. This script will not stop an unknown process.' }
Write-Host 'PC Assistant: http://127.0.0.1:8765 - leave this window open. Ctrl+C stops it.'
& .\.venv\Scripts\python.exe -m companion.run
if ($LASTEXITCODE -ne 0) { throw 'PC Assistant stopped with an error. Review the message above.' }
