param([ValidateSet('code','pending','approve','devices','revoke','stop','grant','tools-on','tools-off')][string]$Command='code',[string]$Id='')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not $env:PC_ASSISTANT_DATA) { $env:PC_ASSISTANT_DATA = Join-Path $env:LOCALAPPDATA 'PC-Assistant-Data' }
if ($Id) { & .\.venv\Scripts\python.exe -m companion.cli $Command $Id }
else { & .\.venv\Scripts\python.exe -m companion.cli $Command }
