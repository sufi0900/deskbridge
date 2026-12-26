<#
.SYNOPSIS
    Bumps DeskBridge version, commits, tags v<Version>, and pushes to trigger GitHub Actions auto-release.
.EXAMPLE
    .\installer\Release.ps1 1.1.1
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string]$Version
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$status = git status --porcelain
if ($status) {
    throw "Working tree has uncommitted changes. Commit or stash them before running Release.ps1."
}

$tag = "v$Version"
if (git tag -l $tag) {
    throw "Tag $tag already exists."
}

# 1. Update companion/paths.py
$pathsFile = Join-Path $root 'companion\paths.py'
$pathsText = Get-Content $pathsFile -Raw
$pathsText = $pathsText -replace "APP_VERSION\s*=\s*'[^']+'", "APP_VERSION = '$Version'"
Set-Content $pathsFile -Value $pathsText -NoNewline

# 2. Update installer/deskbridge.iss
$issFile = Join-Path $root 'installer\deskbridge.iss'
$issText = Get-Content $issFile -Raw
$issText = $issText -replace '#define MyAppVersion "[^"]+"', "#define MyAppVersion `"$Version`""
Set-Content $issFile -Value $issText -NoNewline

# 3. Update README download filename reference if present
$readmeFile = Join-Path $root 'README.md'
if (Test-Path $readmeFile) {
    $readmeText = Get-Content $readmeFile -Raw
    $readmeText = $readmeText -replace 'DeskBridge-Setup-\d+\.\d+\.\d+\.exe', "DeskBridge-Setup-$Version.exe"
    Set-Content $readmeFile -Value $readmeText -NoNewline
}

git add companion/paths.py installer/deskbridge.iss README.md
git commit -m "Release $tag"
git tag -a $tag -m "DeskBridge $tag"
git push origin main
git push origin $tag

Write-Host ""
Write-Host "Pushed $tag! GitHub Actions is now building DeskBridge-Setup-$Version.exe and publishing the release."
Write-Host "Watch progress at: https://github.com/sufi0900/deskbridge/actions"
