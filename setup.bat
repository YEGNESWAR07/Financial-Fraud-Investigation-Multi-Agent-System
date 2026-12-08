@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo Financial Fraud Investigation System - First Time Setup
echo ============================================================

echo.
echo [1/4] Installing backend dependencies...
cd /d "%~dp0backend"
python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo [2/4] Initializing database and users...
python -m app.database.init_db
if errorlevel 1 goto :error

echo.
echo [3/4] Loading synthetic data...
python -m app.services.data_loader
if errorlevel 1 goto :error

echo.
echo [4/4] Building the knowledge index...
python -m app.rag.ingest
if errorlevel 1 goto :error

echo.
echo Installing frontend dependencies...
cd /d "%~dp0frontend"
call npm install
if errorlevel 1 goto :error

echo.
echo ============================================================
echo Setup complete.
echo Optional: start Ollama with qwen2.5:7b pulled for live diagnostics, then:
echo   run_backend.bat   (terminal 1)
echo   run_frontend.bat  (terminal 2)
echo ============================================================
goto :end

:error
echo.
echo SETUP FAILED. Check the error output above.
exit /b 1

:end
endlocal
