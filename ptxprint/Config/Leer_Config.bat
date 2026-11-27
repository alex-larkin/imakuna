@echo off
REM ============================================================
REM  Leer_Config.bat
REM  Written by Claude (Claude Opus 5.5) on 27 Nov, 2026, for Alex Larkin.
REM  Copyright (C) 2026 SIL Global
REM  SPDX-License-Identifier: MIT
REM
REM  Ayudante compartido de Copiar_PDFes_a_Dropbox.bat y
REM  Borrar_PDFes_de_Origen.bat. Lee PDFes_PTXprint.mdata (en esta
REM  misma carpeta) y define las variables DEST y SRC1..SRC4.
REM
REM  Uso, desde el .bat que llama (ANTES de enabledelayedexpansion,
REM  para que un "!" en una ruta no se pierda al leerla):
REM      setlocal
REM      call "%~dp0Config\Leer_Config.bat"
REM      if errorlevel 1 ( ...salir... )
REM      setlocal enabledelayedexpansion
REM
REM  Si PDFes_PTXprint.mdata no existe, se crea desde la plantilla
REM  PDFes_PTXprint.mdata.template.
REM
REM  Formato .mdata: {Categoria} se ignora; [CLAVE] en una linea y
REM  su valor en la linea siguiente; los comentarios empiezan con '
REM  y van en su propia linea. Solo se aceptan las claves DEST y
REM  SRC1..SRC4; cualquier otra se ignora.
REM
REM  Devuelve errorlevel 1 si falta el archivo y la plantilla, o si
REM  falta alguna de SRC1..SRC4. DEST lo verifica quien lo usa.
REM ============================================================

set "CFG=%~dp0PDFes_PTXprint.mdata"
set "PLANTILLA=%~dp0PDFes_PTXprint.mdata.template"

REM --- Crear el archivo de datos desde la plantilla si no existe ---
if not exist "%CFG%" (
    if not exist "%PLANTILLA%" (
        echo ERROR: No se encontro el archivo de configuracion ni su plantilla:
        echo    %CFG%
        echo    %PLANTILLA%
        exit /b 1
    )
    copy /y "%PLANTILLA%" "%CFG%" >nul
    echo Se creo el archivo de configuracion:
    echo    %CFG%
    echo Revise las carpetas que contiene antes de continuar.
    echo.
)

REM --- Leer el archivo linea por linea ---
REM  eol=' salta los comentarios; for /f salta las lineas vacias.
set "DEST="
set "SRC1="
set "SRC2="
set "SRC3="
set "SRC4="
set "CLAVE="
for /f "usebackq eol=' delims=" %%L in ("%CFG%") do call :LINEA "%%L"
set "CLAVE="
set "LINEA="

REM --- Verificar que esten todas las carpetas de origen ---
set "FALTA_CLAVE="
for %%K in (SRC1 SRC2 SRC3 SRC4) do if not defined %%K set "FALTA_CLAVE=1"
if defined FALTA_CLAVE (
    echo ERROR: Faltan valores en el archivo de configuracion:
    echo    %CFG%
    for %%K in (SRC1 SRC2 SRC3 SRC4) do if not defined %%K echo    [%%K]
    set "FALTA_CLAVE="
    exit /b 1
)
exit /b 0

REM --- Subrutina: procesa una linea del .mdata ---
:LINEA
set "LINEA=%~1"
REM  {Categoria}: solo agrupa; no cambia nada
if "%LINEA:~0,1%"=="{" (
    set "CLAVE="
    exit /b 0
)
REM  [CLAVE]: la proxima linea de valor le pertenece
if "%LINEA:~0,1%"=="[" (
    set "CLAVE=%LINEA:~1,-1%"
    exit /b 0
)
REM  Valor sin [CLAVE] antes: se ignora
if not defined CLAVE exit /b 0
if /i "%CLAVE%"=="DEST" set "DEST=%LINEA%"
if /i "%CLAVE%"=="SRC1" set "SRC1=%LINEA%"
if /i "%CLAVE%"=="SRC2" set "SRC2=%LINEA%"
if /i "%CLAVE%"=="SRC3" set "SRC3=%LINEA%"
if /i "%CLAVE%"=="SRC4" set "SRC4=%LINEA%"
set "CLAVE="
exit /b 0
