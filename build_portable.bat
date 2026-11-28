@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==========================================================
echo   Building Post Project Manager (Portable & Installer)
echo ==========================================================
echo.

:: Extract version from src/version.py
for /f "tokens=2 delims==" %%a in ('findstr "__version__" src\version.py') do (
    set raw_ver=%%a
    set ver=!raw_ver:"=!
    set ver=!ver: =!
)
if "!ver!"=="" set ver=1.4.0

echo Detected Version: !ver!
echo.

echo Checking requirements...
python -m pip install -r requirements.txt

echo.
echo Compiling Portable Binary with PyInstaller...
pyinstaller --noconsole --onefile ^
    --name "PostProjectManager" ^
    --distpath "dist\portable" ^
    --icon "src\ui\icons\app_icon.ico" ^
    --add-data "templates\default_template.json;templates" ^
    --add-data "src\ui\icons;src\ui\icons" ^
    --clean ^
    src\main.py

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

copy /y "dist\portable\PostProjectManager.exe" "dist\PostProjectManager_v!ver!_Portable.exe"

echo.
echo Checking for Inno Setup Compiler (iscc)...
where iscc >nul 2>nul
if %errorlevel% equ 0 (
    echo Building Windows Installer with Inno Setup...
    iscc /DAppVer="!ver!" installer\setup.iss
    if %errorlevel% equ 0 (
        echo [OK] Installer created at dist\PostProjectManager_v!ver!_Setup.exe
    )
) else (
    echo [NOTE] Inno Setup (iscc) not found on PATH. Installer skipped locally.
    echo (GitHub Actions will automatically build the Installer .exe on tag push)
)

echo.
echo ==========================================================
echo   BUILD COMPLETED!
echo   Portable:  dist\PostProjectManager_v!ver!_Portable.exe
echo ==========================================================
pause
