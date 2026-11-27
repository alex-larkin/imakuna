@echo off
REM Written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin.
REM Copyright (C) 2026 SIL Global
REM SPDX-License-Identifier: MIT
REM
REM Double-click launcher for 00Delete-OldApkBuilds.ps1 (same folder). Copy both
REM files into the folder of APKs, then run this. Keeps the window open at the end.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp000Delete-OldApkBuilds.ps1" %*
echo.
echo Press any key to close.
pause >nul
