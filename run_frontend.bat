@echo off
setlocal
cd /d "%~dp0frontend"
echo Starting React frontend at http://localhost:5173 ...
call npm run dev
endlocal
