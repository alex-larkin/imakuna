# Scans Folder Monitor: the newest documents, open in memory
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# The strip and carousel show only the newest max_documents documents. sync() makes
# this store match a list of history entries: documents it already holds are reused
# (each PDF is parsed once), new ones are opened, and ones that dropped off are
# closed. PDFs are opened from bytes (pdf_doc), so nothing here locks a file.
# A PDF that can't be opened stays in the list as a one-page error card.

import logging
import os
from dataclasses import dataclass
from typing import List, Optional, Tuple

from history import Entry
from pdf_doc import PdfDoc, PdfOpenError

log = logging.getLogger(__name__)

FAILED_SIZE = (226.0, 300.0)      # error card size in pt: about a receipt's width


@dataclass
class Doc:
    path: str
    mtime: float
    sizes: List[Tuple[float, float]]       # (width_pt, height_pt) per page
    pdf: Optional[PdfDoc]                  # None = could not be opened

    @property
    def failed(self) -> bool:
        return self.pdf is None

    @property
    def page_count(self) -> int:
        return len(self.sizes)


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


class DocStore:
    def __init__(self):
        self.docs: List[Doc] = []

    def sync(self, entries: List[Entry]) -> None:
        held = {_norm(d.path): d for d in self.docs}
        new_docs = []
        for e in entries:
            d = held.pop(_norm(e.path), None)
            if d is None or d.failed or d.mtime != e.mtime:
                # New, changed on disk, or failed last time (OneDrive may still have been
                # writing it): (re)open. A failed file is retried on every sync - cheap.
                if d is not None and d.pdf is not None:
                    d.pdf.close()
                d = self._open(e)
            new_docs.append(d)
        for d in held.values():            # dropped off the end or removed from the folder
            if d.pdf is not None:
                d.pdf.close()
        self.docs = new_docs

    @staticmethod
    def _open(e: Entry) -> Doc:
        try:
            pdf = PdfDoc.open(e.path)
            return Doc(e.path, e.mtime, pdf.page_sizes(), pdf)
        except PdfOpenError as err:
            log.warning('Cannot open %s', err)
            return Doc(e.path, e.mtime, [FAILED_SIZE], None)

    def index_of(self, path: str) -> Optional[int]:
        norm = _norm(path)
        for i, d in enumerate(self.docs):
            if _norm(d.path) == norm:
                return i
        return None

    def close(self) -> None:
        self.sync([])
