@echo off
rem ====================================================================
rem  Kompilyatsiya qilingan (.pyc) tarqatish nusxasini tayyorlaydi.
rem  Natija: _tarqatish\ papkasi (kod .pyc holida, .py manbalarsiz).
rem  Shartlar: avval ishga_tushirish.bat (bir marta) va
rem            fleshkaga_tayyorlash.bat (ko'chma python\ uchun).
rem ====================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Tarqatish nusxasini tayyorlash (.pyc)

rem Kompilyatsiya loyiha Python'i bilan bajariladi (fleshkadagi python bilan mos bo'lishi uchun)
set "PY=python\python.exe"
if exist "%PY%" goto :ishla
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto :ishla

echo XATO: python\python.exe yoki .venv topilmadi.
echo       Avval ishga_tushirish.bat ni, so'ng fleshkaga_tayyorlash.bat ni ishga tushiring.
pause
exit /b 1

:ishla
"%PY%" -s tarqatish_tayyorlash.py || goto :xato
echo.
pause
exit /b 0

:xato
echo.
echo XATO yuz berdi. Yuqoridagi xabarni o'qing.
pause
exit /b 1
