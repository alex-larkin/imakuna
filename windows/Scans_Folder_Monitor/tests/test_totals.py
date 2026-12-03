# Tests for totals.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: per-folder totals.

from totals import FolderTotals, Totals


def test_v2_file_migrates_to_current_folder(tmp_path):
    p = tmp_path / 't.json'
    p.write_text('{"pdfs": 4, "pages": 9}', encoding='utf-8')
    ft = FolderTotals.load(str(p), 'D:\\Scans')
    assert (ft.for_folder('d:\\scans\\').pdfs, ft.for_folder('D:\\Scans').pages) == (4, 9)
    assert (ft.for_folder('D:\\Other').pdfs, ft.for_folder('D:\\Other').pages) == (0, 0)


def test_folders_independent_and_roundtrip(tmp_path):
    p = str(tmp_path / 't.json')
    ft = FolderTotals.load(p, 'D:\\A')
    ft.for_folder('D:\\A').add(2)
    ft.for_folder('D:\\B').add(5)
    ft.for_folder('D:\\A').reset()
    ft.save(p)
    ft2 = FolderTotals.load(p, 'D:\\A')
    assert (ft2.for_folder('D:\\A').pdfs, ft2.for_folder('D:\\B').pages) == (0, 5)


def test_for_folder_returns_same_object():
    ft = FolderTotals({})
    assert ft.for_folder('D:\\A') is ft.for_folder('d:\\a\\')


def test_corrupt_folder_totals_is_zero(tmp_path):
    p = tmp_path / 't.json'
    p.write_text('{"folders": 7}', encoding='utf-8')
    assert FolderTotals.load(str(p), 'D:\\A').for_folder('D:\\A').pdfs == 0
    p.write_text('{"folders": {"d:\\\\a": {"pdfs": "x"}}}', encoding='utf-8')
    assert FolderTotals.load(str(p), 'D:\\A').for_folder('D:\\A').pdfs == 0


def test_missing_folder_totals_file_is_zero(tmp_path):
    assert FolderTotals.load(str(tmp_path / 'none.json'), 'D:\\A').for_folder('D:\\A').pages == 0


def test_missing_file_is_zero(tmp_path):
    t = Totals.load(str(tmp_path / 'none.json'))
    assert (t.pdfs, t.pages) == (0, 0)


def test_corrupt_file_is_zero(tmp_path):
    p = tmp_path / 'bad.json'
    p.write_text('{not json', encoding='utf-8')
    t = Totals.load(str(p))
    assert (t.pdfs, t.pages) == (0, 0)


def test_add_save_load_roundtrip(tmp_path):
    p = str(tmp_path / 't.json')
    t = Totals.load(p)
    t.add(3)
    t.add(0)
    t.save(p)
    t2 = Totals.load(p)
    assert (t2.pdfs, t2.pages) == (2, 3)


def test_reset(tmp_path):
    t = Totals(pdfs=4, pages=9)
    t.reset()
    assert (t.pdfs, t.pages) == (0, 0)
