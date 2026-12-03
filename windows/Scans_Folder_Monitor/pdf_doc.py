# Scans Folder Monitor: open and render a PDF without locking the file
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: page_sizes(), render_scaled().
#
# The whole file is read into memory first and pdfium parses the bytes, so the app
# never holds an open handle on a file OneDrive may want to rewrite or rename.
# Receipts are tens of KB, so this costs nothing.

from pathlib import Path

import pypdfium2 as pdfium
from PySide6.QtGui import QImage


class PdfOpenError(Exception):
    pass


class PdfDoc:
    def __init__(self, doc: 'pdfium.PdfDocument'):
        self._doc = doc
        self.page_count = len(doc)

    @classmethod
    def open(cls, path: str) -> 'PdfDoc':
        try:
            data = Path(path).read_bytes()
            doc = pdfium.PdfDocument(data)
        except Exception as e:            # OSError, PdfiumError, anything pdfium raises on junk
            raise PdfOpenError('%s: %s' % (Path(path).name, e)) from e
        if len(doc) < 1:
            doc.close()
            raise PdfOpenError('%s: no pages' % Path(path).name)
        return cls(doc)

    def page_sizes(self):
        """[(width_pt, height_pt), ...] for every page, without rendering anything."""
        return [tuple(self._doc.get_page_size(i)) for i in range(self.page_count)]

    def render(self, page_index: int, width_px: int) -> QImage:
        page = self._doc[page_index]
        try:
            scale = width_px / page.get_width()
        finally:
            page.close()
        return self.render_scaled(page_index, scale)

    def render_scaled(self, page_index: int, scale: float, crop_bottom_pt: float = 0.0) -> QImage:
        """Render at scale device px per pt. crop_bottom_pt trims that much off the bottom
        (thumbnails of very tall receipts show only their top)."""
        page = self._doc[page_index]
        try:
            bitmap = page.render(scale=scale, crop=(0, crop_bottom_pt, 0, 0), rev_byteorder=True)
            fmt = QImage.Format_RGBA8888 if bitmap.n_channels == 4 else QImage.Format_RGB888
            img = QImage(bitmap.buffer, bitmap.width, bitmap.height, bitmap.stride, fmt)
            return img.copy()             # detach from pdfium's buffer before it is freed
        finally:
            page.close()

    def close(self) -> None:
        if self._doc is not None:
            self._doc.close()
            self._doc = None
