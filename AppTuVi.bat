@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title AppTuVi
rem Khi tu cap nhat: cho ban cu tat han roi moi cai thu vien / mo lai
if /i "%~1"=="restart" ping -n 5 127.0.0.1 >nul

rem =====================================================================
rem  AppTuVi - chi can bam dup file nay.
rem  Lan dau: tu cai Python va thu vien. Sau do mo trang quan tri tren trinh duyet.
rem  Moi thao tac (tai khoan, proxy, dang nhap TikTok, tao video, cai dat) lam tren trang quan tri.
rem =====================================================================

rem ---------- 1. Tim Python 3.10 - 3.13 ----------
set "PYEXE="
for %%V in (3.11 3.12 3.10 3.13) do (
    if not defined PYEXE (
        for /f "delims=" %%P in ('py -%%V -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
    )
)
if not defined PYEXE (
    for /f "delims=" %%P in ('python -c "import sys;v=sys.version_info[:2];(3,10)<=v<=(3,13) and print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
)
if not defined PYEXE if exist "%LocalAppData%\Programs\Python\Python311\python.exe" set "PYEXE=%LocalAppData%\Programs\Python\Python311\python.exe"
if exist ".venv\Scripts\python.exe" goto :have_venv
if defined PYEXE goto :have_python

echo.
echo Chua co Python. Dang tu cai Python 3.11, can Internet...
winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
    set "PYEXE=%LocalAppData%\Programs\Python\Python311\python.exe"
    goto :have_python
)
echo.
echo Khong tu cai duoc Python.
echo Hay cai Python 3.11 tu trang vua mo, nho tick "Add Python to PATH",
echo roi bam lai file AppTuVi.bat.
start "" "https://www.python.org/downloads/release/python-3119/"
pause
exit /b 1

:have_python
rem ---------- 2. Moi truong rieng ----------
echo.
echo [Cai dat 1/2] Tao moi truong Python...
"%PYEXE%" -m venv .venv
if errorlevel 1 goto :fail

:have_venv
set "VPY=%~dp0.venv\Scripts\python.exe"
set "VPYW=%~dp0.venv\Scripts\pythonw.exe"
fc /b requirements.txt ".venv\req_installed.txt" >nul 2>&1
if not errorlevel 1 goto :start
echo.
echo [Cai dat 2/2] Cai thu vien - lan dau mat 5 den 10 phut, dung tat cua so nay...
"%VPY%" -m pip install --upgrade pip
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
"%VPY%" -m playwright install chromium
copy /y requirements.txt ".venv\req_installed.txt" >nul

:start
rem ---------- 3. Mo trang quan tri (chay nen, khong can cua so nay) ----------
if /i "%~1"=="auto" goto :start_auto
if /i "%~1"=="restart" goto :start_restart
start "" "%VPYW%" -m tuvi.web
exit /b 0

:start_auto
start "" "%VPYW%" -m tuvi.web --auto --no-browser
exit /b 0

:start_restart
start "" "%VPYW%" -m tuvi.web --restart --no-browser
exit /b 0

:fail
echo.
echo Co loi khi cai dat. Kiem tra Internet roi bam lai file AppTuVi.bat.
echo Neu van loi, gui noi dung cua so nay de duoc ho tro.
pause
exit /b 1
