@echo off
rem Levanta la API del simulador. Se puede abrir con doble clic.
rem %~dp0 es la carpeta donde esta este archivo, asi funciona desde cualquier lado.
cd /d "%~dp0"
echo Levantando la API en http://localhost:8000 (Ctrl+C para frenarla)...
echo.
python -m uvicorn backend.api:app --reload
echo.
echo La API se detuvo. Si hubo un error, lo vas a ver arriba.
pause
