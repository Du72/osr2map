@echo off
cd /d "%~dp0"
py -m pip install pyinstaller || goto :fail
set ICON=
if exist icon.ico set ICON=--icon=icon.ico --add-data "icon.ico;."
py -m PyInstaller --onefile --windowed --name osr2map %ICON% osr2map.py || goto :fail
echo Done. Your app is dist\osr2map.exe
pause
exit /b 0
:fail
echo Build failed. See the messages above.
pause
exit /b 1
