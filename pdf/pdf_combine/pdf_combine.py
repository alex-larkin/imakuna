# Written by Claude (Opus 4.5) on 13 Jan, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Config externalized to YAML by Claude (Opus 4.8) on 07 Jun, 2026, for Alex Larkin
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: skip pages, page-count check, exclude previous output, config save/render, command-line options; final-review fixes (config robustness, single-quoted YAML, per-file page errors, same-name notice)
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: A5, if_exists setting, free output name, earlier "(n)" outputs never re-merged; --if-exists (ask = new-name on the command line); null if_exists, same-name notice, strict "(n)" filter; exclusive write for new-name
# Updated by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages

"""pdf_combine.py -- combine all PDFs in a folder into one document.

Settings live in pdf_combine.yaml next to this script (or at the path in the
PDF_COMBINE_CONFIG environment variable). See README.md for full usage,
configuration, and limitations.

combine_pdfs() never prompts. It can drop the same pages from every PDF
(skip_pages, written like a print dialog: "1, 3-5, 2-end"), and can check that each
PDF has expected_pages pages. If any PDF does not, it raises
PageCountMismatchError, or asks the on_mismatch callback whether to continue.
A previously generated output file in the input folder is never re-merged: that
means the exact output name and any "<name> (n).pdf" copy made by
if_exists="new-name". if_exists is "overwrite" (replace the file) or "new-name"
(write "<name> (2).pdf", "(3)", ...). The config also allows "ask", which only
an interface can resolve; combine_pdfs() rejects it.
"""

import copy
import argparse
import json
import os
import re
import sys
from typing import Callable

import yaml
from pypdf import PdfReader, PdfWriter

from page_selection import (
    PageCountMismatch,
    find_page_count_mismatches,
    kept_page_indices,
    parse_page_ranges,
)

# Standard page sizes in points (1 pt = 1/72 inch)
PAGE_SIZES = {
    "letter": (612.0, 792.0),
    "a4":     (595.28, 841.89),
    "a5":     (419.53, 595.28),
    "legal":  (612.0, 1008.0),
    "a3":     (841.89, 1190.55),
}

# ----------------------- CONFIG (YAML-backed) ----------------------------
# Settings come from pdf_combine.yaml; the DEFAULT_* constants below are filled
# from it at import time. Edit the YAML, not the constants. See README.md.

# YAML config filename: same base name as this script, with a .yaml extension.
CONFIG_FILENAME = os.path.splitext(os.path.basename(__file__))[0] + ".yaml"

# Single source of truth for defaults: used to auto-create the config when it is
# missing and to backfill keys a user's config omits. input_folder/middle are
# blank so generated defaults never carry personal paths or filenames.
_DEFAULTS = {
    "paths": {"input_folder": ""},
    "output_filename": {"prefix": "", "middle": "", "suffix": "",
                        "if_exists": "ask"},
    "sorting": {"sort_ascending": True},
    "page_normalization": {"normalize": True, "target_page_size": "a4"},
    "page_selection": {"skip_pages": "", "expected_pages": None},
    "ui": {"language": "eng"},
}

# Values allowed for output_filename.if_exists in the YAML. The core accepts
# only "overwrite" and "new-name"; "ask" means an interface asks each time.
IF_EXISTS_CHOICES = ("ask", "overwrite", "new-name")

# Layout of the rendered YAML: per section, a list of entries. ("#", text) is a
# full-line comment; (key, comment) is a key with an optional trailing comment.
_CONFIG_LAYOUT = [
    ("paths", [
        ("input_folder", "Folder of PDFs to combine (subfolders ignored)"),
    ]),
    ("output_filename", [
        ("#", "Output name: {prefix}{middle}{suffix}.pdf"),
        ("prefix", ""),
        ("#", 'middle: null = folder name; "" = omit; "text" = literal text'),
        ("middle", ""),
        ("suffix", ""),
        ("if_exists", "ask, overwrite, or new-name (command line: ask = new-name)"),
    ]),
    ("sorting", [
        ("sort_ascending", "true = A-Z, false = Z-A"),
    ]),
    ("page_normalization", [
        ("normalize", "rescale all pages to a uniform paper size"),
        ("target_page_size", "letter, a4, a5, legal, or a3"),
    ]),
    ("page_selection", [
        ("skip_pages", 'Pages to drop from EVERY PDF, like a print dialog: "1, 3-5, 2-end". "" = keep all'),
        ("expected_pages", "Warn if a PDF doesn't have this many pages (before skipping). null = no check"),
    ]),
    ("ui", [
        ("language", "TUI language code (see pdf_combine_String_ID_Translations.yaml)"),
    ]),
]

