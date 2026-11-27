@echo off
setlocal

REM ============================================================
REM  Borrar PDF de las carpetas de origen
REM  Written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin.
REM  Copyright (C) 2026 SIL Global
REM  SPDX-License-Identifier: MIT
REM
REM  Hermano de Copiar_PDFes_a_Dropbox.bat. Usa las mismas
REM  carpetas de origen, pero en vez de copiar, LISTA todos los
REM  PDF que hay en ellas (agrupados por carpeta) y pregunta si
REM  se desean borrar:
REM    S = Si, borrar todos
REM    N = No, no borrar nada
REM    A = Solo los antiguos (modificados antes de hoy)
REM    E = Escoger un idioma (C Chaupi, J Norte de Junin, A Ambo Pasco,
REM        T Tusi): borra sus PDF antiguos y nuevos, y luego ofrece
REM        borrar los de otro idioma
REM
REM  Se listan TODOS los PDF, incluidos los que terminan en
REM  _<1 o 2 digitos>.pdf y .prepress.pdf (el otro .bat los omite
REM  al copiar, pero aqui tambien se pueden borrar).
REM
REM  "Antiguo" se decide por la fecha de ULTIMA MODIFICACION, que
REM  es la que usa forfiles /D. Un PDF regenerado hoy por PTXPrint
REM  cuenta como de hoy aunque el nombre ya existiera.
REM
REM  Las carpetas de origen (SRC1..SRC4, EN ESE ORDEN, igual que el
REM  otro .bat) se leen de Config\PDFes_PTXprint.mdata.
REM  Ver README.md > "Data file setup".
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

REM --- Listar los PDF, agrupados por carpeta ---
echo PDFes encontrados en las carpetas de origen:
echo.
set "TOTAL=0"
set "VIEJOS=0"

REM  Cadena de 60 espacios para alinear columnas (ancho del nombre = 45)
set "SP="
for /l %%i in (1,1,60) do set "SP=!SP! "

for %%D in ("%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%") do (
    REM  Codigo de idioma = carpeta dos niveles arriba de ...\ptxprint (ej. QURB)
    for %%P in ("%%~D\..\..") do echo %%~nxP
    if exist "%%~D\" (
        pushd "%%~D"
        set "HAYPDF="
        for /f "delims=" %%F in ('dir /b /a-d *.pdf 2^>nul') do (
            set "HAYPDF=1"
            set /a TOTAL+=1
            set "MARCA="
            REM  forfiles /D -1 = modificado ayer o antes (es decir, antes de hoy)
            forfiles /m "%%F" /d -1 >nul 2>&1
            if not errorlevel 1 (
                set /a VIEJOS+=1
                set "MARCA=   [antiguo]"
            )
            REM  Alinear la columna de fechas (ancho 45) sin recortar nombres largos
            set "NOMBRE=%%F"
            set "PAD=!NOMBRE!!SP!"
            if "!NOMBRE:~44!"=="" ( set "PAD=!PAD:~0,45!" ) else ( set "PAD=!NOMBRE!  " )
            echo       !PAD! %%~tF!MARCA!
        )
        if not defined HAYPDF echo       [sin PDF]
        popd
    ) else (
        echo       [carpeta no encontrada]
    )
    echo.
)

if "%TOTAL%"=="0" (
    echo No hay PDF para borrar.
    echo.
    echo Presionar cualquier tecla para salir.
    pause >nul
    exit /b 0
)

echo Deseas borrar estos archivos?
echo.
echo Total: %TOTAL% PDF, de los cuales %VIEJOS% son antiguos [modificados antes de hoy].
echo.
echo    S = Si, borrar todos
echo    N = No, no borrar nada
echo    A = Solo los antiguos - creados antes de hoy
echo    E = Escoger un idioma [borra antiguos y nuevos]
echo.
choice /c SNAE /n /m "Su eleccion (S/N/A/E): "
set "OPC=%errorlevel%"
echo.

if "%OPC%"=="2" (
    echo No se borro nada.
    echo.
    echo Presionar cualquier tecla para salir.
    pause >nul
    exit /b 0
)


REM --- Que carpetas y que modo ---
REM  OPC 1 = todos, OPC 3 = solo antiguos, OPC 4 = un idioma a la vez (todos sus PDF)
set "MODO="
set "BORRADOS=0"
set "FOLDERS="%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%""
if "%OPC%"=="4" (
    set "MODO=E"
    set "OPC=1"
    echo Escoja un idioma:
    goto :LISTA
)
goto :INTENTAR

REM --- Menu de idiomas (opcion E) ---
:OTRO_IDIOMA
echo.
echo Te gustaria borrar los PDFes de otro idioma tambien? De ser asi, escriba su letra, o la letra N para salir.
:LISTA
echo.
echo    C = Chaupi
echo    J = Norte de Junin
echo    A = Ambo Pasco
echo    T = Tusi
echo    N = No, salir
echo.
choice /c CJATN /n /m "Su eleccion (C/J/A/T/N): "
set "IDIOMA=%errorlevel%"
echo.
if "%IDIOMA%"=="5" goto :FIN
if "%IDIOMA%"=="1" set "FOLDERS="%SRC1%""
if "%IDIOMA%"=="2" set "FOLDERS="%SRC4%""
if "%IDIOMA%"=="3" set "FOLDERS="%SRC3%""
if "%IDIOMA%"=="4" set "FOLDERS="%SRC2%""

REM --- Borrar; se repite si algun archivo no se pudo borrar ---
:INTENTAR
set "ERRORES=0"
call :BORRAR
if "!HALLADOS!"=="0" (
    echo    No habia nada que borrar.
    goto :TERMINADO
)
if "!ERRORES!"=="0" goto :TERMINADO

echo.
echo No se pudieron borrar !ERRORES! PDF.
echo Desea cerrar el archivo e intentarlo de nuevo? [Puede que tenga que cerrar PTXprint.]
echo.
echo    S = Si
echo    N = No, salir
echo.
choice /c SN /n /m "Su eleccion (S/N): "
if errorlevel 2 goto :TERMINADO
echo.
goto :INTENTAR

:TERMINADO
if not "!ERRORES!"=="0" echo Quedaron !ERRORES! PDF sin borrar.
if "!MODO!"=="E" goto :OTRO_IDIOMA

:FIN
echo.
echo Se borraron !BORRADOS! PDF.
echo.
echo Presionar cualquier tecla para salir.
pause >nul
endlocal
exit /b 0

REM --- Subrutina: una pasada de borrado sobre las carpetas de FOLDERS ---
:BORRAR
set "HALLADOS=0"
for %%D in (%FOLDERS%) do (
    if exist "%%~D\" (
        pushd "%%~D"
        for /f "delims=" %%F in ('dir /b /a-d *.pdf 2^>nul') do (
            set "BORRAR="
            if "!OPC!"=="1" set "BORRAR=1"
            if "!OPC!"=="3" (
                forfiles /m "%%F" /d -1 >nul 2>&1
                if not errorlevel 1 set "BORRAR=1"
            )
            if defined BORRAR (
                set /a HALLADOS+=1
                del /f /q "%%F" 2>nul
                if exist "%%F" (
                    set /a ERRORES+=1
                    echo    ERROR: no se pudo borrar %%~D\%%F
                ) else (
                    set /a BORRADOS+=1
                    echo    Borrado: %%~D\%%F
                )
            )
        )
        popd
    )
)
exit /b 0