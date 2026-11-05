@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set "PY=py"
) else (
    set "PY=python"
)
echo ================================================
echo       FUTBOL PREDICTOR PRO
 echo ================================================
echo Instalando/verificando dependencias...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo Error: no se pudieron instalar los paquetes. Comprueba Python e Internet.
    pause
    exit /b 1
)
echo.
echo Abriendo la aplicacion en el navegador...
%PY% -m streamlit run app.py
if errorlevel 1 pause
