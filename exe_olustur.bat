@echo off
chcp 65001 >nul
title MZK Downloader - EXE Derleyici
cd /d "%~dp0"

echo ==================================================
echo   MZK Downloader (.exe) derleme islemi basliyor...
echo ==================================================
echo.

if exist ".venv\Scripts\pyinstaller.exe" (
    set "PYINSTALLER=.venv\Scripts\pyinstaller.exe"
) else if exist "venv\Scripts\pyinstaller.exe" (
    set "PYINSTALLER=venv\Scripts\pyinstaller.exe"
) else (
    set "PYINSTALLER=pyinstaller"
)

if exist "ikon.ico" (
    "%PYINSTALLER%" --noconfirm --clean --onedir --windowed --name "MZK Downloader" --icon="ikon.ico" --add-data "Tools;Tools" main.py
) else (
    "%PYINSTALLER%" --noconfirm --clean --onedir --windowed --name "MZK Downloader" --add-data "Tools;Tools" main.py
)

echo.
if %errorlevel% equ 0 (
    if exist "build" rmdir /s /q "build"
    if exist "MZK Downloader.spec" del /f /q "MZK Downloader.spec"
    echo [BASARILI] Yeni surum hazir: dist\MZK Downloader\MZK Downloader.exe
    echo [TEMIZLIK] Gecici build ve spec dosyalari temizlendi.
) else (
    echo [HATA] Derleme sirasinda bir sorun olustu. Yukaridaki hata mesajini kontrol edin.
)

echo.
pause