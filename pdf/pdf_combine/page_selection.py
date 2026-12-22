# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages

"""page_selection.py -- pure logic for skipping pages and checking page counts.

Page numbers given by the user are 1-based (like a print dialog); the indices
returned by kept_page_indices() are 0-based, ready for pypdf. "end" stands for
each PDF's own last page ("2-end", "end"), so parsing gives ranges, and the
actual page numbers are worked out per PDF by skipped_pages().
"""

import re
from dataclasses import dataclass

# (start, end), 1-based and inclusive; None means "the last page".
PageRange = tuple[int | None, int | None]

_ITEM = re.compile(r"^(\d+|end)(?:\s*-\s*(\d+|end))?$", re.IGNORECASE)


def _bound(token: str) -> int | None:
    return None if token.lower() == "end" else int(token)


def parse_page_ranges(text: str | None) -> list[PageRange]:
    """Parse "1, 3-5, 8-end" into ranges. None or blank gives an empty list.

    Raises ValueError (message contains the offending item) for anything else.
    """
    if text is None or not text.strip():
        return []
    ranges: list[PageRange] = []
    for raw in text.split(","):
        item = raw.strip()
        if not item:
            continue
        m = _ITEM.match(item)
        if not m:
            raise ValueError(f"Invalid page or range: {item!r}")
        start = _bound(m.group(1))
        end = start if m.group(2) is None else _bound(m.group(2))
        if start is not None and start < 1:
            raise ValueError(f"Page numbers start at 1: {item!r}")
        if start is None and end is not None:
            raise ValueError(f"A range can't start at end: {item!r}")
        if start is not None and end is not None and start > end:
            raise ValueError(f"Range start is after its end: {item!r}")
        ranges.append((start, end))
    return ranges


def skipped_pages(ranges: list[PageRange], page_count: int) -> set[int]:
    """The 1-based pages that `ranges` skip in a PDF of page_count pages."""
    pages: set[int] = set()
    for start, end in ranges:
        first = page_count if start is None else start
        last = page_count if end is None else min(end, page_count)
        pages.update(range(first, last + 1))
    return pages


def kept_page_indices(page_count: int, ranges: list[PageRange]) -> list[int]:
    """0-based indices of the pages to keep, ascending. Out-of-range skips are ignored."""
    skip = skipped_pages(ranges, page_count)
    return [i for i in range(page_count) if (i + 1) not in skip]


@dataclass(frozen=True)
class PageCountMismatch:
    filename: str
    page_count: int
    kept_count: int


def find_page_count_mismatches(
    page_counts: dict[str, int],
    expected_pages: int | None,
    ranges: list[PageRange],
) -> list[PageCountMismatch]:
    """PDFs whose page count differs from expected_pages, or that would keep no pages."""
    result = []
    for filename, page_count in page_counts.items():
        kept = len(kept_page_indices(page_count, ranges))
        wrong = expected_pages is not None and page_count != expected_pages
        if wrong or kept == 0:
            result.append(PageCountMismatch(filename, page_count, kept))
    return result
