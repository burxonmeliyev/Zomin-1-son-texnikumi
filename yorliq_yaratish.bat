@echo off
rem Ish stoliga ikonkali "Texnikum" yorlig'ini yaratadi. Har bir yangi kompyuterda bir marta bosing.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "LOYIHA=%CD%"
powershell -NoProfile -Command "$l = $env:LOYIHA; foreach ($d in [Environment]::GetFolderPath('Desktop'), $l) { $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Texnikum.lnk')); $s.TargetPath = Join-Path $l 'ishga_tushirish.bat'; $s.WorkingDirectory = $l; $s.IconLocation = (Join-Path $l 'static\img\texnikum.ico') + ',0'; $s.Save() }"
if errorlevel 1 (echo XATO: yorliq yaratilmadi.) else (echo Ish stolida va shu papkada "Texnikum" yorlig'i yaratildi.)
pause
