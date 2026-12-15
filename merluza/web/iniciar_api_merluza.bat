@echo off
rem Levanta la API de merluza para el boton "Recalcular con estos valores" de la pagina.
rem Se puede abrir con doble clic. %~dp0 es la carpeta de este archivo.
cd /d "%~dp0"
echo Levantando la API de merluza en http://localhost:8001 (Ctrl+C para frenarla)...
echo Despues abri index.html con doble clic: el boton Recalcular se habilita solo.
echo.
python -m uvicorn api:app --port 8001
echo.
echo La API se detuvo. Si hubo un error, lo vas a ver arriba.
pause
