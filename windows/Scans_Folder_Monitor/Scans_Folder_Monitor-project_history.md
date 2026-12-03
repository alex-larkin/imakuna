# Scans Folder Monitor: project history

_Written by Claude (Claude Sonnet 5.5) on 02 Dec, 2026, for Alex Larkin. Built from the previous README's change notes and the git log._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

What changed and why, and what was tried and dropped. How to use the tool is in [README.md](README.md).

## Name

- **2 Dec 2026: renamed from "Receipt Scan Monitor" to "Scans Folder Monitor."** The tool watches any scan folder (a OneDrive folder is the usual example), so the name no longer ties it to one scanner or to receipts. All references to a specific scanner brand were removed, and the default watched folder is now `~\OneDrive\Scans`.
  - Files and the folder were renamed to match (`Scans_Folder_Monitor*`). The settings, totals and log files carry the new name, and the desktop shortcut is now "Scans Folder Monitor".
  - The suggested venv path is now `C:\venvs\scans_folder_monitor`. An existing venv at the old path still works if you pass `-VenvDir` to `Create-Desktop-Shortcut.ps1`.
  - The window text now says "document" instead of "receipt", and the matching code names changed: string IDs `status_document_of` and `notice_no_documents`, `ReceiptHistory` -> `DocumentHistory`, `Position.receipt` -> `Position.document`, the `'receipt'` announcement kind -> `'document'`, and `step()`'s `n_receipts` -> `n_documents`. Older design docs and plans still use the old names.
  - The single-instance lock name changed too, so an old copy still running under the old name will not block the new one.

## 3.0 (2 Dec 2026)


- Folder dropdown (full paths when open, **Add folder…**). Switching is a silent snapshot, so the new folder's existing PDFs are history, not arrivals. Totals are now kept per folder.
- Delete a PDF to the Recycle Bin (right-click or Delete key), always confirmed. Refused on network and removable drives, where Windows would delete permanently.
- **Show all pages** toggle: pages grouped on a tray, or page 1 only with a page-count circle. The carousel follows the setting.
- The focused page keeps its screen position when zoom, Letter/A4 or page mode changes.
- **Keep screen on** while the window is active, and for 15 minutes after a scan.
- Light and dark themes that follow Windows live.
- Settings overflow into a » button. The folder dropdown, the MUTED and CHIME FAILED markers and the totals are never hidden.
- Double-click a page or thumbnail to open the PDF in the default PDF app. The menu now uses explicit light/dark colors, because it was white-on-white in light mode.
- Fixed: dark mode drew the "Zoom:" label and box black on black.
- Tests grew from about 100 to about 195.
- **Tried and dropped:** a Qt toolbar for the settings row. Qt disables a toolbar's own » button outside the main window's toolbar area, so `overflow_row.py` is a custom widget instead.

## 2.0 (1 Dec 2026)


- A strip of the newest receipts side by side (newest at the right), a thumbnail carousel, a toolbar with chime and spoken-count switches and a red MUTED marker, running totals, and a document store plus render cache so each PDF is parsed once.
- Goal: see at a glance that each scan is landing while you keep scanning. A glance at the top of each receipt is enough.
- **Chime fix.** Qt's `QSoundEffect` (PySide6 6.12, Windows) got stuck after about 2 minutes without sound. `play()` reported "playing" once and no later chime made a sound for the rest of the process. The chime now plays through Windows' `PlaySound` (`chime.py`), from a copy of the WAV pre-scaled to the chime volume.
- A chime that doesn't finish now shows a red **CHIME FAILED** marker instead of only being logged, because a silent failure looks the same as "no scan arrived".
- The log, running totals and settings file stopped being tracked in git. They change on every scan and are per-machine state.

## 1.0 (30 Nov 2026)


- Why it exists: during a Microsoft outage, about a hundred scans failed to upload. The scanner still showed "scan successful", and the only failure notice was an email nobody saw. Jams and misfeeds also leave you unsure whether a scan worked.
- Every new PDF chimes and speaks its page count, so **silence means the scan never arrived**.
- One scan can produce several files with the same timestamp (`Scan_11112026155110(1).pdf`, `(2).pdf`). Each counts as its own receipt.

## Dependency choices

- PyMuPDF was deliberately avoided: it is AGPL, and the other PDF options (pypdfium2, Apache-2.0 / BSD-3-Clause) are not.
- PySide6 is LGPLv3 and is installed from PyPI as a separate package, not bundled into this repo.
