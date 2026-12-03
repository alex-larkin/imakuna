# Tests for pdf_doc.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.

import os

import pytest

from make_fixtures import write_pdf
from pdf_doc import PdfDoc, PdfOpenError


def test_page_count(tmp_path):
    doc = PdfDoc.open(write_pdf(tmp_path / 'a.pdf', 3))
    assert doc.page_count == 3
    doc.close()


def test_render_width(tmp_path):
    doc = PdfDoc.open(write_pdf(tmp_path / 'a.pdf', 1))
    img = doc.render(0, 800)
    assert img.width() == 800
    assert img.height() > 800          # a receipt is taller than it is wide
    doc.close()


@pytest.mark.parametrize('data', [b'', b'not a pdf'])
def test_garbage_raises(tmp_path, data):
    p = tmp_path / 'bad.pdf'
    p.write_bytes(data)
    with pytest.raises(PdfOpenError):
        PdfDoc.open(str(p))


def test_missing_file_raises(tmp_path):
    with pytest.raises(PdfOpenError):
        PdfDoc.open(str(tmp_path / 'gone.pdf'))


def test_file_not_locked(tmp_path):
    path = write_pdf(tmp_path / 'a.pdf', 1)
    doc = PdfDoc.open(path)
    os.rename(path, str(tmp_path / 'renamed.pdf'))   # Windows refuses this if the file is held open
    assert doc.page_count == 1
    doc.close()


def test_page_sizes(tmp_path):
    doc = PdfDoc.open(write_pdf(tmp_path / 'a.pdf', 2))
    assert doc.page_sizes() == [(226, 600), (226, 600)]
    doc.close()


def test_render_scaled_crops_bottom(tmp_path):
    doc = PdfDoc.open(write_pdf(tmp_path / 'a.pdf', 1))
    img = doc.render_scaled(0, 1.0, crop_bottom_pt=400)
    assert (img.width(), img.height()) == (226, 200)
    doc.close()
