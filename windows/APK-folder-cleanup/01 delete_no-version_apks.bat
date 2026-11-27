@echo off
rem Delete_no-version_apks - deletes every .apk in this folder whose name has no
rem version number (a trailing "-14.7.1", "-14.0", etc. before ".apk").
rem Written by Alex Larkin
rem Copyright (C) 2026 SIL Global
rem SPDX-License-Identifier: MIT
setlocal enabledelayedexpansion

rem --- folder to scan: the folder this .bat lives in (ends with a backslash) ---
set "dir=%~dp0"

echo Scanning "%dir%" for .apk files with no version number...
echo.

rem --- collect every .apk whose base name does NOT end in -<digits>[.<digits>...] ---
set count=0
for %%F in ("%dir%*.apk") do (
    echo %%~nF| findstr /r /c:"-[0-9][0-9.]*$" >nul
    if errorlevel 1 (
        set /a count+=1
        set "files[!count!]=%%~fF"
        set "stamp[!count!]=%%~tF"
    )
)

if !count! equ 0 (
    echo No unversioned .apk files found. Nothing to delete.
    pause
    exit /b
)

rem --- column widths for the table ---
set "NW=48"
set "pad=                                                                "
set "h1=FILE!pad!"
set "h1=!h1:~0,%NW%!"
echo !h1!LAST MODIFIED
set "dashes=------------------------------------------------------------------------"
echo !dashes:~0,%NW%!----------------

for /L %%i in (1,1,!count!) do (
    for %%A in ("!files[%%i]!") do (
        set "nm=%%~nxA!pad!"
        set "nm=!nm:~0,%NW%!"
        echo !nm!!stamp[%%i]!
    )
)

echo.
echo !count! unversioned file(s) found.
echo.
set /p "confirm=Delete these files? (y/n): "
if /i not "!confirm!"=="y" (
    echo Cancelled. No files deleted.
    pause
    exit /b
)

set deleted=0
for /L %%i in (1,1,!count!) do (
    del /f /q "!files[%%i]!"
    if not exist "!files[%%i]!" set /a deleted+=1
)

echo.
echo !deleted! of !count! file(s) deleted. Hit any key to close.
pause >nul
