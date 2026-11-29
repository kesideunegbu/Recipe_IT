@echo off
setlocal

for %%I in ("%~dp0..") do set "BACKEND_DIR=%%~fI"
set "PYTHON=%BACKEND_DIR%\.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Backend virtual environment not found.
    echo Create it with: py -m venv "%BACKEND_DIR%\.venv"
    echo Then install dependencies with: "%PYTHON%" -m pip install -r "%BACKEND_DIR%\requirements.txt"
    exit /b 1
)

"%PYTHON%" "%~dp0start_server.py"
