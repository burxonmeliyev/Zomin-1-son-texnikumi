@echo off
rem ====================================================================
rem  Raqamli ta'lim resursi - bitta bosishda ishga tushirish (internetsiz)
rem  Fleshkadan ham ishlaydi: faylga ikki marta bosing.
rem ====================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Raqamli ta'lim resursi

set "PY=.venv\Scripts\python.exe"
set "PORT=8000"

if not exist "%PY%" (
    echo [1/3] Virtual muhit topilmadi - yaratilmoqda...
    where python >nul 2>nul || (
        echo.
        echo XATO: Python o'rnatilmagan. python.org dan Python 3.12 ni o'rnating
        echo      va o'rnatishda "Add Python to PATH" belgisini qo'ying.
        pause
        exit /b 1
    )
    python -m venv .venv || goto :xato
    echo [2/3] Kerakli paketlar o'rnatilmoqda ^(internet kerak, faqat birinchi marta^)...
    "%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :xato
)

rem .env bo'lmasa DEBUG o'chiq bo'ladi va runserver (HTTPSsiz) saytni ocholmaydi
if not exist ".env" copy ".env.example" ".env" >nul || goto :xato

set "YANGI_BAZA=0"
if not exist "db.sqlite3" set "YANGI_BAZA=1"

echo Baza tekshirilmoqda...
"%PY%" manage.py migrate --noinput >nul || goto :xato

rem Yangi klon: baza git'da saqlanmaydi (shaxsiy ma'lumotlar), o'quv dasturi fayldan yuklanadi
if "%YANGI_BAZA%"=="1" (
    echo Yangi baza: o'quv dasturi yuklanmoqda...
    "%PY%" manage.py loaddata data\boshlangich_malumot.json || goto :xato
    echo.
    echo Super admin hisobini yarating ^(login va parol so'raladi^):
    "%PY%" manage.py createsuperuser || goto :xato
)

echo.
echo  Sayt ishga tushdi:  http://127.0.0.1:%PORT%/
echo  To'xtatish uchun shu oynani yoping yoki Ctrl+C bosing.
echo.
rem Server tayyor bo'lishi uchun brauzer 3 soniyadan keyin ochiladi
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start "" http://127.0.0.1:%PORT%/"
"%PY%" manage.py runserver 127.0.0.1:%PORT%
goto :eof

:xato
echo.
echo XATO yuz berdi. Yuqoridagi xabarni o'qing yoki README.md ning
echo "Ko'p uchraydigan muammolar" bo'limiga qarang.
pause
exit /b 1
