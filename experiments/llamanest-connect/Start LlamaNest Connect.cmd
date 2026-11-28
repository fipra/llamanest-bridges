@echo off
cd /d "%~dp0"
if not exist "%~dp0python\python.exe" (
 echo Extract the entire ZIP first / Estrai prima tutto lo ZIP.
 pause
 exit /b 1
)
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Connect.ps1"
if errorlevel 1 pause
