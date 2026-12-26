<#
.SYNOPSIS
    Builds DeskBridge.exe, DeskBridgeNativeHost.exe, and DeskBridge-Setup-<version>.exe.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$venv = Join-Path $root '.build-venv'
$py = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $py)) {
    Write-Host 'Creating build virtual environment (.build-venv)...'
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required to build DeskBridge.' }
}

Write-Host 'Installing runtime and build dependencies...'
& $py -m pip install --upgrade pip | Out-Null
& $py -m pip install -r requirements.txt -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency install failed.' }

Write-Host 'Generating Windows .ico asset & PE version metadata...'
& $py installer\make_icon.py
& $py installer\make_version_info.py
if ($LASTEXITCODE -ne 0) { throw 'Icon/metadata generation failed.' }

Write-Host 'Running PyInstaller...'
& $py -m PyInstaller --noconfirm --clean installer\deskbridge.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }

$iscc = @(
    'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    'C:\Program Files\Inno Setup 6\ISCC.exe',
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) {
    Write-Warning 'Inno Setup 6 (ISCC.exe) not found. Portable bundle built in dist\DeskBridge\.'
    Write-Host 'Install Inno Setup 6 with: winget install --id JRSoftware.InnoSetup --exact'
    exit 0
}

Write-Host "Compiling Windows installer with $iscc..."
& $iscc installer\deskbridge.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup compilation failed.' }

$setupExe = Get-ChildItem (Join-Path $PSScriptRoot 'Output\DeskBridge-Setup-*.exe') | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Write-Host "SUCCESS! Installer created: $($setupExe.FullName)"
