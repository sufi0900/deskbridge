$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$extensionId = Read-Host 'Paste the 32-letter extension ID shown in chrome://extensions'
if ($extensionId -notmatch '^[a-p]{32}$') { throw 'Invalid Chrome extension ID.' }
$data = if ($env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA } else { Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
if (-not (Test-Path "$data\owner.key") -or -not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run Setup.ps1 and start PC Assistant first.' }
$installer = Join-Path $PSScriptRoot 'companion\install_extension.py'
& .\.venv\Scripts\python.exe $installer $extensionId $PSScriptRoot $data
if ($LASTEXITCODE -ne 0) { throw 'Extension registration failed.' }
Write-Host 'Bridge registered for this Windows user. Other profile registrations were preserved. Start PC Assistant, reload your website, then click the extension icon to enable that tab.'