_CONFIG_HEADER = "# pdf_combine.yaml -- settings for pdf_combine.py (auto-created). See README.md."


def _scalar(value) -> str:
    """A YAML scalar. Strings are single-quoted so backslashes in Windows paths
    stay literal and are safe to hand-edit; bool/int/null use JSON (valid YAML)."""
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return json.dumps(value, ensure_ascii=False)


def render_config(cfg: dict) -> str:
    """Render a settings dict as commented YAML (the one layout used everywhere).

    Keys not in the built-in layout are written afterwards, without comments,
    so nothing in a user's config is lost when it is saved.
    """
    lines = [_CONFIG_HEADER, ""]
    known: dict[str, set] = {}
    for section, entries in _CONFIG_LAYOUT:
        values = cfg.get(section)
        if not isinstance(values, dict):
            continue
        known[section] = set()
        lines.append(f"{section}:")
        for key, comment in entries:
            if key == "#":
                lines.append(f"  # {comment}")
                continue
            if key not in values:
                continue
            known[section].add(key)
            line = f"  {key}: {_scalar(values[key])}"
            lines.append(f"{line}   # {comment}" if comment else line)
        for key, val in values.items():
            if key not in known[section]:
                lines.append(f"  {key}: {_scalar(val)}")
        lines.append("")
    for section, values in cfg.items():
        if section in known:
            continue
        if isinstance(values, dict):
            lines.append(f"{section}:")
            lines.extend(f"  {k}: {_scalar(v)}" for k, v in values.items())
        else:
            lines.append(f"{section}: {_scalar(values)}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


_DEFAULT_CONFIG_YAML = render_config(_DEFAULTS)


def _config_path() -> str:
    """Path to the .yaml config: $PDF_COMBINE_CONFIG if set, else next to this script."""
    override = os.environ.get("PDF_COMBINE_CONFIG")
    if override:
        return override
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), CONFIG_FILENAME)


