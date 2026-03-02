@echo off
echo Compiling USB/IP GUI to the current directory...
echo.

:: Run PyInstaller and force the output to the current folder (.)
pyinstaller --onefile --noconsole --uac-admin --distpath . usbip-gui.py

echo.
echo Cleaning up temporary build files...
:: Remove the build directory silently
if exist build rmdir /s /q build
:: Remove the spec file silently
if exist usbip-gui.spec del /q usbip-gui.spec

echo.
echo Build complete! Your usbip-gui.exe is right here in this folder.
pause