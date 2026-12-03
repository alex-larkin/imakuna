# Create-Desktop-Shortcut.ps1
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Creates "Scans Folder Monitor.lnk" on the desktop. It runs the app with the venv's
# pythonw.exe (no console window). Run once after setup (see README.md):
#   powershell -ExecutionPolicy Bypass -File .\Create-Desktop-Shortcut.ps1

param(
    [string]$VenvDir = 'C:\venvs\scans_folder_monitor'
)

$ErrorActionPreference = 'Stop'
$toolDir = $PSScriptRoot
$pythonw = Join-Path $VenvDir 'Scripts\pythonw.exe'
$app = Join-Path $toolDir 'Scans_Folder_Monitor.pyw'

if (-not (Test-Path $pythonw)) {
    throw "pythonw.exe not found at $pythonw. Create the venv first (see README.md)."
}

$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop 'Scans Folder Monitor.lnk'

$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($lnkPath)
$lnk.TargetPath = $pythonw
$lnk.Arguments = '"' + $app + '"'
$lnk.WorkingDirectory = $toolDir
$lnk.Description = 'Watch the scan folder: chime, page count, preview'
$lnk.IconLocation = "$env:SystemRoot\System32\imageres.dll,-5302"
$lnk.Save()

Write-Host "Created $lnkPath"
