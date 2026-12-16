@echo off
cd /d "%~dp0"
if exist "Portable\Tresorsuche\Start.cmd" (
  call "Portable\Tresorsuche\Start.cmd"
  exit /b 0
)
if not exist ".venv\Scripts\pythonw.exe" (
  echo Bitte zuerst Setup.cmd ausfuehren.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -E -s launcher.py
