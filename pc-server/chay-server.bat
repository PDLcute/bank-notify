@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo Chua cai Python. Tai tai https://www.python.org/downloads/ va tick "Add python.exe to PATH". & pause & exit /b)
python server.py --open
pause
