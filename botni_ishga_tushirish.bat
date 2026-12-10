@echo off
rem Telegram botni shu kompyuterda ishga tushirish. Oyna ochiq turgan paytda bot ishlaydi.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Telegram bot

if not exist ".venv\Scripts\python.exe" (
    echo Avval ishga_tushirish.bat ni bir marta ishga tushiring.
    pause
    exit /b 1
)

set "PYTHONIOENCODING=utf-8"
".venv\Scripts\python.exe" manage.py migrate --noinput >nul
".venv\Scripts\python.exe" manage.py telegram_polling
pause
