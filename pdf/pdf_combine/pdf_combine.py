# Written by Claude (Opus 4.5) on 13 Jan, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Config externalized to YAML by Claude (Opus 4.8) on 07 Jun, 2026, for Alex Larkin
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: skip pages, page-count check, exclude previous output, config save/render

"""pdf_combine.py -- combine all PDFs in a folder into one document.

Settings live in pdf_combine.yaml next to this script (or at the path in the
PDF_COMBINE_CONFIG environment variable). See README.md for full usage,
configuration, and limitations.

combine_pdfs() never prompts. It can drop the same pages from every PDF
(skip_pages, written like a print dialog: "1, 3-5"), and can check that each
PDF has expected_pages pages. If any PDF does not, it raises
PageCountMismatchError, or asks the on_mismatch callback whether to continue.
A previously generated output file in the input folder is never re-merged.
"""

import copy
import json
import os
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
    "output_filename": {"prefix": "", "middle": "", "suffix": ""},
    "sorting": {"sort_ascending": True},
    "page_normalization": {"normalize": True, "target_page_size": "a4"},
    "page_selection": {"skip_pages": "", "expected_pages": None},
    "ui": {"language": "eng"},
}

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
    ]),
    ("sorting", [
        ("sort_ascending", "true = A-Z, false = Z-A"),
    ]),
    ("page_normalization", [
        ("normalize", "rescale all pages to a uniform paper size"),
        ("target_page_size", "letter, a4, legal, or a3"),
    ]),
    ("page_selection", [
        ("skip_pages", 'Pages to drop from EVERY PDF, like a print dialog: "1, 3-5". "" = keep all'),
        ("expected_pages", "Warn if a PDF doesn't have this many pages (before skipping). null = no check"),
    ]),
    ("ui", [
        ("language", "TUI language code (see pdf_combine_String_ID_Translations.yaml)"),
    ]),
]

_CONFIG_HEADER = "# pdf_combine.yaml -- settings for pdf_combine.py (auto-created). See README.md."


def _scalar(value) -> str:
    """A YAML scalar. JSON scalars are valid YAML and keep backslashes/null safe."""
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
        print("Set 'input_folder' in that file, then run again.")
        return defaults

    with open(path, "r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f) or {}

    return _deep_merge(defaults, loaded)


def save_config(cfg: dict) -> None:
    """Write cfg to the config file in the standard commented layout."""
    with open(_config_path(), "w", encoding="utf-8") as f:
        f.write(render_config(cfg))


_CFG = load_config()

# Constants derived from the YAML config. These feed the function default
# arguments and main(); to change behaviour, edit the .yaml instead.
DEFAULT_INPUT_FOLDER = _CFG["paths"]["input_folder"]

DEFAULT_OUTPUT_PREFIX = _CFG["output_filename"]["prefix"]
DEFAULT_OUTPUT_MIDDLE = _CFG["output_filename"]["middle"]  # None = use folder name
DEFAULT_OUTPUT_SUFFIX = _CFG["output_filename"]["suffix"]

DEFAULT_SORT_ASCENDING = _CFG["sorting"]["sort_ascending"]

DEFAULT_NORMALIZE_PAGE_SIZE = _CFG["page_normalization"]["normalize"]
DEFAULT_TARGET_PAGE_SIZE = _CFG["page_normalization"]["target_page_size"]

DEFAULT_SKIP_PAGES = _CFG["page_selection"]["skip_pages"]
DEFAULT_EXPECTED_PAGES = _CFG["page_selection"]["expected_pages"]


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
        target_page_size: Target paper size key — "letter", "a4", "legal", or "a3"
        skip_pages: Pages to drop from every PDF, like a print dialog ("1, 3-5").
                    "" keeps all pages. Raises ValueError if the text is invalid.
        expected_pages: If set, PDFs with a different page count (before skipping)
                        are reported as mismatches.
        on_mismatch: Called with the list of mismatches. Return True to continue
                     anyway, False to cancel. If None, mismatches raise
                     PageCountMismatchError. Never prompts by itself.

    Returns:
        Path to the combined output PDF file, or None if on_mismatch cancelled.
    """
    if not os.path.isdir(input_folder):
        raise NotADirectoryError(f"Input folder not found: {input_folder}")

    # Determine middle component of output filename
    if output_middle is None:
        # Use the folder name
        middle = os.path.basename(os.path.normpath(input_folder))
    else:
        # Use the provided string (can be empty)
        middle = output_middle

    # Build output filename
    output_filename = f"{output_prefix}{middle}{output_suffix}.pdf"

    output_path = os.path.join(input_folder, output_filename)

    # Find all PDF files in the folder (not in subfolders), except a previous
    # output file, which must not be merged into itself.
    pdf_files = [
        fn for fn in os.listdir(input_folder)
        if fn.lower().endswith('.pdf')
        and fn.lower() != output_filename.lower()
        and os.path.isfile(os.path.join(input_folder, fn))
    ]

    if not pdf_files:
        raise ValueError(f"No PDF files found in {input_folder!r}")

    # Sort files
    pdf_files = sorted(pdf_files, reverse=not sort_ascending)

    skip = parse_page_ranges(skip_pages)

    print(f"Input folder: {input_folder}")
    print(f"Found {len(pdf_files)} PDF file(s) to combine")
    print(f"Output file: {output_filename}")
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
            print("Cancelled")
            return None

    # Build the output in memory; only open the file once we know there is something to write.
    writer = PdfWriter()
    total_pages = 0
    target_w, target_h = PAGE_SIZES[target_page_size.lower()]

    for filename, reader in readers.items():
        kept = kept_page_indices(page_counts[filename], skip)
        for i in kept:
            page = reader.pages[i]
            if normalize_page_size:
                _normalize_page(page, target_w, target_h)
            writer.add_page(page)
        total_pages += len(kept)
        skipped = page_counts[filename] - len(kept)
        note = f", {skipped} skipped" if skipped else ""
        print(f"Added: {filename} ({len(kept)} page(s){note})")

    if total_pages == 0:
        raise ValueError("No pages were left to write (all unreadable or skipped)")

    # Write combined PDF
    print("-" * 50)
    print(f"Writing combined PDF ({total_pages} total pages)...")

    with open(output_path, "wb") as f:
        writer.write(f)

    print(f"Saved: {output_path}")

    return output_path


def main():
    """
    Main entry point. Processes the folder specified in DEFAULT_INPUT_FOLDER.
    """
    input_folder = DEFAULT_INPUT_FOLDER

    if not input_folder:
        print("Error: Please set DEFAULT_INPUT_FOLDER in the USER CONFIG section.")
        print("       This should be a folder containing PDF files to combine.")
        return

    combine_pdfs(
        input_folder=input_folder,
        output_prefix=DEFAULT_OUTPUT_PREFIX,
        output_suffix=DEFAULT_OUTPUT_SUFFIX,
        output_middle=DEFAULT_OUTPUT_MIDDLE,
        sort_ascending=DEFAULT_SORT_ASCENDING,
        normalize_page_size=DEFAULT_NORMALIZE_PAGE_SIZE,
        target_page_size=DEFAULT_TARGET_PAGE_SIZE,
        skip_pages=DEFAULT_SKIP_PAGES,
        expected_pages=DEFAULT_EXPECTED_PAGES,
    )


if __name__ == "__main__":
    main()
