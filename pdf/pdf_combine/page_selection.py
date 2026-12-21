# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT

"""page_selection.py -- pure logic for skipping pages and checking page counts.

Page numbers given by the user are 1-based (like a print dialog); the indices
returned by kept_page_indices() are 0-based, ready for pypdf.
"""

import re
from dataclasses import dataclass

_SINGLE = re.compile(r"^\d+$")
_RANGE = re.compile(r"^(\d+)\s*-\s*(\d+)$")


def parse_page_ranges(text: str | None) -> set[int]:
    """Parse "1, 3-5" into {1, 3, 4, 5}. None or blank gives an empty set.

    Raises ValueError (message contains the offending item) for anything else.
    """
    if text is None or not text.strip():
        return set()
    pages: set[int] = set()
    for raw in text.split(","):
        item = raw.strip()
        if not item:
            continue
        if _SINGLE.match(item):
            start = end = int(item)
        else:
            m = _RANGE.match(item)
            if not m:
                raise ValueError(f"Invalid page or range: {item!r}")
            start, end = int(m.group(1)), int(m.group(2))
        if start < 1:
            raise ValueError(f"Page numbers start at 1: {item!r}")
        if start > end:
            raise ValueError(f"Range start is after its end: {item!r}")
        pages.update(range(start, end + 1))
    return pages


def kept_page_indices(page_count: int, skip: set[int]) -> list[int]:
    """0-based indices of the pages to keep, ascending. Out-of-range skips are ignored."""
    return [i for i in range(page_count) if (i + 1) not in skip]


@dataclass(frozen=True)
class PageCountMismatch:
    filename: str
    page_count: int
    kept_count: int


def find_page_count_mismatches(
    page_counts: dict[str, int],
    expected_pages: int | None,
    skip: set[int],
) -> list[PageCountMismatch]:
    """PDFs whose page count differs from expected_pages, or that would keep no pages."""
    result = []
    for filename, page_count in page_counts.items():
        kept = len(kept_page_indices(page_count, skip))
        wrong = expected_pages is not None and page_count != expected_pages
        if wrong or kept == 0:
            result.append(PageCountMismatch(filename, page_count, kept))
    return result
