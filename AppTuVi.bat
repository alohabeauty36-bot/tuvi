@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title AppTuVi - Video tu vi tu dong

rem =====================================================================
rem  AppTuVi - chi can bam dup file nay.
rem  Lan dau: tu cai Python, thu vien, dien danh sach tai khoan, dang nhap TikTok.
rem  Cac lan sau: hien menu, sau 15 giay tu chay che do tu dong.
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
rem ---------- 2. Moi truong rieng + thu vien ----------
if exist ".venv\Scripts\python.exe" goto :have_venv
echo.
echo [Cai dat 1/3] Tao moi truong Python...
"%PYEXE%" -m venv .venv
if errorlevel 1 goto :fail

:have_venv
set "VPY=%~dp0.venv\Scripts\python.exe"
fc /b requirements.txt ".venv\req_installed.txt" >nul 2>&1
if not errorlevel 1 goto :have_libs
echo.
echo [Cai dat 2/3] Cai thu vien - lan dau mat 5 den 10 phut...
"%VPY%" -m pip install --upgrade pip
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
"%VPY%" -m playwright install chromium
copy /y requirements.txt ".venv\req_installed.txt" >nul

:have_libs
rem ---------- 3. Danh sach tai khoan TikTok ----------
if exist "accounts.yaml" goto :have_accounts
copy /y accounts.example.yaml accounts.yaml >nul
echo.
echo [Cai dat 3/3] Dien danh sach tai khoan TikTok vao file vua mo trong Notepad.
echo Moi tai khoan 1 khoi "- name: ...". Co proxy thi dien vao dong proxy.
echo Luu file bang Ctrl+S roi DONG Notepad de tiep tuc.
start /wait notepad accounts.yaml

:have_accounts
rem Dang nhap lan luot cac tai khoan chua dang nhap
"%VPY%" run.py login --missing
if not errorlevel 1 goto :ready
echo.
echo File accounts.yaml co loi, xem dong bao loi o tren. Hay sua lai cho dung mau.
pause
start /wait notepad accounts.yaml
goto :have_accounts

:ready
if /i "%~1"=="auto" goto :serve

rem ---------- 4. Menu ----------
:menu
cls
echo ==========================================================
echo                 APPTUVI - VIDEO TU VI TU DONG
echo ==========================================================
echo.
"%VPY%" run.py accounts 2>nul
echo.
echo   1. Chay tu dong: lam video + dang TikTok gio vang  [mac dinh]
echo   2. Lam thu 1 video ngay bay gio
echo   3. Xem hang doi video
echo   4. Sua danh sach tai khoan / proxy
echo   5. Dang nhap lai 1 tai khoan TikTok
echo   6. Kiem tra proxy
echo   7. Bat / tat tu chay khi mo may tinh
echo   8. Thoat
echo.
echo   Khong chon gi thi sau 15 giay se tu chay muc 1.
echo.
choice /c 12345678 /t 15 /d 1 /n /m "  Chon so: "
set "SEL=%errorlevel%"
if "%SEL%"=="1" goto :serve
if "%SEL%"=="2" goto :make
if "%SEL%"=="3" goto :list
if "%SEL%"=="4" goto :edit_accounts
if "%SEL%"=="5" goto :login
if "%SEL%"=="6" goto :proxytest
if "%SEL%"=="7" goto :autostart
exit /b 0

:serve
cls
echo Dang chay tu dong. De cua so nay mo, may khong duoc ngu - Sleep.
echo Nhan Ctrl+C de dung.
echo.
"%VPY%" run.py serve
pause
goto :menu

:make
"%VPY%" run.py make ngay
start "" "%~dp0output\thu_cong"
pause
goto :menu

:list
"%VPY%" run.py list
pause
goto :menu

:edit_accounts
start /wait notepad accounts.yaml
goto :have_accounts

:login
"%VPY%" run.py login
pause
goto :menu

:proxytest
"%VPY%" run.py proxy-test
pause
goto :menu

:autostart
set "LNK=%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\AppTuVi.lnk"
if exist "%LNK%" goto :autostart_off
set "APPBAT=%~f0"
set "APPDIR=%~dp0"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=$env:APPBAT; $s.Arguments='auto'; $s.WorkingDirectory=$env:APPDIR; $s.Save()"
echo Da BAT tu chay khi mo may tinh.
pause
goto :menu

:autostart_off
del "%LNK%"
echo Da TAT tu chay khi mo may tinh.
pause
goto :menu

:fail
echo.
echo Co loi khi cai dat. Kiem tra Internet roi bam lai file AppTuVi.bat.
echo Neu van loi, gui noi dung cua so nay de duoc ho tro.
pause
exit /b 1
