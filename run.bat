@echo off
chcp 65001 >nul
title CocCoc Video Downloader

echo.
echo ============================================================
echo   CocCoc Video Downloader - DANG CHAY
echo ============================================================
echo.

REM Kiem tra Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [LOI] Python chua duoc cai dat!
    echo Chay setup.bat truoc de cai dat.
    echo.
    pause
    exit /b 1
)

REM Kiem tra file links.txt
if not exist links.txt (
    echo [LOI] Khong tim thay file links.txt!
    echo.
    echo Tao file links.txt va them link video (moi dong 1 link).
    echo Vi du:
    echo   https://www.youtube.com/watch?v=...
    echo   https://www.facebook.com/watch?v=...
    echo.
    pause
    exit /b 1
)

REM Kiem tra requirements da cai chua
python -c "import selenium, yaml, yt_dlp" >nul 2>&1
if %errorlevel% neq 0 (
    echo [CANH BAO] Chua cai dat day du thu vien.
    echo Dang tu dong cai dat...
    echo.
    pip install -r requirements.txt
    echo.
)

REM Tao thu muc can thiet
if not exist logs mkdir logs
if not exist downloads mkdir downloads

echo [INFO] Bat dau xu ly links.txt ...
echo.

REM Chay tool voi bat ky tham so nao duoc truyen vao
python main.py %*

echo.
echo ============================================================
if %errorlevel% equ 0 (
    echo   HOAN THANH! Kiem tra thu muc downloads/
) else (
    echo   CO LOI XAY RA. Kiem tra logs/ de biet chi tiet.
)
echo ============================================================
echo.
pause
