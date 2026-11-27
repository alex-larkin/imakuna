@echo off
setlocal

REM ============================================================
REM  Actualizar C4 Impresos
REM  Copia los PDF finales de los proyectos Paratext a la
REM  carpeta de impresion "C4 Impresos".
REM  Header added by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin.
REM  Copyright (C) 2026 SIL Global
REM  SPDX-License-Identifier: MIT
REM
REM  Se OMITEN (por nombre):
REM    - PDF que terminan en _<1 o 2 digitos>.pdf  (partes divididas)
REM    - PDF que terminan en .prepress.pdf
REM  Los archivos como Genesis_2024.pdf SI se copian.
REM
REM  Ademas, un PDF solo se copia si es MAS NUEVO que el que ya
REM  esta en el destino (logica xcopy /D). Si no es mas nuevo,
REM  no se toca y se reporta como "sin cambios".
REM
REM  Las carpetas (DEST y SRC1..SRC4, EN ESE ORDEN) se leen de
REM  Config\PDFes_PTXprint.mdata. Ver README.md > "Data file setup".
REM  - Section `Leer carpetas desde .mdata` written by Claude
REM    (Claude Opus 5.5) on 27 Nov, 2026, for Alex Larkin.
REM ============================================================

REM --- Leer carpetas desde .mdata ---
REM  Written by Claude (Claude Opus 5.5) on 27 Nov, 2026, for Alex Larkin.
REM  Se llama ANTES de enabledelayedexpansion (ver Leer_Config.bat).
call "%~dp0Config\Leer_Config.bat"
if errorlevel 1 (
    echo.
    echo Presionar cualquier tecla para salir.
    pause >nul
    exit /b 1
)
setlocal enabledelayedexpansion

REM --- Verificar que la carpeta destino exista ---
if not defined DEST set "DEST=[DEST] esta vacio"
if not exist "%DEST%\" (
    echo ERROR: No se encontro la carpeta destino:
    echo    %DEST%
    echo Escriba la carpeta correcta en [DEST] en:
    echo    %~dp0Config\PDFes_PTXprint.mdata
    echo.
    echo Presionar cualquier tecla para salir.
    pause >nul
    exit /b 1
)

REM --- Verificar que existan TODAS las carpetas de origen ---
set "FALTA_ALGUNA="
for %%D in ("%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%") do (
    if not exist "%%~D\" set "FALTA_ALGUNA=1"
)
if defined FALTA_ALGUNA (
    echo Faltan las carpetas siguientes. No puedo proceder.
    echo Asegurese de haber generado los PDF con PTXPrint primero.
    echo.
    for %%D in ("%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%") do (
        if not exist "%%~D\" echo    %%~D
    )
    echo.
    echo Presionar cualquier tecla para salir.
    pause >nul
    exit /b 1
)

REM --- Pasos 1-2: ver si el destino tiene archivos ---
set "TIENE_ARCHIVOS="
for %%F in ("%DEST%\*") do set "TIENE_ARCHIVOS=1"

if defined TIENE_ARCHIVOS (
    echo C4 Impresos contiene estos archivos:
    echo.
    for %%F in ("%DEST%\*") do echo    %%~nxF    %%~tF
    echo.

    REM --- Paso 4: preguntar si borrar ---
    set "RESP="
    set /p "RESP=Desea borrar todos los archivos antes de copiar los PDF actualizados? Escriba S para si o N para no: "
    echo.
    if /i "!RESP!"=="S" (
        del /q "%DEST%\*.*"
        echo Se borraron todos los archivos de C4 Impresos.
    ) else (
        echo No se borro nada. Los archivos con el mismo nombre y mas nuevos seran sobrescritos.
    )
    echo.
) else (
    echo C4 Impresos esta vacia. Se copiaran los PDF directamente.
    echo.
)

REM --- Paso 5: copiar los PDF (solo los que son mas nuevos) ---
echo Copiando PDF (solo los que son mas nuevos)...
echo.
REM  Cadena de 60 espacios para alinear la segunda columna (ancho de nombre = 50)
set "SP="
for /l %%i in (1,1,60) do set "SP=!SP! "
set "ENC=Archivo!SP!"
echo    !ENC:~0,50! Estado
echo    ---------------------------------------------------------------------
set "PROCESADOS="

for %%D in ("%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%") do (
    if exist "%%~D\" (
        pushd "%%~D"
        for /f "delims=" %%F in ('dir /b /a-d *.pdf 2^>nul ^| findstr /v /i /r /c:"_[0-9]\.pdf$" /c:"_[0-9][0-9]\.pdf$" /c:"\.prepress\.pdf$"') do (
            set "PROCESADOS=1"
            set "ESTADO="
            if not exist "%DEST%\%%F" (
                REM  No existe en el destino: es un archivo nuevo
                copy /y "%%F" "%DEST%\" >nul
                if errorlevel 1 ( set "ESTADO=ERROR al copiar" ) else ( set "ESTADO=nuevo" )
            ) else (
                REM  Ya existe: preguntarle a xcopy /D /L si el origen es mas nuevo
                set "COPIARIA="
                for /f "delims=" %%X in ('xcopy "%%F" "%DEST%\" /D /Y /L 2^>nul ^| findstr /i /c:"%%F"') do set "COPIARIA=1"
                if defined COPIARIA (
                    xcopy "%%F" "%DEST%\" /D /Y /Q >nul
                    if errorlevel 1 ( set "ESTADO=ERROR al copiar" ) else ( set "ESTADO=sobrescribio archivo existente" )
                ) else (
                    set "ESTADO=sin cambios"
                )
            )
            REM  Alinear en columna (ancho 50) sin recortar nombres largos
            set "NOMBRE=%%F"
            set "PAD=!NOMBRE!!SP!"
            if "!NOMBRE:~49!"=="" ( set "PAD=!PAD:~0,50!" ) else ( set "PAD=!NOMBRE!   " )
            echo    !PAD! !ESTADO!
        )
        popd
    ) else (
        echo    (Aviso: no se encontro la carpeta de origen "%%~D")
    )
)

echo.
if not defined PROCESADOS (
    echo No se encontraron PDF para procesar.
) else (
    echo Proceso completado.
)
echo.
echo Presionar cualquier tecla para salir.
pause >nul
endlocal
