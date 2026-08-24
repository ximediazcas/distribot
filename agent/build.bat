@echo off
:: DistriBot Agent — Script de compilacion
:: Genera dist\ con el paquete listo para entregar al cliente.
:: Prerequisito: pip install pyinstaller

setlocal
cd /d "%~dp0"

echo ==========================================
echo   DistriBot Agent — Build v2.0
echo ==========================================
echo.

:: Verificar PyInstaller
pyinstaller --version >nul 2>&1
if errorlevel 1 (
    echo [INFO] PyInstaller no encontrado. Instalando...
    pip install pyinstaller --quiet
    if errorlevel 1 (
        echo [ERROR] No se pudo instalar PyInstaller
        pause
        exit /b 1
    )
)

:: Instalar dependencias del agente
echo [1/3] Instalando dependencias...
pip install -r requeriments_agent.txt --quiet
if errorlevel 1 (
    echo [ERROR] Fallo al instalar dependencias
    pause
    exit /b 1
)
echo [OK] Dependencias listas
echo.

:: Limpiar builds anteriores
if exist "_build_tmp" rmdir /s /q "_build_tmp" >nul 2>&1
if exist "build"      rmdir /s /q "build"      >nul 2>&1

:: Compilar
echo [2/3] Compilando DistriBotAgent.exe...
echo       (puede tardar 1-2 minutos)
echo.
pyinstaller distribot.spec --noconfirm --distpath "_build_tmp"
if errorlevel 1 (
    echo.
    echo [ERROR] Compilacion fallida. Revisa los mensajes arriba.
    pause
    exit /b 1
)
echo.
echo [OK] Compilacion exitosa
echo.

:: ── Preparar carpeta dist\ (entregable al cliente) ───────────────────────────
echo [3/3] Preparando paquete en dist\...

if exist "dist" rmdir /s /q "dist" >nul 2>&1
mkdir "dist"

:: Ejecutable compilado
copy /y "_build_tmp\DistriBotAgent.exe" "dist\" >nul
rmdir /s /q "_build_tmp" >nul 2>&1

:: Instalador y guia
copy /y "instalar.bat"        "dist\" >nul
copy /y "usb\INSTALACION_Y_USO.txt" "dist\" >nul 2>&1

:: Templates por rubro (referencia para el asistente y el tecnico)
if exist "templates" (
    xcopy /y /e /q "templates" "dist\templates\" >nul
    echo [OK] Templates copiados a dist\templates\
)

:: Nota: NO se incluye config.json en dist\
:: El asistente (--setup) lo genera en la PC del cliente durante la instalacion.

echo [OK] Paquete listo en dist\
echo.

:: ── Actualizar usb\ para desarrollo y pruebas ────────────────────────────────
if not exist "usb" mkdir "usb"
copy /y "dist\DistriBotAgent.exe" "usb\" >nul
copy /y "instalar.bat"            "usb\" >nul

:: config.json en usb\ — SIEMPRE usar plantilla como base para no enviar config de dev
copy /y "config.template.json" "usb\config.json" >nul
echo [INFO] usb\config.json generado desde plantilla (dev/pruebas)

if exist "config.json" (
    echo.
    echo *** ATENCION ***
    echo Se detecto agent\config.json (config de desarrollo).
    echo NO se copio automaticamente a usb\ ni a dist\.
    echo ***
)

echo.
echo ==========================================
echo   BUILD COMPLETADO
echo ==========================================
echo.
echo Contenido del paquete para el cliente ^(dist^\^):
echo.
dir /b "dist\"
echo.
echo PARA ENTREGAR AL CLIENTE:
echo   Comprimir la carpeta dist\ como .zip y enviarla.
echo   Al instalar, el asistente configurara el agente automaticamente.
echo.
echo PASOS MANUALES (si no usas el asistente):
echo   1. Editar dist\config.json con los datos del cliente
echo   2. Copiar dist\ al USB/computadora del cliente
echo   3. En la PC del cliente: ejecutar instalar.bat como Administrador
echo.
pause