def _deep_merge(base: dict, override: dict) -> dict:
    """Return base updated with override, recursing into nested dicts."""
    result = dict(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = val
    return result


class ConfigError(Exception):
    """The config file exists but can't be read (for example, malformed YAML)."""


def _normalize_config(cfg: dict) -> dict:
    """Coerce hand-edited values to the types the rest of the code expects."""
    for section, key in (("paths", "input_folder"), ("output_filename", "prefix"),
                         ("output_filename", "suffix"), ("page_selection", "skip_pages"),
                         ("ui", "language")):
        values = cfg.get(section)
        if isinstance(values, dict):
            v = values.get(key)
            values[key] = "" if v is None else str(v)
    of = cfg.get("output_filename")
    if isinstance(of, dict) and of.get("middle") is not None:  # None = folder name
        of["middle"] = str(of["middle"])
    if isinstance(of, dict):
        raw = of.get("if_exists")
        choice = (_DEFAULTS["output_filename"]["if_exists"] if raw is None
                  else str(raw).strip().lower())  # null = unset: default, no warning
        if choice not in IF_EXISTS_CHOICES:
            fallback = _DEFAULTS["output_filename"]["if_exists"]
            print(f"Warning: unknown if_exists {of.get('if_exists')!r} in the config; "
                  f"using {fallback!r}. Use one of {', '.join(IF_EXISTS_CHOICES)}.",
                  file=sys.stderr)
            choice = fallback
        of["if_exists"] = choice
    pn = cfg.get("page_normalization")
    if isinstance(pn, dict):
        size = str(pn.get("target_page_size", "")).strip().lower()
        if size not in PAGE_SIZES:
            fallback = _DEFAULTS["page_normalization"]["target_page_size"]
            print(f"Warning: unknown target_page_size {pn.get('target_page_size')!r} in the "
                  f"config; using {fallback!r}. Use one of {', '.join(sorted(PAGE_SIZES))}.",
                  file=sys.stderr)
            size = fallback
        pn["target_page_size"] = size
    return cfg


def load_config() -> dict:
    """
    Load settings from pdf_combine.yaml (see _config_path()).

    Auto-creates the file from built-in defaults (with no personal paths) if it
    is missing, then returns the parsed settings. Any keys absent from the
    user's file are backfilled from the defaults.
    """
    defaults = copy.deepcopy(_DEFAULTS)
    path = _config_path()

    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(_DEFAULT_CONFIG_YAML)
        print(f"Created default config: {path}")
        return defaults

    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        raise ConfigError(f"Can't read the config file {path}: {e}") from None
    if not isinstance(loaded, dict):
        raise ConfigError(f"Can't read the config file {path}: expected 'section: value' settings.")

    return _normalize_config(_deep_merge(defaults, loaded))


def save_config(cfg: dict) -> None:
    """Write cfg to the config file in the standard commented layout."""
    with open(_config_path(), "w", encoding="utf-8") as f:
        f.write(render_config(cfg))


try:
    _CFG = load_config()
except ConfigError:
    # Don't crash at import (a console window would just flash shut). The CLI
    # and the TUI call load_config() again and report the error properly.
    _CFG = copy.deepcopy(_DEFAULTS)

# Constants derived from the YAML config. These feed the function default
# arguments and main(); to change behaviour, edit the .yaml instead.
DEFAULT_INPUT_FOLDER = _CFG["paths"]["input_folder"]

DEFAULT_OUTPUT_PREFIX = _CFG["output_filename"]["prefix"]
DEFAULT_OUTPUT_MIDDLE = _CFG["output_filename"]["middle"]  # None = use folder name
DEFAULT_OUTPUT_SUFFIX = _CFG["output_filename"]["suffix"]

DEFAULT_SORT_ASCENDING = _CFG["sorting"]["sort_ascending"]

DEFAULT_NORMALIZE_PAGE_SIZE = _CFG["page_normalization"]["normalize"]
DEFAULT_TARGET_PAGE_SIZE = _CFG["page_normalization"]["target_page_size"]

# (skip_pages and expected_pages have no DEFAULT_* here: combine_pdfs() leaves
# them off unless the caller passes them; main() and the TUI read them from the YAML.)


class PageCountMismatchError(Exception):
    """Raised when PDFs lack the expected page count and nobody was asked to confirm."""

    def __init__(self, mismatches: list[PageCountMismatch]):
        self.mismatches = mismatches
        names = ", ".join(m.filename for m in mismatches)
        super().__init__(f"{len(mismatches)} PDF(s) don't have the expected page count: {names}")


def _normalize_page(page, target_width: float, target_height: float) -> None:
    """Scale page content to target dimensions; swaps width/height for landscape pages."""
    cur_w = float(page.mediabox.width)
    cur_h = float(page.mediabox.height)
    if cur_w > cur_h:
        # Landscape: use landscape orientation of the target size
        page.scale_to(target_height, target_width)
    else:
        page.scale_to(target_width, target_height)


def output_filename(input_folder: str, prefix: str, middle: str | None, suffix: str) -> str:
    """The output file's name: "{prefix}{middle}{suffix}.pdf". middle None = the folder's name."""
    if middle is None:
        middle = os.path.basename(os.path.normpath(input_folder))
    return f"{prefix}{middle}{suffix}.pdf"


def free_output_path(folder: str, filename: str) -> str:
    """folder/filename if nothing is there, else the first free "<stem> (n).pdf" (n from 2)."""
    path = os.path.join(folder, filename)
    if not os.path.exists(path):
        return path
    stem = os.path.splitext(filename)[0]
    n = 2
    while os.path.exists(os.path.join(folder, f"{stem} ({n}).pdf")):
        n += 1
    return os.path.join(folder, f"{stem} ({n}).pdf")


def is_previous_output(candidate: str, filename: str) -> bool:
    """True if candidate is filename or "<stem> (n).pdf" (n = a positive whole number, ASCII digits), ignoring case."""
    stem = os.path.splitext(filename)[0]
    pattern = re.escape(stem) + r"(?: \([1-9][0-9]*\))?\.pdf"
    return re.fullmatch(pattern, candidate, flags=re.IGNORECASE) is not None


def combine_pdfs(
    input_folder: str,
    output_prefix: str = DEFAULT_OUTPUT_PREFIX,
    output_suffix: str = DEFAULT_OUTPUT_SUFFIX,
    output_middle: str = DEFAULT_OUTPUT_MIDDLE,
    sort_ascending: bool = DEFAULT_SORT_ASCENDING,
    normalize_page_size: bool = DEFAULT_NORMALIZE_PAGE_SIZE,
    target_page_size: str = DEFAULT_TARGET_PAGE_SIZE,
    skip_pages: str = "",
    expected_pages: int | None = None,
    on_mismatch: Callable[[list[PageCountMismatch]], bool] | None = None,
    if_exists: str = "overwrite",
) -> str | None:
    """
    Combine all PDF files in a folder into a single PDF.

    Args:
        input_folder: Path to folder containing PDF files
        output_prefix: Prefix for output filename (e.g., "000_")
        output_suffix: Suffix for output filename (e.g., "_combined_PDFs")
        output_middle: Middle component of filename:
                       None = use folder name, "" = omit, "text" = use custom text
        sort_ascending: True for A-Z sort, False for Z-A
        normalize_page_size: Rescale all pages to a uniform paper size (fixes
                             scanned PDFs appearing oversized next to print-to-PDF pages)
        target_page_size: Target paper size key — "letter", "a4", "a5", "legal", or "a3"
        skip_pages: Pages to drop from every PDF, like a print dialog ("1, 3-5", or "2-end" for page 2 to the last page).
                    "" keeps all pages. Raises ValueError if the text is invalid.
        expected_pages: If set, PDFs with a different page count (before skipping)
                        are reported as mismatches.
        on_mismatch: Called with the list of mismatches. Return True to continue
                     anyway, False to cancel. If None, mismatches raise
                     PageCountMismatchError. Never prompts by itself.
        if_exists: What to do when the output file exists: "overwrite" replaces
                   it; "new-name" writes "<name> (2).pdf" (then 3, ...). Anything
                   else (including the config value "ask") raises ValueError
                   before any file is read. Earlier outputs, plain or "(n)",
                   are always left out of the inputs.

    Returns:
        Path to the combined output PDF file, or None if on_mismatch cancelled.
    """
    if if_exists not in ("overwrite", "new-name"):
        raise ValueError(f"if_exists must be 'overwrite' or 'new-name', not {if_exists!r}")
    if not os.path.isdir(input_folder):
        raise NotADirectoryError(f"Input folder not found: {input_folder}")

    out_name = output_filename(input_folder, output_prefix, output_middle, output_suffix)

    # Find all PDF files in the folder (not in subfolders), except earlier
    # outputs, which must not be merged into themselves.
    all_pdfs = [
        fn for fn in os.listdir(input_folder)
        if fn.lower().endswith('.pdf')
        and os.path.isfile(os.path.join(input_folder, fn))
    ]
    pdf_files = []
    for fn in all_pdfs:
        if fn.lower() == out_name.lower():
            outcome = ("a new name will be used" if if_exists == "new-name"
                       else "it will be replaced")
            print(f"Leaving out {fn}: same name as the output; {outcome}")
        elif is_previous_output(fn, out_name):
            print(f"Leaving out {fn}: an earlier output of this name")
        else:
            pdf_files.append(fn)

    if if_exists == "new-name":
        output_path = free_output_path(input_folder, out_name)
    else:
        output_path = os.path.join(input_folder, out_name)

    if not pdf_files:
        raise ValueError(f"No PDF files found in {input_folder!r}")

    # Sort files
    pdf_files = sorted(pdf_files, reverse=not sort_ascending)

    skip = parse_page_ranges(skip_pages)

    print(f"Input folder: {input_folder}")
    print(f"Found {len(pdf_files)} PDF file(s) to combine")
    print(f"Output file: {os.path.basename(output_path)}")
    print("-" * 50)

    # Read every PDF first so page counts can be checked before writing anything.
    readers = {}
    for idx, filename in enumerate(pdf_files, start=1):
        try:
            readers[filename] = PdfReader(os.path.join(input_folder, filename))
            len(readers[filename].pages)  # force parsing now, so errors surface here
        except Exception as e:
            readers.pop(filename, None)
            print(f"[{idx}/{len(pdf_files)}] ERROR reading {filename}: {e}")

    page_counts = {fn: len(r.pages) for fn, r in readers.items()}
    mismatches = find_page_count_mismatches(page_counts, expected_pages, skip)
    if mismatches:
        if on_mismatch is None:
            raise PageCountMismatchError(mismatches)
        if not on_mismatch(mismatches):
            return None  # the caller reports the cancellation

    # Build the output in memory; only open the file once we know there is something to write.
    writer = PdfWriter()
    total_pages = 0
    target_w, target_h = PAGE_SIZES[target_page_size.lower()]

    for idx, (filename, reader) in enumerate(readers.items(), start=1):
        kept = kept_page_indices(page_counts[filename], skip)
        try:
            # Build this file's pages first; add them only if the whole file works.
            file_pages = []
            for i in kept:
                page = reader.pages[i]
                if normalize_page_size:
                    _normalize_page(page, target_w, target_h)
                file_pages.append(page)
            for page in file_pages:
                writer.add_page(page)
        except Exception as e:
            print(f"[{idx}/{len(readers)}] ERROR reading {filename}: {e}")
            continue
        total_pages += len(kept)
        skipped = page_counts[filename] - len(kept)
        note = f", {skipped} skipped" if skipped else ""
        print(f"[{idx}/{len(readers)}] Added: {filename} ({len(kept)} page(s){note})")

    if total_pages == 0:
        raise ValueError("No pages were left to write (all unreadable or skipped)")

    # Write combined PDF
    print("-" * 50)
    print(f"Writing combined PDF ({total_pages} total pages)...")

    # "xb" for new-name: a file that appeared since free_output_path() raises instead of being replaced.
    with open(output_path, "xb" if if_exists == "new-name" else "wb") as f:
        writer.write(f)

    print(f"Saved: {output_path}")

    return output_path


def _positive_int(value) -> int:
    """Return value as a positive int (an int-valued string like "4" is accepted)."""
    if isinstance(value, bool):
        raise ValueError(f"expected a positive whole number, got {value!r}")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"expected a positive whole number, got {value!r}") from None
    if isinstance(value, float) and value != number:
        raise ValueError(f"expected a positive whole number, got {value!r}")
    if number < 1:
        raise ValueError(f"expected a positive whole number, got {value!r}")
    return number


