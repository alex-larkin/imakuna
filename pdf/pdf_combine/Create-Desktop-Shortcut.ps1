# Create-Desktop-Shortcut.ps1
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Creates "PDF Combine.lnk" on the desktop. It runs pdf_combine.py with the venv's
# python.exe (a console window opens, because the interactive screen runs in it).
# Run once after setup (see README.md):
#   powershell.exe -ExecutionPolicy Bypass -File .\Create-Desktop-Shortcut.ps1

param(
    [string]$VenvDir = 'C:\venvs\pdf_combine'
)

$ErrorActionPreference = 'Stop'
$toolDir = $PSScriptRoot
$python = Join-Path $VenvDir 'Scripts\python.exe'
$app = Join-Path $toolDir 'pdf_combine.py'

if (-not (Test-Path $python)) {
    throw "python.exe not found at $python. Create the venv first (see README.md)."
}

$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop 'PDF Combine.lnk'

$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($lnkPath)
$lnk.TargetPath = $python
$lnk.Arguments = '"' + $app + '"'
$lnk.WorkingDirectory = $toolDir
$lnk.Description = 'Combine the PDFs in a folder'
$lnk.IconLocation = "$env:SystemRoot\System32\imageres.dll,-5302"
$lnk.Save()

Write-Host "Created $lnkPath"
