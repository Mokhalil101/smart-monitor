@echo off
cd /d "%~dp0"
set PORT=8000
where py >nul 2>nul && (set PY=py) || (set PY=python)
echo SMART MONITOR running at http://localhost:%PORT%  (close this window or press Ctrl+C to stop)
start "" cmd /c "timeout /t 2 >nul & start http://localhost:%PORT%"
%PY% -m http.server %PORT%
pause
