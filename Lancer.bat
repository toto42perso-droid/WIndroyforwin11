@echo off
cd /d "%~dp0"
if not exist "%~dp0python\python.exe" (
  echo Python portable introuvable : placez-le dans le dossier python.
  echo Voir README.md pour la preparation.
  pause
  exit /b 1
)
"%~dp0python\python.exe" "%~dp0windroy_portable\app.py"
if errorlevel 1 pause
