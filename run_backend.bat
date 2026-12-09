@echo off
setlocal
cd /d "%~dp0backend"
set "PYTHONIOENCODING=utf-8"
set "TF_CPP_MIN_LOG_LEVEL=3"
set "TF_ENABLE_ONEDNN_OPTS=0"
if not exist ".venv\Scripts\python.exe" (
    echo Backend environment not found. Run setup.bat first.
    exit /b 1
)
echo Starting FastAPI backend at http://localhost:8000 ...
echo API docs: http://localhost:8000/docs
rem No --reload: on Windows it kills the uvicorn child mid-import and prints a
rem harmless KeyboardInterrupt traceback whenever a source file changes.
rem Restart this script after editing backend files.
".venv\Scripts\python.exe" -m uvicorn app.main:app --port 8000
endlocal
