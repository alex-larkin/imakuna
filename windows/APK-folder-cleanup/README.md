# APK-folder-cleanup

_README written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin. Code written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, and by Alex Larkin._

_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

Three small Windows tools for tidying a folder of built APKs whose file names end in a version number (for example `qxt_Biblia_Tusi-14.7.1.apk`). The numeric prefixes on the file names are the order you would normally run them in.

## Setup

Requires Windows PowerShell 5.1 (included with Windows 10/11). Nothing to install and no configuration: every script works on **the folder it sits in**. Copy the scripts into the folder of APKs and double-click the `.bat` files.

Keep the `.ps1` and its launcher `.bat` together in the same folder, and keep the `00` prefix on both (the launcher looks for `00Delete-OldApkBuilds.ps1` by name).

## The tools

### 00 - Delete old APK builds

Files: `00Delete_Old_Apk_Builds (Run this one).bat` (launcher) and `00Delete-OldApkBuilds.ps1`.

Keeps only the newest build of each app and removes the older ones.

- Only `*.apk` files in the folder are looked at. Subfolders and other file types are never touched.
- Everything before the final `-<version>` in the name is the app name. Versions are compared as numbers (14.10 is newer than 14.9, and 14.7.1 is newer than 14.7).
- APKs with no version in the name are ignored.
- It lists what it will keep and delete, then asks `y/N`. Deleted files go to the **Recycle Bin**, so they can be restored. (On a network or removable drive the Recycle Bin may not exist, and the script warns you.)
- To preview without deleting anything, run the script from PowerShell with `-DryRun`:

```powershell
.\00Delete-OldApkBuilds.ps1 -DryRun
```

### 01 - Delete no-version APKs

File: `01 delete_no-version_apks.bat`.

Deletes every `.apk` in the folder whose name has **no** trailing version number (for example `qxt_Biblia_Tusi.apk`). These are usually the version-less copies made for uploading to a website. It shows a table of the matching files and asks `y/n` before deleting.

**These files are deleted permanently**, not sent to the Recycle Bin.

### 02 - Remove version from copies

File: `02 Remove_Version_From_Copies.bat`.

Makes version-less copies ready for a website upload by renaming files that Explorer named with ` - Copy`:

```
qxt_Biblia_Tusi-14.7.1 - Copy.apk  ->  qxt_Biblia_Tusi.apk
```

1. In Explorer, copy and paste the file(s) you want to upload. Explorer names the copies `... - Copy`.
2. Run the `.bat` from the same folder.

It only renames, and never overwrites: if the new name already exists, that file is skipped and reported. It works on any file type, not just APKs, and accepts a version of the form `14`, `14.n` or `14.n.n`.

## A typical order

1. **00**: clear out superseded builds.
2. **01**: Delete the no-version APKs made from copied superseded builds.
3. Copy and paste the latest desired APKs in Explorer.
4. **02**: rename the copies without version numbers and upload them.
