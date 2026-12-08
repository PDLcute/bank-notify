@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem ---- Tim ngrok ----
set NGROK=
if exist "%~dp0ngrok.exe" set NGROK="%~dp0ngrok.exe"
if not defined NGROK (where ngrok >nul 2>nul && set NGROK=ngrok)
if not defined NGROK (
  echo Chua co ngrok. Tai tai https://ngrok.com/download , giai nen ngrok.exe vao thu muc nay:
  echo %~dp0
  pause
  exit /b
)

rem ---- Dia chi co dinh (lay o ngrok.com - Domains) ----
if not exist ngrok-domain.txt (
  echo Nhap dia chi co dinh ngrok cua ban, vi du: ten-gi-do.ngrok-free.app
  set /p DOMAIN=Dia chi: 
  call echo %%DOMAIN%%> ngrok-domain.txt
)
set /p DOMAIN=<ngrok-domain.txt
set DOMAIN=%DOMAIN: =%
set DOMAIN=%DOMAIN:https://=%

echo.
echo   Dia chi nhap vao app tren dien thoai:  https://%DOMAIN%
echo.
start "ngrok - dung tat cua so nay" /min %NGROK% http --url=%DOMAIN% 8787

set PY=
where py >nul 2>nul && set PY=py
if not defined PY (python --version >nul 2>nul && set PY=python)
if not defined PY (echo Khong tim thay Python. & pause & exit /b)
%PY% server.py --open
pause
