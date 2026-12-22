# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: single-quoted YAML, same-name notice, per-file page errors; A5, if_exists, free output name, previous-output filter; exclusive new-name write
# Updated by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages

"""Tests for combine_pdfs() skip pages, mismatch handling, and config rendering."""

import pytest
import yaml
from pypdf import PdfReader, PdfWriter

from page_selection import PageCountMismatch
from pdf_combine import (
    PAGE_SIZES,
    PageCountMismatchError,
    combine_pdfs,
    free_output_path,
    is_previous_output,
    render_config,
)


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


def test_skip_to_end_keeps_first_page_of_each(tmp_path):
    make_pdf(tmp_path / "a.pdf", 3)
    make_pdf(tmp_path / "b.pdf", 2)
    out = combine(tmp_path, skip_pages="2-end")
    assert widths(out) == [612, 612]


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


def test_render_config_writes_strings_single_quoted():
    cfg = {"paths": {"input_folder": "C:\\Users\\x\\It's Scans"},
           "output_filename": {"prefix": "a", "middle": None, "suffix": ""},
           "sorting": {"sort_ascending": True}}
    text = render_config(cfg)
    assert "input_folder: 'C:\\Users\\x\\It''s Scans'" in text
    assert "prefix: 'a'" in text
    assert "middle: null" in text and "sort_ascending: true" in text
    assert yaml.safe_load(text) == cfg


def test_source_with_output_name_is_left_out_with_a_notice(tmp_path, capsys):
    make_pdf(tmp_path / "a.pdf", 1)
    make_pdf(tmp_path / "out.pdf", 2)
    out = combine(tmp_path)
    assert len(PdfReader(out).pages) == 1
    assert "Leaving out out.pdf: same name as the output; it will be replaced" in capsys.readouterr().out


def test_page_level_error_skips_only_that_file(tmp_path, monkeypatch, capsys):
    import pdf_combine
    make_pdf(tmp_path / "a.pdf", 2)
    make_pdf(tmp_path / "b.pdf", 3)   # page widths 612, 613, 614
    real = pdf_combine._normalize_page

    def flaky(page, w, h):
        if round(float(page.mediabox.width)) == 614:   # only b.pdf has a 614-wide page
            raise RuntimeError("bad page")
        real(page, w, h)

    monkeypatch.setattr(pdf_combine, "_normalize_page", flaky)
    out = combine(tmp_path, normalize_page_size=True)
    assert len(PdfReader(out).pages) == 2     # only a.pdf; nothing of b.pdf leaked in
    assert "ERROR reading b.pdf: bad page" in capsys.readouterr().out


def test_cancel_does_not_print_cancelled(tmp_path, capsys):
    make_pdf(tmp_path / "a.pdf", 4)
    make_pdf(tmp_path / "b.pdf", 3)
    assert combine(tmp_path, expected_pages=4, on_mismatch=lambda m: False) is None
    assert "Cancelled" not in capsys.readouterr().out


def test_a5_page_size(tmp_path):
    assert PAGE_SIZES["a5"] == (419.53, 595.28)
    make_pdf(tmp_path / "a.pdf", 1)
    out = combine(tmp_path, normalize_page_size=True, target_page_size="a5")
    assert float(PdfReader(out).pages[0].mediabox.width) == pytest.approx(419.53)


def test_free_output_path(tmp_path):
    folder = str(tmp_path)
    assert free_output_path(folder, "out.pdf") == str(tmp_path / "out.pdf")
    (tmp_path / "out.pdf").write_bytes(b"x")
    assert free_output_path(folder, "out.pdf") == str(tmp_path / "out (2).pdf")
    (tmp_path / "out (2).pdf").write_bytes(b"x")
    assert free_output_path(folder, "out.pdf") == str(tmp_path / "out (3).pdf")
    (tmp_path / "out (2).pdf").unlink()
    (tmp_path / "out (3).pdf").write_bytes(b"x")
    assert free_output_path(folder, "out.pdf") == str(tmp_path / "out (2).pdf")


def test_previous_output_filter():
    for name in ("out.pdf", "OUT.PDF", "out (2).pdf", "out (12).pdf"):
        assert is_previous_output(name, "out.pdf"), name
    for name in ("out (0).pdf", "out (02).pdf", "out (\u0662).pdf", "out(2).pdf", "out (2) notes.pdf", "out (a).pdf", "out (2).pdf.bak", "other.pdf"):
        assert not is_previous_output(name, "out.pdf"), name
    assert is_previous_output("scan [a]+ (2).pdf", "scan [a]+.pdf")
    assert not is_previous_output("scan a+.pdf", "scan [a]+.pdf")


def test_new_name_reruns_never_merge_earlier_outputs(tmp_path):
    make_pdf(tmp_path / "a.pdf", 1)
    make_pdf(tmp_path / "b.pdf", 1)
    outs = [combine(tmp_path, if_exists="new-name") for _ in range(3)]
    assert [o.endswith(n) for o, n in zip(outs, ("out.pdf", "out (2).pdf", "out (3).pdf"))] == [True] * 3
    assert [len(PdfReader(o).pages) for o in outs] == [2, 2, 2]


def test_overwrite_replaces_plain_name(tmp_path):
    make_pdf(tmp_path / "a.pdf", 1)
    make_pdf(tmp_path / "b.pdf", 1)
    make_pdf(tmp_path / "out (2).pdf", 1)
    before = (tmp_path / "out (2).pdf").read_bytes()
    combine(tmp_path, if_exists="overwrite")
    out = combine(tmp_path, if_exists="overwrite")
    assert out.endswith("out.pdf") and len(PdfReader(out).pages) == 2
    assert (tmp_path / "out (2).pdf").read_bytes() == before


def test_bad_if_exists_raises(tmp_path):
    make_pdf(tmp_path / "a.pdf", 1)
    with pytest.raises(ValueError):
        combine(tmp_path, if_exists="ask")
    assert not (tmp_path / "out.pdf").exists()


def test_same_name_notice_is_accurate_for_new_name(tmp_path, capsys):
    make_pdf(tmp_path / "a.pdf", 1)
    make_pdf(tmp_path / "out.pdf", 2)
    out = combine(tmp_path, if_exists="new-name")
    text = capsys.readouterr().out
    assert out == str(tmp_path / "out (2).pdf")
    assert "it will be replaced" not in text
    assert "a new name will be used" in text


def test_new_name_never_overwrites_a_file_that_appears_late(tmp_path, monkeypatch):
    import pdf_combine
    w = PdfWriter()
    w.add_blank_page(width=612, height=792)
    with open(tmp_path / "a.pdf", "wb") as f:
        w.write(f)
    taken = tmp_path / "out (2).pdf"
    taken.write_bytes(b"precious")
    monkeypatch.setattr(pdf_combine, "free_output_path", lambda folder, name: str(taken))
    with pytest.raises(OSError):
        pdf_combine.combine_pdfs(input_folder=str(tmp_path), output_middle="out",
                                 if_exists="new-name")
    assert taken.read_bytes() == b"precious"
