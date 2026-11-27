@echo off
setlocal
cd /d "%~dp0"
title CARD STUDIO MelodiA - DINAMICA 8 ENERGIAS
set "CARD_STUDIO_DINAMICA=1"
echo.
echo DINAMICA: http://127.0.0.1:8765/dinamica.html
echo OVERLAY:  http://127.0.0.1:8765/dinamica-overlay.html
echo.
echo Si el puerto 8765 esta ocupado, CIERRA la otra version de CARD STUDIO.
echo La pagina se abrira AUTOMATICAMENTE cuando arranque el servidor.
echo.
call INICIAR.bat
