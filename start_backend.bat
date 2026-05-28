@echo off
echo ==============================================
echo   Iniciando Backend API de QuantLab Server...
echo ==============================================
echo Servidor levantado en: http://127.0.0.1:8000
echo.
uvicorn backend.main:app --reload
pause
