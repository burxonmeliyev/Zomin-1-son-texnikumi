@echo off
rem Telegram botni shu kompyuterda ishga tushirish. Oyna ochiq turgan paytda bot ishlaydi.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Telegram bot

set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
set "PYTHONHOME="
set "PYTHONPATH="

set "PY=python\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Avval ishga_tushirish.bat ni bir marta ishga tushiring.
    pause
    exit /b 1
)

"%PY%" manage.py migrate --noinput >nul
"%PY%" manage.py telegram_polling
pause
