@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install pyinstaller==6.22.3 || exit /b 1
".venv\Scripts\python.exe" prepare.py || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name VaultLauncher --icon vault.ico --add-data "vault.ico:." --specpath . --workpath build/portable --distpath Portable --add-data "vendor/bw.exe:vendor" --collect-all pykeepass --copy-metadata pykeepass --hidden-import argon2.low_level launcher.py || exit /b 1
