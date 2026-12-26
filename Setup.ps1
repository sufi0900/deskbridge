$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA = Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
New-Item -ItemType Directory -Force $env:PC_ASSISTANT_DATA | Out-Null
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
& icacls $env:PC_ASSISTANT_DATA /inheritance:r /grant:r "${account}:(OI)(CI)F" 'SYSTEM:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not protect the data folder.' }
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    & py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 for Windows with the Python launcher, then rerun Setup.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
Write-Host 'Setup complete. Run Start.ps1. Your existing Ollama setup was not changed.'
