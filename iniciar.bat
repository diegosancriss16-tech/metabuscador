@echo off
title Lanzador del Metabuscador
echo =========================================
echo   INICIANDO METABUSCADOR...
echo =========================================
echo.

:: 1. Encender Docker (SearXNG) en segundo plano
echo [1/3] Encendiendo Docker (SearXNG)...
docker compose up -d

:: 2. Abrir el Backend (Python/FastAPI) en una nueva ventana
echo [2/3] Iniciando servidor Backend...
start "Backend - FastAPI" cmd /k "cd backend && python -m uvicorn main:app --reload"

:: 3. Abrir el Frontend (Servidor Web) en otra ventana
echo [3/3] Iniciando servidor Frontend...
start "Frontend - Interfaz Web" cmd /k "cd frontend && python -m http.server 3000"

:: 4. Esperar 3 segundos y abrir el navegador
echo.
echo ¡Todo listo! Abriendo el navegador...
timeout /t 3 /nobreak >nul
start http://localhost:3000

exit