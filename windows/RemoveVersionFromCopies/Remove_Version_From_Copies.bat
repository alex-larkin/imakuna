@echo off
REM Written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin.
REM Copyright (C) 2026 SIL Global
REM SPDX-License-Identifier: MIT
REM
REM Removes the version number and " - Copy" from file names in the folder
REM this .bat lives in. Example:  Guide-1.2.3 - Copy.docx  ->  Guide.docx
REM Equivalent of the Advanced Renamer preset "02 remove version number for
REM uploading to website": Remove pattern  -\d{1,2}(\.\d{1,2}){0,2} - Copy
REM (regex, case-insensitive). Accepts 14, 14.n or 14.n.n as the version.
REM
REM Make the copies in Explorer first; this only renames, it never overwrites.
REM Exit codes from the PowerShell step: 0 = ran, 2 = no " - Copy" files found.

setlocal
set "TARGET=%~dp0"

:run
cls
echo Looking in: %TARGET%
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "$f=@(Get-ChildItem -LiteralPath $env:TARGET -File | Where-Object { $_.Name -like '* - Copy*' }); if($f.Count -eq 0){exit 2}; $ok=0;$skip=0;$fail=0; foreach($x in $f){ $new=$x.Name -replace '-\d{1,2}(\.\d{1,2}){0,2} - Copy',''; if($new -eq $x.Name){Write-Host ('SKIPPED (no version number before - Copy): ' + $x.Name); $skip++; continue}; if(Test-Path -LiteralPath (Join-Path $x.DirectoryName $new)){Write-Host ('FAILED (name already exists): ' + $x.Name + '  ->  ' + $new); $fail++; continue}; try{Rename-Item -LiteralPath $x.FullName -NewName $new -ErrorAction Stop; Write-Host ('Renamed: ' + $x.Name + '  ->  ' + $new); $ok++}catch{Write-Host ('FAILED: ' + $x.Name + ' (' + $_.Exception.Message + ')'); $fail++} }; Write-Host ''; Write-Host ('Done. Renamed ' + $ok + ', skipped ' + $skip + ', failed ' + $fail + '.')"

if errorlevel 2 goto nofiles

echo.
echo Press any key to close.
pause >nul
goto :eof

:nofiles
echo No files with " - Copy" in their name were found in this folder.
echo.
echo To use this tool:
echo   1. In Explorer, copy the file(s) you want to upload (Ctrl+C, Ctrl+V).
echo      Explorer names the copies like:  Guide-1.2.3 - Copy.docx
echo   2. Put this .bat in the same folder as those copies.
echo   3. Run it again.
echo.
echo   R = retry     any other key = close
powershell -NoProfile -Command "try{ if([Console]::ReadKey($true).Key -eq 'R'){exit 1} }catch{}; exit 0"
if errorlevel 1 goto run
goto :eof
