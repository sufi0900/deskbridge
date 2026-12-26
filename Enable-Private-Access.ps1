$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$state = & tailscale status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $state.BackendState -ne 'Running') { throw 'Install Tailscale and sign in on the PC first.' }
$dns = $state.Self.DNSName.TrimEnd('.')
if (-not $dns) { throw 'Tailscale device DNS name unavailable.' }
$origins = @('http://127.0.0.1:8765','http://localhost:8765',"https://$dns")
if (-not $env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA = Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
New-Item -ItemType Directory -Force $env:PC_ASSISTANT_DATA | Out-Null
@{origins=$origins} | ConvertTo-Json | Set-Content (Join-Path $env:PC_ASSISTANT_DATA 'connection.json')
& tailscale serve --bg http://127.0.0.1:8765
if ($LASTEXITCODE -ne 0) { throw 'Tailscale Serve setup failed. Follow its HTTPS setup instructions.' }
Write-Host "Restart Start.ps1, then open https://$dns on your phone with Tailscale connected."
Write-Host 'This uses private Serve, not public Funnel. App pairing remains required.'
