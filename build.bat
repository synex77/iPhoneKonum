@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --distpath release iPhoneKonum.spec
echo.
echo Hazir: release\iPhoneKonum\iPhoneKonum.exe
pause
