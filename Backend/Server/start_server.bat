@echo off
setlocal

for %%I in ("%~dp0..") do set "BACKEND_DIR=%%~fI"
set "VENV_DIR=%BACKEND_DIR%\.venv"
set "PYTHON=%VENV_DIR%\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Creating backend virtual environment...
    where py >nul 2>nul
    if errorlevel 1 (
        echo Python launcher "py" was not found. Install Python and try again.
        exit /b 1
    )
    py -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo Failed to create the backend virtual environment.
        exit /b 1
    )
)

echo Installing or checking backend dependencies...
"%PYTHON%" -m pip install -r "%BACKEND_DIR%\requirements.txt"
if errorlevel 1 (
    echo Failed to install backend dependencies. Check your internet connection and requirements.txt.
    exit /b 1
)

"%PYTHON%" "%~dp0start_server.py"
