@echo off
REM Builds dist\DimaLkodem\DimaLkodem.exe on Windows. Requires Python 3.10+ (python.org) on PATH.
setlocal
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv || goto :err )
call .venv\Scripts\activate.bat || goto :err
python -m pip install --upgrade pip || goto :err
python -m pip install -r requirements-dev.txt || goto :err
python -m pytest teacher_portal\tests -q || goto :err
python -m PyInstaller --noconfirm --clean --windowed --name DimaLkodem ^
  --add-data "shared\schemas;shared\schemas" ^
  --collect-all jsonschema_specifications ^
  run_portal.py || goto :err
echo.
echo Done: dist\DimaLkodem\DimaLkodem.exe
pause
exit /b 0
:err
echo.
echo BUILD FAILED - see messages above.
pause
exit /b 1
