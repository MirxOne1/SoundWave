@echo off
setlocal
cd /d "%~dp0"
set "TEMP=%CD%\instance"
set "TMP=%TEMP%"
if not exist instance mkdir instance
set "PY=.venv\Scripts\python.exe"
if exist .venv\bin\python.exe set "PY=.venv\bin\python.exe"
if not exist "%PY%" python -m venv .venv
if exist .venv\bin\python.exe set "PY=.venv\bin\python.exe"
if not exist "%PY%" goto fail
"%PY%" -c "import flask" 2>nul || "%PY%" -m pip install -r requirements.txt || goto fail
"%PY%" -m unittest -v || goto fail
if not exist instance\store.db "%PY%" -m flask --app app demo
if /i "%~1"=="admin" goto admin
echo Open http://127.0.0.1:5000
"%PY%" app.py
goto end
:admin
"%PY%" -m flask --app app promote "%~2"
goto end
:fail
echo Setup or test failed. Check Python, pip and connection to PyPI.
:end
pause
