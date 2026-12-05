@echo off
title Panel de Control - Metabuscador
color 0A
echo ========================================================
echo INICIANDO EL METABUSCADOR...
echo ========================================================
echo.

echo [1/3] Levantando el motor de busqueda (SearXNG) en Docker...
cd /d "%~dp0"
docker compose up -d

echo.
echo [2/3] Encendiendo el servidor backend (Python)...
start "Servidor Python - NO CERRAR" cmd /k "cd backend && py -m uvicorn main:app --reload --host 0.0.0.0"

echo.
echo [3/3] Encendiendo el tunel publico (Cloudflare)...
echo Esperando 5 segundos a que Python termine de cargar...
timeout /t 5 /nobreak >nul
start "Tunel Cloudflare - NO CERRAR" cmd /k "cd Cloudflare && cloudflared.exe tunnel --url http://localhost:8000 --protocol http2"
echo.
echo ========================================================
echo ¡TODO LISTO! Revisa las ventanas que se acaban de abrir.
echo ========================================================
pause