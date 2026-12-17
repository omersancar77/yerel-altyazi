@echo off
setlocal
cd /d "%~dp0"
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if exist "%VENV_PY%" goto deps

where py.exe >nul 2>&1
if errorlevel 1 goto plain_python
py -3.12 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto py312
py -3.11 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto py311

:plain_python
python -c "import sys, tkinter; sys.exit(0 if sys.version_info[:2] in [(3, 11), (3, 12)] else 1)" >nul 2>&1
if errorlevel 1 goto no_python
python -m venv ".venv"
goto check_venv

:py312
py -3.12 -m venv ".venv"
goto check_venv

:py311
py -3.11 -m venv ".venv"

:check_venv
if errorlevel 1 goto failed
if not exist "%VENV_PY%" goto failed

:deps
"%VENV_PY%" -c "from faster_whisper import WhisperModel; from importlib.metadata import version; assert version('faster-whisper') == '1.2.1' and version('av') == '16.1.0'" >nul 2>&1
if not errorlevel 1 goto run
echo Ilk kurulum: gerekli paketler indiriliyor...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

:run
"%VENV_PY%" app.py
if errorlevel 1 goto failed
exit /b 0

:no_python
echo Python 3.12 veya 3.11 gerekiyor: https://www.python.org/downloads/windows/
echo Kurulumda "Add python.exe to PATH" ve "tcl/tk" seceneklerini acin.
pause
exit /b 1

:failed
echo.
echo Yerel Altyazi baslatilamadi. Yukaridaki hata mesajina bakin.
pause
exit /b 1
