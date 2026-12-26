@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Test-Readiness.ps1"
exit /b %errorlevel%