def _expected_pages_arg(text: str) -> int:
    try:
        return _positive_int(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def _stdin_is_interactive() -> bool:
    """True only when stdin is a real terminal.

    On Windows, sys.stdin.isatty() is also True for the NUL device (e.g. stdin
    redirected from nul), so ask the console API too.
    """
    if not sys.stdin or not sys.stdin.isatty():
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GetStdHandle.restype = wintypes.HANDLE
        mode = wintypes.DWORD()
        return bool(kernel32.GetConsoleMode(kernel32.GetStdHandle(-10), ctypes.byref(mode)))
    return True


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Combine all PDFs in a folder into one. Options you leave out "
                    "come from pdf_combine.yaml. With no folder, from a terminal, "
                    "the interactive screen opens.",
        epilog="Exit codes: 0 done, 1 error, 2 usage, 3 page-count mismatch.",
    )
    p.add_argument("folder", nargs="?", help="folder of PDFs (default: input_folder in the YAML)")
    p.add_argument("--skip-pages", metavar="TEXT",
                   help='pages to drop from every PDF, like a print dialog: "1, 3-5, 2-end"')
    p.add_argument("--expected-pages", type=_expected_pages_arg, metavar="N",
                   help="report PDFs that don't have N pages (before skipping)")
    p.add_argument("--allow-mismatch", action="store_true",
                   help="combine anyway when page counts don't match")
    p.add_argument("--page-size", choices=sorted(PAGE_SIZES), help="target paper size")
    p.add_argument("--no-normalize", action="store_true", help="keep each page's own size")
    p.add_argument("--prefix", help="output filename prefix")
    middle = p.add_mutually_exclusive_group()
    middle.add_argument("--middle", help="output filename middle text")
    middle.add_argument("--middle-from-folder", action="store_true",
                        help="use the folder name as the middle of the output filename")
    p.add_argument("--if-exists", choices=("overwrite", "new-name"), dest="if_exists",
                   help="when the output file exists: replace it, or save under a new name "
                        "like 'file (2).pdf'. If left out, the YAML value is used, where "
                        "'ask' means new-name (the command line cannot ask)")
    p.add_argument("--descending", action="store_true", help="sort Z-A instead of A-Z")
    p.add_argument("--no-tui", action="store_true",
                   help="never open the interactive screen")
    return p


