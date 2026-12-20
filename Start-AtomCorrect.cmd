@echo off
setlocal
cd /d "%~dp0"
if not exist ".desktop-env\Scripts\python.exe" (
  python -m venv .desktop-env || goto fail
)
set "PY=.desktop-env\Scripts\python.exe"
"%PY%" -c "import atomcorrect, tzdata" 2>nul
if errorlevel 1 (
  "%PY%" -m pip install -e . tzdata || goto fail
)
echo Keep this window open. Press Ctrl+C to stop AtomCorrect.
"%PY%" desktop.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.10+ and the internet connection for first-time setup.
pause
exit /b 1
