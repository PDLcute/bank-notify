@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if not defined PY (python --version >nul 2>nul && set PY=python)
if not defined PY (
  echo Khong tim thay Python. Tai tai https://www.python.org/downloads/
  pause
  exit /b
)
%PY% server.py --open
pause
