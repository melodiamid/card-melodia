@echo off
setlocal
cd /d "%~dp0"
title CARD STUDIO MelodiA - Diagnostico de botones
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py") else (set "PY=python")
echo Comprobando dependencias...
%PY% -c "import playwright" >nul 2>nul
if errorlevel 1 (
 %PY% -m pip install -r requirements.txt
 if errorlevel 1 goto error
)
%PY% -c "from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(headless=False,args=['--window-size=380,300']); b.close(); p.stop()" >nul 2>nul
if errorlevel 1 (
 %PY% -m playwright install chromium
 if errorlevel 1 goto error
)
echo Iniciando servidor. NO cierres esta ventana.
%PY% -u server.py
if errorlevel 1 goto error
goto end
:error
echo.
echo ERROR. Si el puerto 8765 esta ocupado, cierra la version anterior.
:end
pause
