# Written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin.
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
#
# Deletes all but the newest build of each app, judging only by file names.
# Looks only at the *.apk files in the folder this script lives in. Subfolders
# and every other file type are never touched.
#
#   Name pattern:  <app name>-<version>.apk     e.g. qxt_Biblia_Tusi-14.7.1.apk
#   Grouping:      everything before the final "-<version>" is the app name.
#   Newest:        versions are compared numerically (14.10 > 14.9, 14.7.1 > 14.7).
#   No version:    APKs with no version in the name (website copies) are ignored.
#   Deleting:      files go to the Recycle Bin, so they can be restored from there.
#
# Usage:   .\00Delete-OldApkBuilds.ps1            (shows the list, asks y/N)
#          .\00Delete-OldApkBuilds.ps1 -DryRun    (shows the list, deletes nothing)

[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$folder = $PSScriptRoot
if (-not $folder) { $folder = (Get-Location).Path }

# Turn "14", "14.7" or "14.7.1" into a [version] so comparisons are numeric.
function ConvertTo-SortableVersion([string]$Text) {
    $parts = @($Text.Split('.'))
    while ($parts.Count -lt 2) { $parts += '0' }
    return [version]($parts -join '.')
}

function Format-Size([long]$Bytes) {
    if ($Bytes -ge 1MB) { return ('{0:N1} MB' -f ($Bytes / 1MB)) }
    return ('{0:N0} KB' -f ($Bytes / 1KB))
}

Write-Host ''
Write-Host "Delete old APK builds" -ForegroundColor Cyan
Write-Host "Folder: $folder"
Write-Host ''

$apks = @(Get-ChildItem -LiteralPath $folder -File -Filter '*.apk')
$pattern = '^(?<app>.+)-(?<ver>\d+(?:\.\d+){0,3})\.apk$'

$versioned = @()
$ignored = @()
foreach ($f in $apks) {
    $m = [regex]::Match($f.Name, $pattern, 'IgnoreCase')
    if ($m.Success) {
        $versioned += [pscustomobject]@{
            File    = $f
            App     = $m.Groups['app'].Value
            VerText = $m.Groups['ver'].Value
            Version = ConvertTo-SortableVersion $m.Groups['ver'].Value
        }
    } else {
        $ignored += $f
    }
}

if ($ignored.Count -gt 0) {
    Write-Host "Ignored (no version number in the name):" -ForegroundColor DarkGray
    foreach ($f in $ignored) { Write-Host "  $($f.Name)" -ForegroundColor DarkGray }
    Write-Host ''
}

$toDelete = @()
$groups = $versioned | Group-Object -Property App   # Group-Object is case-insensitive
foreach ($g in ($groups | Sort-Object Name)) {
    # Newest first; if two names tie on version (14.7 vs 14.7.0), the newer file wins.
    $ordered = @($g.Group | Sort-Object -Property @{Expression = 'Version'; Descending = $true},
                                                  @{Expression = { $_.File.LastWriteTime }; Descending = $true})
    $keep = $ordered[0]
    $old = @($ordered | Select-Object -Skip 1)

    Write-Host $g.Name -ForegroundColor White
    Write-Host ("  KEEP    {0}" -f $keep.File.Name) -ForegroundColor Green
    foreach ($o in $old) {
        Write-Host ("  DELETE  {0}" -f $o.File.Name) -ForegroundColor Red
        $toDelete += $o.File
    }
}

Write-Host ''
if ($toDelete.Count -eq 0) {
    Write-Host 'Nothing to delete - every app has only its latest build.' -ForegroundColor Green
    return
}

$totalBytes = ($toDelete | Measure-Object -Property Length -Sum).Sum
Write-Host ("{0} file(s) up for deletion ({1})." -f $toDelete.Count, (Format-Size $totalBytes)) -ForegroundColor Yellow

if ($DryRun) {
    Write-Host 'Dry run - nothing was deleted.' -ForegroundColor Cyan
    return
}

# The Recycle Bin only exists on fixed local drives. On a network or removable
# drive, "send to Recycle Bin" can become a permanent delete, so warn first.
$permanentWarning = $false
try {
    $drive = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($folder))
    if ($drive.DriveType -ne 'Fixed') { $permanentWarning = $true }
} catch {
    $permanentWarning = $true
}
if ($permanentWarning) {
    Write-Host ''
    Write-Host 'WARNING: this folder is not on a fixed local drive, so the Recycle Bin may not' -ForegroundColor Red
    Write-Host '         be available and these files could be deleted permanently.' -ForegroundColor Red
}

Write-Host ''
$answer = Read-Host 'Move these files to the Recycle Bin? (y/N)'
if ($answer -notmatch '^(y|yes)$') {
    Write-Host 'Cancelled. Nothing was deleted.' -ForegroundColor Cyan
    return
}

Add-Type -AssemblyName Microsoft.VisualBasic
$done = 0
$failed = 0
foreach ($f in $toDelete) {
    try {
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile(
            $f.FullName,
            [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
            [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
        Write-Host "  Deleted: $($f.Name)"
        $done++
    } catch {
        Write-Host "  FAILED:  $($f.Name) ($($_.Exception.Message))" -ForegroundColor Red
        $failed++
    }
}

Write-Host ''
Write-Host ("Done. {0} moved to the Recycle Bin, {1} failed." -f $done, $failed) -ForegroundColor Cyan
Write-Host 'Changed your mind? Open the Recycle Bin, right-click a file, and choose Restore.'
