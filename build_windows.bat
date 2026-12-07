@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt || exit /b 1
python -m PyInstaller --clean --noconfirm --windowed --onedir --name "VAULT X" --icon app_icon.ico --add-data "app_icon.ico;." vault_x.py || exit /b 1
iscc installer.iss || exit /b 1
