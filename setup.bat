@echo off
chcp 65001 >nul
title Cai Dat CocCoc Video Downloader

echo.
echo ============================================================
echo   CocCoc Video Downloader - CAI DAT
echo ============================================================
echo.

REM Kiem tra Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [LOI] Python chua duoc cai dat!
    echo.
    echo Tai Python tai: https://www.python.org/downloads/
    echo Luu y: Tick chon "Add Python to PATH" khi cai dat.
    echo.
    pause
    exit /b 1
)

echo [OK] Tim thay Python:
python --version
echo.

REM Cai dat dependencies
echo [INFO] Dang cai dat cac thu vien can thiet...
echo.
pip install -r requirements.txt

if %errorlevel% neq 0 (
    echo.
    echo [LOI] Cai dat that bai! Kiem tra ket noi internet.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   CAI DAT HOAN THANH!
echo ============================================================
echo.
echo Buoc tiep theo:
echo   1. Mo file links.txt va them cac link video
echo   2. (Tuy chon) Chinh sua config.yaml
echo   3. Double-click run.bat de bat dau tai
echo.
pause
