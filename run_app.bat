@echo off
cd /d "%~dp0"
set "CUE_PYTHON=%~dp0venv\Scripts\python.exe"
if not exist "%CUE_PYTHON%" set "CUE_PYTHON=python"
"%CUE_PYTHON%" -B run_app.py
if errorlevel 1 (
  echo.
  echo Cue stopped because one of its services could not start. Read the message above.
  pause
  exit /b 1
)
