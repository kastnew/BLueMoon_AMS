@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PY_CMD="
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 --version >nul 2>nul
    if %errorlevel%==0 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    where python >nul 2>nul
    if %errorlevel%==0 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [LOI] Khong tim thay Python 3.10+ tren may.
    echo Vui long tai va cai dat Python tu https://www.python.org/downloads/ ^(nho tick "Add Python to PATH"^).
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Dang tao moi truong ao Python ^(.venv^)...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [LOI] Khong the tao moi truong ao .venv.
        pause
        exit /b 1
    )
)

echo [2/3] Dang kiem tra va cai dat thu vien phu thuoc...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo [LOI] Cai dat thu vien that bai. Kiem tra ket noi mang hoac thu chay lai.
    pause
    exit /b 1
)

echo [3/3] Khoi dong ung dung Web BlueMoon AMS...
".venv\Scripts\python.exe" run.py
pause
