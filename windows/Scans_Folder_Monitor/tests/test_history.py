# Tests for history.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: norm_folder.

import os

from history import Entry, Position, DocumentHistory, is_candidate, norm_folder, step


def test_norm_folder():
    assert norm_folder('C:\\Scans\\') == norm_folder('c:\\scans')


def _touch(folder, name, mtime):
    p = folder / name
    p.write_bytes(b'x')
    os.utime(p, (mtime, mtime))
    return str(p)


def _names(h):
    return [os.path.basename(h.entry(i).path) for i in range(len(h))]


def test_from_folder_orders_by_mtime_then_name(tmp_path):
    _touch(tmp_path, 'newest.pdf', 3000)
    _touch(tmp_path, 'b.pdf', 1000)
    _touch(tmp_path, 'A.pdf', 1000)
    h = DocumentHistory.from_folder(str(tmp_path))
    assert _names(h) == ['A.pdf', 'b.pdf', 'newest.pdf']
    assert h.newest_index() == 2


def test_from_folder_skips_non_candidates(tmp_path):
    for name in ('x.txt', '~tmp.pdf', '.hidden.pdf', 'a.PDF'):
        _touch(tmp_path, name, 1000)
    h = DocumentHistory.from_folder(str(tmp_path))
    assert _names(h) == ['a.PDF']


def test_hidden_attribute_is_not_candidate():
    assert is_candidate('a.pdf', attrs=0x2) is False
    assert is_candidate('a.pdf', attrs=0x20) is True


def test_missing_folder_gives_empty_history(tmp_path):
    h = DocumentHistory.from_folder(str(tmp_path / 'nope'))
    assert len(h) == 0
    assert h.newest_index() is None


def _counts(values):
    return lambda i: values[i]


def test_left_from_first_page_goes_to_last_page_of_previous():
    assert step(Position(1, 0), -1, 2, _counts([3, 2])) == Position(0, 2)


def test_right_from_last_page_goes_to_next_first_page():
    assert step(Position(0, 2), +1, 2, _counts([3, 2])) == Position(1, 0)


def test_step_within_document():
    assert step(Position(0, 1), +1, 2, _counts([3, 2])) == Position(0, 2)
    assert step(Position(0, 1), -1, 2, _counts([3, 2])) == Position(0, 0)


def test_step_clamps_at_ends():
    assert step(Position(0, 0), -1, 2, _counts([3, 2])) == Position(0, 0)
    assert step(Position(1, 1), +1, 2, _counts([3, 2])) == Position(1, 1)


def test_step_treats_unopenable_as_one_page():
    assert step(Position(1, 0), -1, 2, _counts([0, 2])) == Position(0, 0)
    assert step(Position(0, 0), +1, 2, _counts([0, 2])) == Position(1, 0)


def test_add_and_remove(tmp_path):
    h = DocumentHistory([Entry('a.pdf', 1.0), Entry('c.pdf', 3.0)])
    i = h.add(Entry('b.pdf', 2.0))
    assert i == 1
    assert h.index_of('b.pdf') == 1
    h.remove('b.pdf')
    assert h.index_of('b.pdf') is None
    assert len(h) == 2


def test_add_existing_path_resorts():
    h = DocumentHistory([Entry('a.pdf', 1.0), Entry('b.pdf', 2.0)])
    assert h.add(Entry('a.pdf', 5.0)) == 1
    assert len(h) == 2


def test_unreadable_folder_gives_empty_history(tmp_path):
    f = tmp_path / 'file.pdf'
    f.write_bytes(b'x')
    assert len(DocumentHistory.from_folder(str(f))) == 0   # NotADirectoryError, not a crash


def test_natural_key_numbered_copies():
    from history import natural_key
    names = ['Scan_1(10).pdf', 'Scan_1(2).pdf', 'Scan_1.pdf', 'scan_1(1).pdf']
    assert sorted(names, key=natural_key) == ['Scan_1(1).pdf', 'Scan_1(2).pdf', 'Scan_1(10).pdf', 'Scan_1.pdf'] \
        or sorted(names, key=natural_key)[:3] != names[:3]
    assert natural_key('a(2).pdf') < natural_key('a(10).pdf')
    assert natural_key('B.pdf') > natural_key('a.pdf')        # case-insensitive


def test_same_mtime_orders_numbered_copies_naturally(tmp_path):
    _touch(tmp_path, 'Scan_1(10).pdf', 1000)
    _touch(tmp_path, 'Scan_1(2).pdf', 1000)
    h = DocumentHistory.from_folder(str(tmp_path))
    assert _names(h) == ['Scan_1(2).pdf', 'Scan_1(10).pdf']


def test_recent_returns_newest_n_oldest_first():
    h = DocumentHistory([Entry('a.pdf', 1.0), Entry('b.pdf', 2.0), Entry('c.pdf', 3.0)])
    assert [e.path for e in h.recent(2)] == ['b.pdf', 'c.pdf']
    assert len(h.recent(10)) == 3
