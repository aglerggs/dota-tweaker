@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --uac-admin --name DotaTweaker --collect-all customtkinter main.py
echo.
echo Готово: dist\DotaTweaker.exe
pause
