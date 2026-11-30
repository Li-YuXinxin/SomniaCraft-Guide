@echo off
chcp 65001 >nul

cd /d "%~dp0"

"D:\xiazai\Python313\python.exe" build.py

echo.
pause