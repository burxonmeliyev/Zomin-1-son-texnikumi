@echo off
rem ====================================================================
rem  Raqamli ta'lim resursi - bitta bosishda sayt va bot ishga tushadi.
rem  Boshqa kompyuterga olishdan oldin: fleshkaga_tayyorlash.bat
rem ====================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Raqamli ta'lim resursi

if not defined PORT set "PORT=8000"
set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
set "PYTHONHOME="
set "PYTHONPATH="

rem 1) Python: avval loyiha ichidagi ko'chma nusxa, bo'lmasa virtual muhit
set "PY=python\python.exe"
if exist "%PY%" goto :tayyor
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto :tayyor

where python >nul 2>nul || (
    echo XATO: Python topilmadi. Loyihani tayyorlagan kompyuterda fleshkaga_tayyorlash.bat ni
    echo      ishga tushirib, papkani qayta ko'chiring yoki python.org dan Python 3.12 o'rnating.
    pause
    exit /b 1
)
echo Virtual muhit yaratilmoqda, paketlar o'rnatilmoqda ^(internet kerak, faqat birinchi marta^)...
python -m venv .venv || goto :xato
"%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :xato

:tayyor
rem 2) Sozlamalar fayli
if not exist ".env" copy ".env.example" ".env" >nul

rem 3) Baza. Bo'sh bazaga o'quv dasturi yuklanadi; super admin yo'q bo'lsa yaratish so'raladi
rem    (fayl bor-yo'qligiga emas, ichidagi ma'lumotga qaraladi: bo'sh/chala baza ham tuzatiladi)
echo Baza tekshirilmoqda...
"%PY%" manage.py migrate --noinput >nul || goto :xato
"%PY%" manage.py baza_tayyorla
if errorlevel 4 goto :xato
if errorlevel 3 goto :superadmin
if errorlevel 1 goto :xato
goto :bot

:superadmin
echo.
echo Super admin hisobini yarating ^(login va parol so'raladi^):
"%PY%" manage.py createsuperuser || goto :xato

:bot

rem 4) Telegram bot: .env da token bo'lsa, alohida oynada ^(ikkinchi nusxa ochilmaydi^)
findstr /r /c:"^TELEGRAM_BOT_TOKEN=." .env >nul || goto :sayt
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*telegram_polling*' }) { exit 1 }"
if errorlevel 1 (
    echo Telegram bot allaqachon ishlayapti.
) else (
    start "Telegram bot" cmd /c .\botni_ishga_tushirish.bat
)

:sayt
rem 5) Sayt allaqachon ishlayotgan bo'lsa, faqat brauzer ochiladi
netstat -ano | findstr /r /c:"127\.0\.0\.1:%PORT% .*LISTENING" >nul && (
    echo Sayt allaqachon ishlayapti.
    start "" http://127.0.0.1:%PORT%/
    timeout /t 5 >nul
    exit /b 0
)

echo.
echo  Sayt ishga tushdi:  http://127.0.0.1:%PORT%/
echo  To'xtatish uchun shu oynani va bot oynasini yoping.
echo.
rem Brauzer server javob bera boshlagach ochiladi (sekin kompyuterda ham "sahifa topilmadi" chiqmaydi)
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 90; $i++) { try { (New-Object Net.Sockets.TcpClient('127.0.0.1', %PORT%)).Close(); break } catch { Start-Sleep -Milliseconds 700 } }; Start-Process 'http://127.0.0.1:%PORT%/'"
"%PY%" manage.py runserver 127.0.0.1:%PORT%
goto :eof

:xato
echo.
echo XATO yuz berdi. Yuqoridagi xabarni o'qing yoki README.md ning
echo "Ko'p uchraydigan muammolar" bo'limiga qarang.
pause
exit /b 1
