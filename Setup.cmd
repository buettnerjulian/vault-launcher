@echo off
cd /d "%~dp0"
python -m venv .venv || goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
".venv\Scripts\python.exe" prepare.py || goto error
echo Fertig. Jetzt Start.cmd oder Build.cmd ausfuehren.
pause
exit /b 0
:error
echo Installation fehlgeschlagen.
pause
exit /b 1
