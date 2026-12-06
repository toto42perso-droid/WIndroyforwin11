@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" -X86
if errorlevel 1 echo La preparation 32 bits a echoue. Voir le message ci-dessus.
pause
