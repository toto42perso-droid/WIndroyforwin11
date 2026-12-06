@echo off
cd /d "%~dp0"
if not exist "%~dp0python\python.exe" (
  echo Python local absent : executez d'abord Preparer.bat.
  pause
  exit /b 1
)
"%~dp0python\python.exe" "%~dp0windroy_portable\qemu_probe.py"
if errorlevel 1 pause
