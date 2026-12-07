# Scans Folder Monitor

_README written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin. Code written by Claude (Claude Opus 5.5) on 30 Nov, 2026._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

Version history and design decisions are in [Scans_Folder_Monitor-project_history.md](Scans_Folder_Monitor-project_history.md).

A small viewer you start by hand when you're scanning documents. It watches the folder your scanner saves its PDFs to. That is often a cloud-synced folder, for example a OneDrive folder that the scanner uploads to and that syncs to your PC. Each time a new PDF arrives, it:

1. plays a soft chime,
2. says the page count 
out loud ("One page", "3 pages") and shows it in large type for 4 seconds,
3. adds the document at the right end of the strip and moves the focus to it.

**If you scan and hear nothing within about 30 seconds, the scan never arrived.** The scanner's "scan successful" message only means the scanner finished. It doesn't mean the file reached your PC (for example, a OneDrive upload can fail). If the page count sounds wrong, check for a jam or misfeed.

## The window

```
 [Scans v] MUTED  [x] Enable Chime [x] Enable Page Count Announcement [x] Show all pages ... »   12 PDFs · 19 pages
 +-----------------------------------------------------------------------------------------------------------------+
 |  ... older documents            [document]  (([page 1][page 2]))                          [ newest document ]     |
 |                                            ^ tray: one PDF                                                     |
 +-----------------------------------------------------------------------------------------------------------------+
 [t][t][t][t][tt][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][t][ T ]   <- thumbnails, newest right
 Document 30 of 30 · Page 1 of 1 · Arrived 30 Nov 2026 18:29 · Scan_11302026182932.pdf
```

- **The strip** shows the newest 30 documents side by side, with the newest at the **right** edge. A PDF's pages sit close together on a darker rounded **tray**, so they read as one item (single-page PDFs need no tray). Pages are drawn at the zoom in the toolbar: at 200%, a document is twice its PDF size, so the bottom of a long document is out of view. That's intended, because a glance at the top is enough to see that the scan arrived.
- **Page 1 only:** uncheck **Show all pages** and each PDF shows only its first page, with its page count in a small circle at the top right (no circle on 1-page PDFs). The carousel follows the same setting.
- **The carousel** shows the same documents as small thumbnails, all the same height and newest on the right. Very long documents show only their top part. The document in focus has an outline (navy in light mode, bright blue in dark mode), and so does its page in the strip.
- **Light and dark:** the strip, carousel and toolbar follow Windows' light/dark mode, and switch as soon as you change it.
- **The top row.** The folder dropdown, the red markers and the totals are always visible. If the window is too narrow for every setting, the rightmost ones are hidden and a **»** button appears after the last one that fits. Click it for a menu with the hidden settings (checkboxes, and a Zoom box); they work exactly like the ones in the row.

