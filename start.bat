@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" goto run
echo Setting up, this takes a minute the first time...
set "PY=py -3.13"
%PY% --version >nul 2>&1 || set "PY=python"
%PY% --version >nul 2>&1 || (echo Python wasn't found. Install Python 3.13, then try again. & pause & exit /b 1)
%PY% -m venv .venv || (echo Setup failed. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt && goto run
rmdir /s /q .venv
echo Setup failed. Check your internet connection and that you have Python 3.13, then try again.
pause
exit /b 1
:run
start "" ".venv\Scripts\pythonw.exe" start.py
