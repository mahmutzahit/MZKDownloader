@echo off
chcp 65001 >nul
title MZK Downloader - yt-dlp Guncelleyici
cd /d "%~dp0"

echo ==================================================
echo   yt-dlp motoru en son surume guncelleniyor...
echo ==================================================
echo.

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m pip install -U yt-dlp
) else if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" -m pip install -U yt-dlp
) else (
    python -m pip install -U yt-dlp
)

echo.
if %errorlevel% equ 0 (
    echo [BASARILI] yt-dlp guncellemesi tamamlandi.
) else (
    echo [HATA] Guncelleme sirasinda bir sorun olustu. Internet baglantinizi kontrol edin.
)

echo.
pause