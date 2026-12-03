# Test fixtures: small receipt-shaped PDFs
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import pypdfium2 as pdfium


def write_pdf(path, n_pages: int) -> str:
    """Write a blank PDF with n_pages receipt-width pages (226 x 600 pt) and return its path."""
    doc = pdfium.PdfDocument.new()
    for _ in range(n_pages):
        doc.new_page(226, 600)
    doc.save(str(path))
    doc.close()
    return str(path)
