# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT

"""Tests for combine_pdfs() skip pages, mismatch handling, and config rendering."""

import pytest
import yaml
from pypdf import PdfReader, PdfWriter

from page_selection import PageCountMismatch
from pdf_combine import PageCountMismatchError, combine_pdfs, render_config


def make_pdf(path, pages):
    """Write a PDF of blank pages; page i (0-based) has width 612 + i."""
    writer = PdfWriter()
    for i in range(pages):
        writer.add_blank_page(width=612 + i, height=792)
    with open(path, "wb") as f:
        writer.write(f)


def widths(path):
    return [round(float(p.mediabox.width)) for p in PdfReader(path).pages]


def combine(folder, **kw):
    kw.setdefault("normalize_page_size", False)
    kw.setdefault("output_middle", "out")
    return combine_pdfs(str(folder), **kw)


def test_skip_pages_applied_to_every_pdf(tmp_path):
    make_pdf(tmp_path / "a.pdf", 3)
    make_pdf(tmp_path / "b.pdf", 3)
    out = combine(tmp_path, skip_pages="1")
    assert widths(out) == [613, 614, 613, 614]


def test_existing_output_is_not_an_input(tmp_path):
    make_pdf(tmp_path / "a.pdf", 3)
    make_pdf(tmp_path / "b.pdf", 3)
    out1 = combine(tmp_path)
    assert len(PdfReader(out1).pages) == 6
    out2 = combine(tmp_path, expected_pages=3)  # would raise if out.pdf were an input
    assert len(PdfReader(out2).pages) == 6


def test_mismatch_without_callback_raises(tmp_path):
    make_pdf(tmp_path / "a.pdf", 4)
    make_pdf(tmp_path / "b.pdf", 3)
    with pytest.raises(PageCountMismatchError) as exc:
        combine(tmp_path, expected_pages=4)
    assert exc.value.mismatches == [PageCountMismatch("b.pdf", 3, 3)]
    assert not (tmp_path / "out.pdf").exists()


def test_mismatch_callback_false_cancels(tmp_path):
    make_pdf(tmp_path / "a.pdf", 4)
    make_pdf(tmp_path / "b.pdf", 3)
    seen = []

    def cb(m):
        seen.append(m)
        return False

    assert combine(tmp_path, expected_pages=4, on_mismatch=cb) is None
    assert seen == [[PageCountMismatch("b.pdf", 3, 3)]]
    assert not (tmp_path / "out.pdf").exists()


def test_mismatch_callback_true_continues(tmp_path):
    make_pdf(tmp_path / "a.pdf", 4)
    make_pdf(tmp_path / "b.pdf", 3)
    out = combine(tmp_path, expected_pages=4, on_mismatch=lambda m: True)
    assert len(PdfReader(out).pages) == 7


def test_all_pages_skipped_raises_without_writing(tmp_path):
    make_pdf(tmp_path / "a.pdf", 1)
    make_pdf(tmp_path / "b.pdf", 1)
    with pytest.raises(ValueError):
        combine(tmp_path, skip_pages="1", on_mismatch=lambda m: True)
    assert not (tmp_path / "out.pdf").exists()


def test_render_config_round_trips():
    cfg = {
        "paths": {"input_folder": "C:\\Users\\x\\Scans"},
        "output_filename": {"prefix": "", "middle": None, "suffix": "_c"},
        "sorting": {"sort_ascending": True},
        "page_normalization": {"normalize": False, "target_page_size": "a4"},
        "page_selection": {"skip_pages": "1, 3-5", "expected_pages": None},
        "ui": {"language": "eng"},
    }
    assert yaml.safe_load(render_config(cfg)) == cfg