def _warn_and_continue(mismatches: list[PageCountMismatch]) -> bool:
    """--allow-mismatch: print the mismatches as warnings, then continue."""
    print("Warning: these PDFs don't have the expected page count; combining anyway:",
          file=sys.stderr)
    for m in mismatches:
        print(f"  {m.filename}: {m.page_count} pages ({m.kept_count} kept)", file=sys.stderr)
    return True


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the exit code (0 done, 1 error, 2 usage, 3 mismatch)."""
    args = _build_parser().parse_args(argv)

    if args.folder is None and not args.no_tui and _stdin_is_interactive():
        import pdf_combine_tui  # lazy: only the interactive path needs it
        return pdf_combine_tui.run_tui()

    try:
        cfg = load_config()
    except ConfigError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    input_folder = args.folder or cfg["paths"]["input_folder"]
    if not input_folder:
        print("Error: no folder given and 'input_folder' is blank in "
              f"{_config_path()}. Pass a folder, or set input_folder there.", file=sys.stderr)
        return 2

    try:
        expected = args.expected_pages
        if expected is None and cfg["page_selection"]["expected_pages"] is not None:
            expected = _positive_int(cfg["page_selection"]["expected_pages"])
    except ValueError as e:
        print(f"Error: page_selection.expected_pages in {_config_path()}: {e}", file=sys.stderr)
        return 1

    if args.middle_from_folder:
        middle = None
    elif args.middle is not None:
        middle = args.middle
    else:
        middle = cfg["output_filename"]["middle"]
    size = args.page_size or cfg["page_normalization"]["target_page_size"]
    if str(size).lower() not in PAGE_SIZES:
        print(f"Error: unknown page size {size!r}; use one of {', '.join(sorted(PAGE_SIZES))}.",
              file=sys.stderr)
        return 1

    if_exists = args.if_exists or cfg["output_filename"]["if_exists"]
    if if_exists == "ask":
        if_exists = "new-name"

    try:
        combine_pdfs(
            input_folder=input_folder,
            output_prefix=cfg["output_filename"]["prefix"] if args.prefix is None else args.prefix,
            output_suffix=cfg["output_filename"]["suffix"],
            output_middle=middle,
            sort_ascending=False if args.descending else cfg["sorting"]["sort_ascending"],
            normalize_page_size=False if args.no_normalize else cfg["page_normalization"]["normalize"],
            target_page_size=size,
            skip_pages=args.skip_pages if args.skip_pages is not None else cfg["page_selection"]["skip_pages"],
            expected_pages=expected,
            if_exists=if_exists,
            on_mismatch=_warn_and_continue if args.allow_mismatch else None,
        )
    except PageCountMismatchError as e:
        print("Page-count mismatch (use --allow-mismatch to combine anyway):")
        for m in e.mismatches:
            print(f"{m.filename}: {m.page_count} pages ({m.kept_count} kept)")
        return 3
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
