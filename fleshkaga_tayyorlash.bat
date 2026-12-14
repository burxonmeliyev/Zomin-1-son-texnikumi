@echo off
rem ====================================================================
rem  Loyiha ichiga ko'chma Python (python\ papkasi) joylaydi. Shundan keyin
rem  butun papkani boshqa kompyuterga ko'chirsa, u yerda hech narsa
rem  o'rnatmasdan ishga_tushirish.bat ishlaydi. Internet kerak emas.
rem  Paketlar o'zgarsa, shu faylni qayta ishga tushiring.
rem ====================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Fleshkaga tayyorlash

if not exist ".venv\Scripts\python.exe" (
    echo Avval ishga_tushirish.bat ni bir marta ishga tushiring.
    pause
    exit /b 1
)
for /f "delims=" %%i in ('.venv\Scripts\python.exe -c "import sys; print(sys.base_prefix)"') do set "ASOS=%%i"

echo Python nusxalanmoqda...
robocopy "%ASOS%" python /MIR /NFL /NDL /NJH /NJS /NP /XD "%ASOS%\Lib\site-packages" "%ASOS%\Lib\test" "%ASOS%\Doc" "%ASOS%\Scripts" "%ASOS%\Tools" "%ASOS%\include" "%ASOS%\libs" "%ASOS%\tcl" __pycache__ >nul
if errorlevel 8 goto :xato
echo Paketlar nusxalanmoqda...
robocopy ".venv\Lib\site-packages" "python\Lib\site-packages" /MIR /NFL /NDL /NJH /NJS /NP /XD __pycache__ >nul
if errorlevel 8 goto :xato

python\python.exe -s manage.py check || goto :xato

echo.
echo Tayyor. Endi shu papkani butunligicha fleshkaga ko'chiring (.venv papkasi shart emas).
echo DIQQAT: db.sqlite3 (foydalanuvchilar) va .env (bot tokeni) ham papka bilan ketadi.
pause
exit /b 0

:xato
echo.
echo XATO yuz berdi. Yuqoridagi xabarni o'qing.
pause
exit /b 1
