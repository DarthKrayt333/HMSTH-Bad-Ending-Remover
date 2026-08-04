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
pyinstaller --onefile --windowed --icon=icon.ico --add-data "icon.ico;." --name "HMSTH-Bad-Ending-Remover" HMSTH_ELF_ISO_Patcher.py

echo.
echo Cleaning up temporary files...
if exist build rmdir /s /q build
if exist "HMSTH-Bad-Ending-Remover.spec" del "HMSTH-Bad-Ending-Remover.spec"
if exist __pycache__ rmdir /s /q __pycache__

echo.
echo ============================================
echo BUILD COMPLETE!
echo ============================================
echo Your EXE: dist\HMSTH-Bad-Ending-Remover.exe
echo ============================================
pause
