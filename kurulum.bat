@echo off
cd /d "%~dp0"
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" kurulum.iss
echo.
echo Hazir: installer\iPhoneKonum-Kurulum.exe
pause