| Control | What it does |
|---|---|
| **Folder dropdown** | Shows the watched folder's name. Open it to see the full paths of every folder you've added (a path too long to fit is cut at the left, so you see its end) and pick one. **Add folder…** at the bottom opens a folder picker. Switching is silent: the new folder's existing PDFs are history, not arrivals. Each folder keeps its own totals. To remove a folder from the list, edit `watch_folders` in the settings file. |
| **Enable Chime** | Turns the chime on or off. |
| **Enable Page Count Announcement** | Turns the spoken page count on or off. |
| **MUTED** (red) | Appears only when *both* boxes above are off. In that state **a failed scan is silent**, so don't leave it that way while scanning. |
| **CHIME FAILED** (red) | Appears when a chime couldn't be played (Windows also gives its warning beep). Until it goes away, silence doesn't prove a scan failed. Check the speakers, or turn on the page count announcement. It disappears when the next chime plays or when you turn the chime off. The log has details. |
| **Show all pages** | Checked: every page of each PDF, on a tray. Unchecked: page 1 only, with a page-count circle. |
| **Letter/A4 pages at 100%** | When ticked, full-size sheets (500 pt wide or more) are drawn at 100% instead of the zoom, so one letter page doesn't fill the screen. |
| **Zoom** | Size of the pages in the strip. 100% is the PDF's own size. It changes when you press Enter or click away. |
| **Keep screen on** | Keeps the display awake while this window is the active one, **and** for 15 minutes after the last scan arrived (even if you're working in another window). Otherwise Windows' normal sleep and lock timers run, so a forgotten window can't drain a battery. A company lock-screen policy can still lock the PC. |
| **Totals** (right end) | The PDFs and pages that have arrived in **this folder** since its last reset. Right-click, then **Reset**, sets this folder's totals to zero. Deleting a PDF doesn't lower them: they count scans received. |

Changing **Zoom**, **Show all pages** or **Letter/A4** keeps the document you're looking at in the same place on screen. Switching to page-1 mode while on page 3 puts page 1 where page 3 was. (When everything fits without scrolling sideways, the strip is lined up on the right edge, so the page has to move.)

All settings are saved in `Scans_Folder_Monitor_config.yaml` as soon as you change them.

## Using it

| Do this | Result |
|---|---|
| **Left / Right arrow** | Moves one **page** back or forward (one **PDF** in page-1 mode). Moving left past a document's first page goes to the last page of the document before it. The strip scrolls so that the page is fully in view, starting at its top. After you use the zoom box, the arrow keys go back to paging straight away. |
| **Right-click a page or thumbnail → Delete…**, or press **Delete** | Asks "Move *file* (*n* pages) to the Recycle Bin?" with **Yes - delete (to Recycle Bin)** and **Cancel** (Cancel is the default, and Esc cancels). Delete acts on the document with the outline; right-click first moves the outline to the page you clicked. The whole PDF goes to the Recycle Bin (never a permanent delete). The next older document then takes the focus (the next newer one if you deleted the oldest). If it can't be moved, you get a message and the file stays. On a network or removable drive (which has no Recycle Bin, so Windows would delete permanently) the app refuses and says why. A re-scan with the same file name still chimes. |
| **Click a thumbnail** | Focuses that document's first page. |
| **Click a page in the strip** | Focuses that page. |
| **Up / Down / PgUp / PgDn**, or the mouse wheel | Scrolls the strip up and down, to see the bottom of long documents. |
| **Shift + mouse wheel**, or the wheel over the thumbnails | Scrolls sideways. |
| A new scan arrives | It is added at the right end and takes the focus, even while you're looking at older documents. The window never pops to the front by itself. |
| More than 5 files arrive at once | You hear one chime and "12 new scans" (or however many), and the big overlay shows the same count. The newest is focused. This happens when a sync service such as OneDrive catches up after sleep or a re-upload. |
| A file never becomes a readable PDF | After 60 seconds you hear the chime and "Scan could not be opened", and an error card appears in the strip. The totals go up by 1 PDF and 0 pages. |
| Launching it a second time | Brings the window that's already open to the front. A second copy doesn't start. |

## Setup

Install Python 3.11 or newer from python.org (or `winget install --exact --id Python.Python.3.13 --scope user`), not from the Microsoft Store. Then create a virtual environment with a short path. PySide6's file paths can pass Windows' 260-character limit inside a deeper folder.

```powershell
py -3.13 -m venv C:\venvs\scans_folder_monitor   # -3.13 picks the Python version (no long form)
C:\venvs\scans_folder_monitor\Scripts\python.exe -m pip install --requirement requirements.txt
powershell -ExecutionPolicy Bypass -File .\Create-Desktop-Shortcut.ps1
```

Then double-click **Scans Folder Monitor** on the desktop.

## Settings

`Scans_Folder_Monitor_config.yaml` is created next to the script on the first run, and any settings added by a newer version are filled in with their defaults. The toolbar settings are saved there automatically. For the others, edit the file, then restart the app.

| Key | Default | Meaning |
|---|---|---|
| `watch_folder` | `~\OneDrive\Scans` | The selected folder (set from the dropdown). |
| `watch_folders` | `[watch_folder]` | Every folder in the dropdown, in the order added. Remove one here (not the selected one). |
| `show_all_pages` | `true` | Also set from the toolbar. |
| `keep_screen_on`, `keep_screen_on_minutes` | `true`, `15` | The checkbox (also set from the toolbar), and how long after a scan the display stays on. |
| `burst_limit` | `5` | If more files than this arrive in one group, you get one summary announcement instead of one per file. |
| `group_window_seconds` | `2.0` | How long the app waits after the first finished file to collect any others into the same group. |
| `stable_seconds` | `1.0` | How long a file's size must stay the same before the app tries to open it. |
| `ready_timeout_seconds` | `60` | How long the app keeps trying before it reports "Scan could not be opened". |
| `poll_seconds` | `3` | How often the app also re-checks the folder, in case a change notification was missed. |
| `voice_rate` | `0.0` | Speech speed, from -1.0 (slow) to 1.0 (fast). |
| `chime_enabled`, `speech_enabled` | `true` | Also set from the toolbar. |
| `zoom_percent` | `200` | Also set from the toolbar (10-400; a hand-edited value outside that is clamped). |
| `full_size_at_100` | `true` | Also set from the toolbar. |
| `full_size_min_width_pt` | `500` | A page at least this wide counts as letter/A4 (letter is 612 pt, A4 is 595 pt, till receipts are about 160-230 pt). |
| `thumbnail_height` | `100` | Height of the carousel thumbnails, in screen units (logical pixels). |
| `max_documents` | `30` | How many of the newest documents the strip and carousel hold. |

To change the chime, edit the constants in `tools/make_chime.py`, then run it.

## Files

| File | Purpose |
|---|---|
| `Scans_Folder_Monitor.pyw` | Starts the app. Also handles logging and the single-instance check. |
| `viewer.py` | The window: top row, folder switching, focus and arrow keys, delete, overlay, totals menu, keep-screen-on, and reactions to arrivals. |
| `folder_combo.py` | The folder dropdown (short name when closed, full paths when open). |
| `overflow_row.py` | The row of settings: hides what doesn't fit from the right and shows a » button for it. |
| `page_row.py` | One horizontal row of pages, used for both the strip and the carousel. It draws only the pages in view (plus trays and page-count circles) and keeps rendered pages in a memory-capped cache. |
| `theme.py` | Light and dark colors for the rows, trays, focus outline and circles. |
| `screen_awake.py` | The keep-screen-on rule and the Windows call (`SetThreadExecutionState`, what media players use). |
| `doc_store.py` | Keeps the newest documents open in memory, so each PDF is read and parsed once. |
| `watcher.py` | Watches the folder, waits until each file is ready, and groups arrivals. |
| `announcer.py` | Plays the chime and speaks the text, one announcement at a time. |
| `chime.py` | Plays the chime through Windows' own `PlaySound`. |
| `history.py`, `readiness.py`, `arrivals.py`, `totals.py`, `layout.py`, `cache.py` | The logic that doesn't need the window (ordering, readiness, grouping, totals, page sizes and positions, the render cache). All of it has tests. |
| `pdf_doc.py` | Opens and renders PDFs with pypdfium2. Files are read into memory first, so a sync service such as OneDrive is never locked out. |
| `config.py`, `Scans_Folder_Monitor_String_ID_Translations.yaml` | Settings, plus every piece of text shown or spoken. |
| `translations.py` | Loads the translations file (a vendored copy of a shared loader, so the tool stands alone). |
| `Scans_Folder_Monitor.log` | Log file (rotates at 1 MB, keeps 3 old copies). Arrivals, retries, failures, and resets are recorded here. |

The settings file, totals file and log are per-machine state, not source, and the repo's `.gitignore` already skips `*.yaml`, `*.json` and `*.log`. The translations file is the one exception: it is source, so it must stay tracked.

## Tests

```powershell
C:\venvs\scans_folder_monitor\Scripts\python.exe -m pip install --requirement requirements-dev.txt
C:\venvs\scans_folder_monitor\Scripts\python.exe -m pytest tests --quiet
```

The full run (about 195 tests) takes about 45 seconds, because the folder-watcher tests wait on real timers. The window's layout, focus, toolbar, folders, delete and keep-screen-on have pytest-qt tests. The real sound and speech were checked by hand.

Test windows are drawn **offscreen**, so a test run never flashes windows over your work. The offscreen platform can't fake dark mode, so two theme tests skip there. To run them too (they still open no visible window):

```powershell
$env:QT_QPA_PLATFORM='windows'; C:\venvs\scans_folder_monitor\Scripts\python.exe -m pytest tests/test_theme.py "tests/test_viewer.py::test_toolbar_follows_live_theme_switch" --quiet
```

On Windows, pytest may print a "Windows fatal exception: code 0x8001010d" traceback when the first test window opens. That is Python's fault handler reporting a harmless COM notice, not a crash. The test results are what count.

## License

MIT. Dependencies: PySide6 (LGPLv3), pypdfium2 (Apache-2.0 / BSD-3-Clause), PyYAML (MIT). None of them is AGPL.
