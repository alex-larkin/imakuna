# Scans Folder Monitor: running totals of PDFs and pages since the last Reset
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: one count per folder (FolderTotals).
#
# Persisted as a tiny JSON file so the count survives closing the app. A missing or
# corrupt file reads as zero rather than stopping the app from starting.
#
# 3.0 file shape: {"folders": {"<normcase'd folder path>": {"pdfs": n, "pages": n}}}.
# A 2.0 file ({"pdfs": n, "pages": n}) is moved into the folder selected at load time.

import json
import os
from dataclasses import dataclass
from typing import Dict

from history import norm_folder


@dataclass
class Totals:
    pdfs: int = 0
    pages: int = 0

    @classmethod
    def load(cls, path: str) -> 'Totals':
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return cls(int(data.get('pdfs', 0)), int(data.get('pages', 0)))
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()

    def save(self, path: str) -> None:
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'pdfs': self.pdfs, 'pages': self.pages}, f)
        os.replace(tmp, path)   # atomic: a crash mid-write can't leave a half file

    def add(self, pages: int) -> None:
        self.pdfs += 1
        self.pages += pages

    def reset(self) -> None:
        self.pdfs = 0
        self.pages = 0


def _totals_from(data) -> Totals:
    """A Totals from {"pdfs", "pages"}; anything unreadable is zero."""
    try:
        return Totals(int(data.get('pdfs', 0)), int(data.get('pages', 0)))
    except (ValueError, TypeError, AttributeError):
        return Totals()


class FolderTotals:
    """The totals of every folder the user has watched, keyed by norm_folder(path)."""

    def __init__(self, by_key: Dict[str, Totals]):
        self._by_key = by_key

    @classmethod
    def load(cls, path: str, current_folder: str) -> 'FolderTotals':
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (OSError, ValueError):
            return cls({})
        if not isinstance(data, dict):
            return cls({})
        if 'folders' not in data:                          # a 2.0 file: it belongs to the current folder
            return cls({norm_folder(current_folder): _totals_from(data)})
        folders = data['folders']
        if not isinstance(folders, dict):
            return cls({})
        return cls({norm_folder(k): _totals_from(v) for k, v in folders.items()})

    def for_folder(self, folder: str) -> Totals:
        """That folder's Totals (zero if new). The same object every time, so add/reset stick."""
        return self._by_key.setdefault(norm_folder(folder), Totals())

    def save(self, path: str) -> None:
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'folders': {k: {'pdfs': t.pdfs, 'pages': t.pages} for k, t in self._by_key.items()}}, f)
        os.replace(tmp, path)   # atomic: a crash mid-write can't leave a half file
