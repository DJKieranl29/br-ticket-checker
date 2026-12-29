@echo off
rem Builds dist\br-ticket-checker.exe. GitHub does this for each release. Needs: pip install pyinstaller
cd /d "%~dp0"
if "%PY%"=="" set "PY=.venv\Scripts\python.exe"
"%PY%" -m PyInstaller --noconfirm --clean br-ticket-checker.spec
