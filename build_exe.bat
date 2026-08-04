@echo off
echo ============================================
echo Building HMSTH Bad Ending Remover EXE
echo ============================================
echo.

if not exist icon.ico (
    echo ERROR: icon.ico not found in this folder!
    echo Please put your custom icon here first.
    pause
    exit /b 1
)

if not exist HMSTH_ELF_ISO_Patcher.py (
    echo ERROR: HMSTH_ELF_ISO_Patcher.py not found!
    pause
    exit /b 1
)

echo Building EXE with icon...
pyinstaller --onefile --windowed --icon=icon.ico --add-data "icon.ico;." --name "HMSTH_ELF_ISO_BIN_Patcher" HMSTH_ELF_ISO_Patcher.py

echo.
echo Cleaning up temporary files...
if exist build rmdir /s /q build
if exist "HMSTH_ELF_ISO_BIN_Patcher.spec" del "HMSTH_ELF_ISO_BIN_Patcher.spec"
if exist __pycache__ rmdir /s /q __pycache__

echo.
echo ============================================
echo BUILD COMPLETE!
echo ============================================
echo Your EXE: dist\HMSTH_ELF_ISO_BIN_Patcher.exe
echo ============================================
pause