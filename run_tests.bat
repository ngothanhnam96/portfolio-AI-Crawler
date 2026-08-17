@echo off
chcp 65001 >nul
title Run Tests

cd /d "%~dp0"

echo.
echo ============================================================
echo   CocCoc Crawler - CHAY TESTS
echo ============================================================
echo.

REM Dùng venv Python 3.10 nếu có
if exist env\Scripts\python.exe (
    set PYTHON=env\Scripts\python.exe
    set PIP=env\Scripts\pip.exe
    echo [OK] Dùng env Python 3.10
) else (
    set PYTHON=python
    set PIP=pip
    echo [WARN] Không tìm thấy env\, dùng Python hệ thống
)

REM Cài pytest nếu chưa có
%PYTHON% -m pytest --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Đang cài pytest...
    %PIP% install -q pytest pytest-cov
)

echo.
echo [1] Unit tests (không cần mạng)
echo ─────────────────────────────────
%PYTHON% -m pytest tests/unit -v --tb=short
set UNIT_EXIT=%errorlevel%

echo.
echo [2] Integration tests (cần mạng)
echo ─────────────────────────────────
%PYTHON% -m pytest tests/integration -v --tb=short -m integration
set INT_EXIT=%errorlevel%

echo.
echo ============================================================
if %UNIT_EXIT% equ 0 (echo   Unit tests      : PASS) else (echo   Unit tests      : FAIL)
if %INT_EXIT% equ 0  (echo   Integration     : PASS) else (echo   Integration     : FAIL)
echo ============================================================
echo.

REM Coverage report
echo [INFO] Generating coverage report...
%PYTHON% -m pytest tests/unit --cov=crawler --cov-report=term-missing -q 2>nul

echo.
pause
