@echo off
:: DistriBot Agent — Instalador para PC del cliente
:: Doble clic — se eleva solo a Administrador si es necesario.
:: No requiere Python ni ninguna instalacion previa.

:: ── Auto-elevacion a Administrador ─────────────────────────────────────────
net session >nul 2>&1
if errorlevel 1 (
    echo Solicitando permisos de Administrador...
    powershell -Command "Start-Process -FilePath '%~f0' -WorkingDirectory '%~dp0' -Verb RunAs"
    exit /b
)

setlocal
cd /d "%~dp0"

echo.
echo ==========================================
echo   DistriBot Agent v2.0 - Instalador
echo ==========================================
echo.

:: Verificar que el ejecutable existe en la carpeta actual
if not exist "DistriBotAgent.exe" (
    echo [ERROR] No se encontro DistriBotAgent.exe en esta carpeta.
    echo         Asegurate de copiar todos los archivos del paquete.
    pause
    exit /b 1
)

:: ── Directorio de instalacion ───────────────────────────────────────────────

set INSTALL_DIR=C:\DistriBot

if not exist "%INSTALL_DIR%" (
    mkdir "%INSTALL_DIR%"
    echo [OK] Carpeta creada: %INSTALL_DIR%
)

:: ── Detener agente anterior ──────────────────────────────────────────────────

echo Deteniendo agente anterior (si existe)...
schtasks /end /tn "DistriBot Agent" >nul 2>&1
taskkill /f /im DistriBotAgent.exe >nul 2>&1
timeout /t 2 /nobreak >nul

:: ── Copiar archivos ─────────────────────────────────────────────────────────

if /i "%~dp0" == "%INSTALL_DIR%\" (
    echo [INFO] Ejecutando desde el directorio de instalacion - omitiendo copia
) else (
    echo Copiando archivos...
    xcopy /y /q "DistriBotAgent.exe" "%INSTALL_DIR%\" >nul
    if errorlevel 1 (
        echo.
        echo [ERROR] No se pudo copiar el ejecutable.
        echo         Cierra el Explorador si tienes abierta esa carpeta y vuelve a intentar.
        echo.
        pause
        exit /b 1
    )

    :: config.json — no sobreescribir si ya existe (preserva config del cliente)
    if not exist "%INSTALL_DIR%\config.json" (
        if exist "config.json" (
            xcopy /y /q "config.json" "%INSTALL_DIR%\" >nul
            echo [OK] config.json copiado
        )
    ) else (
        echo [INFO] config.json ya existe - no se sobreescribio
    )

    :: Copiar templates de referencia
    if exist "templates" (
        if not exist "%INSTALL_DIR%\templates" mkdir "%INSTALL_DIR%\templates"
        xcopy /y /e /q "templates\*" "%INSTALL_DIR%\templates\" >nul
        echo [OK] Templates copiados
    )

    echo [OK] Archivos copiados a %INSTALL_DIR%
)
echo.

:: ── Asistente de configuracion (si no hay config.json) ──────────────────────

if not exist "%INSTALL_DIR%\config.json" (
    echo ==========================================
    echo   Configuracion inicial requerida
    echo ==========================================
    echo.
    echo No se encontro un config.json.
    echo Se abrira el asistente de configuracion para generarlo.
    echo.
    echo Responde las preguntas sobre el sistema de inventario del cliente.
    echo Al final se genera config.json automaticamente.
    echo.
    pause
    "%INSTALL_DIR%\DistriBotAgent.exe" --setup --config "%INSTALL_DIR%\config.json"
    if not exist "%INSTALL_DIR%\config.json" (
        echo.
        echo [ERROR] No se genero el config.json. La instalacion no puede continuar.
        echo         Vuelve a ejecutar instalar.bat y completa el asistente.
        pause
        exit /b 1
    )
    echo.
    echo [OK] Configuracion guardada en %INSTALL_DIR%\config.json
    echo.
)

:: ── Leer interval_minutes del config.json instalado ─────────────────────────

set INTERVAL=10
for /f "delims=" %%i in ('powershell -NoProfile -Command "try { $v = (Get-Content \"%INSTALL_DIR%\config.json\" -Raw ^| ConvertFrom-Json).interval_minutes; if ($v -gt 0) { $v } else { 10 } } catch { 10 }"') do set INTERVAL=%%i
if "%INTERVAL%"=="" set INTERVAL=10

:: ── Tarea programada en Windows ─────────────────────────────────────────────

echo Creando tarea programada (cada %INTERVAL% minutos)...

schtasks /delete /tn "DistriBot Agent" /f >nul 2>&1

schtasks /create ^
    /tn "DistriBot Agent" ^
    /tr "\"%INSTALL_DIR%\DistriBotAgent.exe\" --config \"%INSTALL_DIR%\config.json\" --once" ^
    /sc minute /mo %INTERVAL% ^
    /ru SYSTEM ^
    /rl HIGHEST ^
    /f >nul 2>&1

if errorlevel 1 (
    echo [AVISO] No se pudo crear la tarea programada automatica.
    echo         El agente funcionara, pero debes iniciarlo manualmente.
) else (
    echo [OK] Tarea programada creada (cada %INTERVAL% minutos)
    schtasks /run /tn "DistriBot Agent" >nul 2>&1
    echo [OK] Agente iniciado
)

echo.
echo ==========================================
echo   Instalacion completada!
echo ==========================================
echo.
echo Ubicacion : %INSTALL_DIR%\
echo Config    : %INSTALL_DIR%\config.json
echo Log       : %INSTALL_DIR%\distribot_agent.log
echo.
echo Para modificar la configuracion en el futuro:
echo   DistriBotAgent.exe --setup --config "%INSTALL_DIR%\config.json"
echo.

:: ── Prueba de conexion post-instalacion ─────────────────────────────────────

echo Verificando conexion con el servidor...
echo (puede tardar hasta 30 segundos si el servidor esta dormido)
echo.

"%INSTALL_DIR%\DistriBotAgent.exe" --config "%INSTALL_DIR%\config.json" --once

echo.
if errorlevel 1 (
    echo [AVISO] El ciclo de prueba termino con errores.
    echo         Revisa el log en: %INSTALL_DIR%\distribot_agent.log
) else (
    echo [OK] Prueba completada. Revisa el log para ver los resultados:
    echo      %INSTALL_DIR%\distribot_agent.log
)
echo.
pause
