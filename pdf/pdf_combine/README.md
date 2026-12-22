# pdf_combine

_Note: Written by Claude (Opus 4.8) on 07 Jun, 2026, for Alex Larkin_
_Updated by Claude (Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: interactive screen (TUI), desktop icon, skip pages, page-count check, command-line options; final-review fixes_
_Updated by Claude (Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: numbered settings screen, if-exists setting (`--if-exists`), A5, key_reader.py_
_Updated by Claude (Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages_
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

Combine every PDF in a folder into a single PDF document.

## What it does

`pdf_combine.py` reads all of the `.pdf` files sitting directly inside one
folder (files in subfolders are ignored), concatenates them in alphabetical
order, and writes the result back into that same folder as a new PDF.


It is a free alternative to [ilovepdf.com](https://ilovepdf.com)'s "Merge PDF"
tool. Run it with no folder from a real terminal, or from the desktop icon, and
an interactive settings screen (a TUI, "text user interface") shows every setting. It
also works as a plain command-line tool and can be called from other scripts.


Key behaviors:

- **Ordering** — files are merged alphabetically by filename. You can flip this
  to reverse (Z-A) order via the config.
- **Page-size normalization** — optionally rescales every page to a uniform
  paper size (letter, A4, A5, legal, or A3). This fixes a common problem where
  scanned PDFs (which encode their pixel dimensions as PDF "points") show up
  hugely oversized next to ordinary print-to-PDF pages. Landscape pages are
  detected and kept landscape.
- **Skip pages** — optionally drop the same pages from every PDF, written the
  way you pick pages in a print dialog (see [Skip pages](#skip-pages)).
- **Page-count check** — optionally say how many pages each PDF should have, and
  get a warning for any that don't (see [Expected pages](#expected-pages)).
- **Configurable output name** — the output filename is built from three parts:

  ```
  {prefix}{middle}{suffix}.pdf
  ```

  The `middle` part is flexible:

  | `middle` value | Result                                    |
  | -------------- | ----------------------------------------- |
  | `null`         | use the input folder's name automatically |
  | `""` (empty)   | omit the middle entirely                  |
  | `"some text"`  | use that literal text                     |

  Example: with `prefix: "000_"`, `middle: "MyFolder"`,
  `suffix: "_combined_PDFs"`, the output is `000_MyFolder_combined_PDFs.pdf`.

## Requirements

- Python 3.11 or newer, from python.org or `winget install --exact --id Python.Python.3.13 --scope user`
  (not the Microsoft Store version)
- [`pypdf`](https://pypi.org/project/pypdf/),
  [`PyYAML`](https://pypi.org/project/PyYAML/),
  [`questionary`](https://pypi.org/project/questionary/) and
  [`rich`](https://pypi.org/project/rich/), listed in `requirements.txt`.

Install them into a virtual environment ("venv": a private package folder for
this tool) with a short path, once:

```powershell
py -3.13 -m venv C:\venvs\pdf_combine   # -3.13 picks the Python version (no long form)
C:\venvs\pdf_combine\Scripts\python.exe -m pip install --requirement requirements.txt
```

## Setup

Settings live in `pdf_combine.yaml`, which sits next to the script. This file is
git-ignored because it holds machine-specific paths; the committed
`pdf_combine.yaml.template` is the shared copy.

You can get a config file two ways:

1. **Take `pdf_combine.yaml.template` and remove the `.template` extension** and edit it, **or**
2. **Let the script create it:** just run the script once. If `pdf_combine.yaml`
   is missing, it is auto-created from built-in defaults (with no personal
   paths). Set `input_folder` in it, or pass a folder on the command line.

## Usage

### Interactive screen (TUI)

Run it with no folder from a real terminal, or double-click the desktop icon
(below):

```
C:\venvs\pdf_combine\Scripts\python.exe pdf_combine.py
```

It shows your settings from `pdf_combine.yaml` as a numbered table:

```
 1  Folder           C:\docs\pdfs
 2  Skip pages       (none)
 3  Expected pages   (none)
 4  Page size        A4
 5  Output name      pdfs.pdf
 6  If output exists Ask each time
 7  Sort order       A-Z
```

Press one key (no Enter needed):

| Key        | Does                                                                      |
| ---------- | ------------------------------------------------------------------------- |
| `1`-`7`    | Change just that setting. `Esc` inside an edit cancels that edit.         |
| `C`        | Save the settings, then combine.                                          |
| `Esc`, `Q` | Quit **without** saving the edits you made on the screen.                 |

The settings are: 1 Folder, 2 Skip pages, 3 Expected pages, 4 Page size (Don't
resize / Letter / A4 / A5 / Legal / A3), 5 Output name, 6 If output exists, 7
Sort order (A-Z / Z-A). Row 6 gets a marker when the output file already exists.

After a run, **Enter** goes back to the settings screen (to change things and
run again); **Esc** or **Q** quits. Errors are shown on screen. The screen's
text comes from `pdf_combine_String_ID_Translations.yaml`; set `ui.language`
to pick a language.

#### If the output exists

Setting 6 decides what happens when `<name>.pdf` is already in the folder
(only that exact name counts as "exists"):

- **Ask each time** (default): you are asked to overwrite it, save under a new
  name, or go back. "Back" is pre-selected, so a stray Enter overwrites nothing.
- **Overwrite**: replace it.
- **New name**: save as `<name> (2).pdf`, or the first free number.

To skip the screen, pass a folder or `--no-tui`. It also never opens when
the input isn't a real terminal (for example when another script runs it).

> **Upgrading:** a script that used to run `pdf_combine.py` with no arguments
> from a console now gets the interactive screen. Add `--no-tui` to keep the
> old behavior.

### Desktop icon

Once the venv exists (see Requirements), create a `PDF Combine` shortcut on the
desktop. Run this in the tool's folder:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\Create-Desktop-Shortcut.ps1
```

Double-clicking it opens the interactive screen in a console window. If your
venv is somewhere else, add `-VenvDir C:\path\to\venv`.

### Command line

```
C:\venvs\pdf_combine\Scripts\python.exe pdf_combine.py [folder] [options]
```

Options you leave out come from `pdf_combine.yaml`. With no folder, it uses
`paths.input_folder` from the YAML (when run without the screen).

| Option                  | Meaning                                                           |
| ----------------------- | ----------------------------------------------------------------- |
| `folder`                | Folder of PDFs. Default: `paths.input_folder`.                    |
| `--skip-pages TEXT`     | Pages to drop from every PDF, like `"1, 3-5, 2-end"`.                    |
| `--expected-pages N`    | Report PDFs that don't have `N` pages (counted before skipping).  |
| `--allow-mismatch`      | Combine anyway when page counts don't match.                      |
| `--page-size SIZE`      | `letter`, `a4`, `a5`, `legal`, or `a3`.                           |
| `--no-normalize`        | Keep each page's own size.                                        |
| `--prefix TEXT`         | Output filename prefix.                                           |
| `--middle TEXT`         | Output filename middle text.                                      |
| `--middle-from-folder`  | Use the folder's name as the middle (not with `--middle`).        |
| `--descending`          | Sort Z-A instead of A-Z.                                          |
| `--if-exists CHOICE`    | If the output exists: `overwrite` or `new-name` (see [If the output exists](#if-the-output-exists)). |
| `--no-tui`              | Never open the interactive screen.                                |

Exit codes: `0` done, `1` error, `2` usage error (including no folder given and
`input_folder` blank), `3` page-count mismatch (nothing was written).

If `--allow-mismatch` lets a run continue, the mismatched PDFs are printed as
warnings first. A malformed `pdf_combine.yaml` is reported with its path
(exit code `1`) instead of a traceback.

The command line never asks questions. The combined PDF is written into the
input folder, and progress is printed to the console (one line per file added,
plus a final summary).

### If the output exists

`--if-exists overwrite` replaces `<name>.pdf`; `--if-exists new-name` saves as
`<name> (2).pdf` (or the first free number). Without the option, the YAML
`output_filename.if_exists` applies. The command line never asks, so the YAML
value `ask` is treated as `new-name` there. **This changed:** before, the
command line overwrote the file in that case. Pass `--if-exists overwrite` to
keep the old behavior.

### Skip pages

`skip_pages` drops the same pages from **every** PDF, written the way you pick
pages to print in a print dialog:

| Text      | Skips                                          |
| --------- | ---------------------------------------------- |
| `1`       | the first page                                 |
| `1, 3-5`  | pages 1, 3, 4 and 5                            |
| `2-4, 8`  | pages 2, 3, 4 and 8                            |
| `2-end`   | page 2 to the last page (keeps only page 1)    |
| `end`     | the last page                                  |
| `1, end`  | the first and last pages                       |

`end` means each PDF's own last page, so `2-end` works on PDFs of any length
(capitals don't matter: `END` works too). A range can't start at `end`, so
`end-2` is an error.

Pages that don't exist in a given PDF (say, page 7 of a 4-page PDF) are ignored
for that PDF. Invalid text such as `5-3` or `abc` is rejected with an error
before anything is written.

### Expected pages

If you know each PDF should have, say, 2 pages, set `expected_pages: 2` (or pass
`--expected-pages 2`). Every PDF is counted **before** skipping, and any that
doesn't have 2 pages is listed. A PDF whose pages would **all** be skipped is
listed too, even with no expected count. Nothing is written until you decide:

- In the interactive screen you are asked **Continue anyway** or **Cancel**
  (Cancel is the default).
- On the command line the run stops with exit code `3`, unless you pass
  `--allow-mismatch`.

### Calling it from another script

`combine_pdfs()` can be imported and called directly with explicit arguments,
which override the YAML defaults:

```python
from pdf_combine import combine_pdfs

combine_pdfs(
    r"C:\docs\pdfs",          # r"..." = raw string; required for Windows paths
    output_prefix="01_",
    sort_ascending=False,
    normalize_page_size=True,
    target_page_size="a4",
    skip_pages="1, 3-5",      # optional; same pages dropped from every PDF
    expected_pages=2,         # optional; PDFs with another page count are flagged
)
```

`combine_pdfs()` never prompts. If any PDF doesn't have `expected_pages` pages,
it raises `PageCountMismatchError` (its `.mismatches` lists them). To decide
yourself, pass `on_mismatch=`, a function that receives that list and returns
`True` to continue or `False` to cancel (it then returns `None`).
Pass `if_exists="overwrite"` or `"new-name"` to choose what happens when the output file exists.

## Configuration reference

All settings live in `pdf_combine.yaml`:

```yaml
paths:
  # Folder containing the PDFs to combine (PDFs in subfolders are ignored).
  # Single-quote the value so backslashes in Windows paths are taken literally.
  input_folder: 'C:\Users\you\Documents\Scans'

output_filename:
  # Output name is built as: {prefix}{middle}{suffix}.pdf
  prefix: ""
  # middle: null = use folder name; "" = omit; "text" = literal text
  middle: ""
  suffix: ""
  # If the output file exists: ask (screen asks; command line = new-name),
  # overwrite, or new-name ("name (2).pdf").
  if_exists: ask

sorting:
  # true  -> combine input files A-Z; false -> Z-A.
  sort_ascending: true

page_normalization:
  # Rescale every page to a uniform paper size (see "What it does" above).
  normalize: true
  # Target paper size: letter, a4, a5, legal, or a3.
  target_page_size: a4

page_selection:
  # Pages to drop from EVERY PDF, like a print dialog: "1, 3-5, 2-end". "" = keep all.
  skip_pages: ""
  # Warn if a PDF doesn't have this many pages (before skipping). null = no check.
  expected_pages: null

ui:
  # Language of the interactive screen (see pdf_combine_String_ID_Translations.yaml).
  language: eng
```

| Key                                  | Type    | Meaning                                                            |
| ------------------------------------ | ------- | ----------------------------------------------------------------- |
| `paths.input_folder`                 | string  | Folder of PDFs to combine. Subfolders are ignored.                |
| `output_filename.prefix`             | string  | Text placed before the middle component.                          |
| `output_filename.middle`             | string/null | `null` = folder name, `""` = omit, `"text"` = literal text.    |
| `output_filename.suffix`             | string  | Text placed after the middle component.                           |
| `output_filename.if_exists`          | string  | `ask`, `overwrite`, or `new-name`. The command line treats `ask` as `new-name`. |
| `sorting.sort_ascending`             | bool    | `true` = merge A-Z, `false` = merge Z-A.                          |
| `page_normalization.normalize`       | bool    | Rescale all pages to a uniform paper size.                        |
| `page_normalization.target_page_size`| string  | `letter`, `a4`, `a5`, `legal`, or `a3`.                           |
| `page_selection.skip_pages`          | string  | Pages to drop from every PDF, like `"1, 3-5, 2-end"`. `""` = keep all.   |
| `page_selection.expected_pages`      | int/null | Flag PDFs that don't have this many pages. `null` = no check.    |
| `ui.language`                        | string  | Language code for the interactive screen.                         |

Any keys you omit from your `pdf_combine.yaml` are backfilled from the built-in
defaults, so a partial config still works. The interactive screen rewrites the
file in a standard commented layout when it saves your answers. To use a
config file somewhere else, set the `PDF_COMBINE_CONFIG` environment variable to
its path.

## Notes & limitations

- The output PDF is written **into the input folder**. What happens when
  `<name>.pdf` already exists is the `if_exists` setting (see
  [If the output exists](#if-the-output-exists)).
- Earlier outputs (`<name>.pdf` and `<name> (n).pdf`) are never inputs, so a
  re-run never merges a previous output into itself. A source PDF that happens
  to be named like that is left out, with a notice. (An older combined PDF saved
  under a *different* name is still picked up; move it out of the folder.)
- Files that fail to read, or whose pages can't be processed, are skipped
  whole with an error message (none of their pages are added); the rest are
  still combined. If no pages can be read at all, the script raises an error.
- Hand-edited values are tidied when the config loads: numbers in text settings
  (such as `skip_pages: 1`) become text, blanks become empty text, and an
  unknown `target_page_size` falls back to `a4` with a warning. Saved settings
  are written with single-quoted strings, so Windows paths are safe to edit.
- Standard page sizes are defined in points (1 pt = 1/72 inch) in the
  `PAGE_SIZES` table inside the script.

## Development

Tests use `pytest`. Install the extra packages into the same venv and run them
from the tool's folder:

```powershell
C:\venvs\pdf_combine\Scripts\python.exe -m pip install --requirement requirements-dev.txt
C:\venvs\pdf_combine\Scripts\python.exe -m pytest
```

## Files

| File                                       | Purpose                                                  |
| ------------------------------------------ | -------------------------------------------------------- |
| `pdf_combine.py`                           | The script and command-line interface.                   |
| `pdf_combine_tui.py`                       | The interactive settings screen.                         |
| `key_reader.py`                            | Waits for one keypress (no Enter) for the screen.        |
| `page_selection.py`                        | Parses skip-page text; finds PDFs with the wrong page count. |
| `pdf_combine_String_ID_Translations.yaml`  | All text shown in the interactive screen, by language.   |
| `translations.py`                          | Loads that translations file.                            |
| `Create-Desktop-Shortcut.ps1`              | Creates the `PDF Combine` desktop icon.                  |
| `pdf_combine.yaml`                         | Your local settings (git-ignored, auto-created).         |
| `pdf_combine.yaml.template`                | Committed template with safe defaults (no personal data). |
| `requirements.txt`                         | The packages to install into the venv.                   |
| `requirements-dev.txt`                     | Adds `pytest`, for running the tests.                    |
| `tests/`                                   | The test suite.                                          |
| `README.md`                                | This file.                                               |
