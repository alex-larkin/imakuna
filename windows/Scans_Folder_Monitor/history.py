# Scans Folder Monitor: document history and page stepping
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: natural name order, recent().
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: norm_folder().
#
# Pure logic, no Qt. The history is every candidate PDF in the watched folder,
# oldest first by (mtime, natural name order - so "(2)" comes before "(10)"). step() moves one page left or right
# across document boundaries, so Left from page 1 of a document lands on the LAST
# page of the document before it.

import os
import re
from bisect import insort
from dataclasses import dataclass
from typing import Callable, List, Optional

FILE_ATTRIBUTE_HIDDEN = 0x2


@dataclass(frozen=True)
class Entry:
    path: str
    mtime: float


@dataclass(frozen=True)
class Position:
    document: int
    page: int


def is_candidate(name: str, attrs: int = 0) -> bool:
    """True for a finished-looking PDF: *.pdf, not a ~temp or .dotfile, not hidden."""
    if not name.lower().endswith('.pdf'):
        return False
    if name.startswith(('~', '.')):
        return False
    return not (attrs & FILE_ATTRIBUTE_HIDDEN)


def norm_folder(path: str) -> str:
    """Comparison key for a folder path: case-insensitive, no trailing separator."""
    return os.path.normcase(os.path.normpath(path))


def natural_key(name: str) -> tuple:
    """Case-insensitive sort key that compares runs of digits as numbers."""
    # re.split with a capture group alternates text, digits, text, ... so the types
    # at each position always match and the tuples compare cleanly.
    return tuple(int(part) if part.isdigit() else part.lower() for part in re.split(r'(\d+)', name))


def _key(entry: Entry):
    return (entry.mtime, natural_key(os.path.basename(entry.path)))


class DocumentHistory:
    def __init__(self, entries: List[Entry]):
        self._entries = sorted(entries, key=_key)

    @classmethod
    def from_folder(cls, folder: str) -> 'DocumentHistory':
        entries = []
        try:
            with os.scandir(folder) as it:
                for de in it:
                    if not de.is_file():
                        continue
                    st = de.stat()
                    if is_candidate(de.name, getattr(st, 'st_file_attributes', 0)):
                        entries.append(Entry(de.path, st.st_mtime))
        except OSError:        # missing, not a folder, access denied: empty, never a crash
            pass
        return cls(entries)

    def __len__(self) -> int:
        return len(self._entries)

    def entry(self, i: int) -> Entry:
        return self._entries[i]

    def index_of(self, path: str) -> Optional[int]:
        norm = os.path.normcase(path)
        for i, e in enumerate(self._entries):
            if os.path.normcase(e.path) == norm:
                return i
        return None

    def add(self, entry: Entry) -> int:
        if self.index_of(entry.path) is not None:
            self.remove(entry.path)
        insort(self._entries, entry, key=_key)
        return self.index_of(entry.path)

    def remove(self, path: str) -> None:
        i = self.index_of(path)
        if i is not None:
            del self._entries[i]

    def recent(self, n: int) -> List[Entry]:
        """The newest n entries, oldest first."""
        return list(self._entries[-n:]) if n > 0 else []

    def newest_index(self) -> Optional[int]:
        return len(self._entries) - 1 if self._entries else None


def step(pos: Position, delta: int, n_documents: int,
         page_count_of: Callable[[int], int]) -> Position:
    """Move one page by delta (-1 or +1) across documents; clamp at both ends.

    page_count_of(i) may return 0 for a PDF that can't be opened; that counts as 1 page.
    """
    def count(i):
        return max(1, page_count_of(i))

    if delta < 0:
        if pos.page > 0:
            return Position(pos.document, pos.page - 1)
        if pos.document > 0:
            prev = pos.document - 1
            return Position(prev, count(prev) - 1)
        return pos
    if pos.page < count(pos.document) - 1:
        return Position(pos.document, pos.page + 1)
    if pos.document < n_documents - 1:
        return Position(pos.document + 1, 0)
    return pos
