# Tests for watcher.py (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.

import os

import pytest

from arrivals import Ready
from make_fixtures import write_pdf
from watcher import FolderWatcher

CFG = {
    'stable_seconds': 0.2,
    'ready_timeout_seconds': 2,
    'group_window_seconds': 0.3,
    'poll_seconds': 0.5,
}


@pytest.fixture
def make_watcher(qtbot):
    made = []

    def _make(folder):
        w = FolderWatcher(str(folder), CFG)
        made.append(w)
        return w
    yield _make
    for w in made:
        w.stop()


def test_existing_files_not_announced(tmp_path, qtbot, make_watcher):
    write_pdf(tmp_path / 'old.pdf', 1)
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.assertNotEmitted(w.group_ready, wait=1500):
        pass


def test_new_pdf_emits_ready(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        path = write_pdf(tmp_path / 'new.pdf', 2)
    assert blocker.args[0] == [Ready(path, 2)]


def test_corrupt_file_emits_failed(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.group_ready, timeout=6000) as blocker:
        (tmp_path / 'bad.pdf').write_bytes(b'junk')
    assert blocker.args[0] == [Ready(str(tmp_path / 'bad.pdf'), 0)]


def test_rename_announces_final_name_once(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    emitted = []
    w.group_ready.connect(emitted.append)
    tmp = write_pdf(tmp_path / '~tmp.pdf', 1)
    qtbot.wait(300)
    final = str(tmp_path / 'final.pdf')
    os.rename(tmp, final)
    qtbot.waitUntil(lambda: len(emitted) > 0, timeout=5000)
    qtbot.wait(1500)
    assert emitted == [[Ready(final, 1)]]


def test_modified_file_not_reannounced(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.group_ready, timeout=5000):
        path = write_pdf(tmp_path / 'a.pdf', 1)
    os.utime(path, None)
    with qtbot.assertNotEmitted(w.group_ready, wait=1500):
        pass


def test_burst_grouped(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        for i in range(6):
            write_pdf(tmp_path / ('b%d.pdf' % i), 1)
    assert len(blocker.args[0]) == 6


def test_deleted_file_emits_removed(tmp_path, qtbot, make_watcher):
    path = write_pdf(tmp_path / 'old.pdf', 1)
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.removed, timeout=3000) as blocker:
        os.remove(path)
    assert blocker.args[0] == path


def test_folder_created_later_is_picked_up(tmp_path, qtbot, make_watcher):
    folder = tmp_path / 'scans'
    w = make_watcher(folder)
    with qtbot.waitSignal(w.folder_available, timeout=1000) as first:
        w.start()
    assert first.args[0] is False
    with qtbot.waitSignal(w.folder_available, timeout=3000) as back:
        folder.mkdir()
    assert back.args[0] is True
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        path = write_pdf(folder / 'new.pdf', 1)
    assert blocker.args[0] == [Ready(path, 1)]


def test_files_present_when_folder_appears_are_not_announced(tmp_path, qtbot, make_watcher):
    folder = tmp_path / 'scans'
    w = make_watcher(folder)
    w.start()
    staging = tmp_path / 'staging'
    staging.mkdir()
    write_pdf(staging / 'old.pdf', 1)
    with qtbot.waitSignal(w.folder_available, timeout=3000):
        os.rename(staging, folder)     # folder appears already holding a document
    with qtbot.assertNotEmitted(w.group_ready, wait=1500):
        pass


def test_transient_scan_error_is_not_folder_missing(tmp_path, qtbot, make_watcher, monkeypatch):
    import watcher as watcher_mod
    w = make_watcher(tmp_path)
    w.start()
    real = watcher_mod.os.scandir

    def boom(path):
        raise PermissionError('OneDrive busy')
    monkeypatch.setattr(watcher_mod.os, 'scandir', boom)
    with qtbot.assertNotEmitted(w.folder_available, wait=200):
        w._rescan()
    monkeypatch.setattr(watcher_mod.os, 'scandir', real)
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        path = write_pdf(tmp_path / 'during.pdf', 1)
    assert blocker.args[0] == [Ready(path, 1)]


def test_file_added_while_folder_gone_is_announced(tmp_path, qtbot, make_watcher):
    folder = tmp_path / 'scans'
    folder.mkdir()
    write_pdf(folder / 'old.pdf', 1)
    w = make_watcher(folder)
    w.start()
    away = tmp_path / 'away'
    with qtbot.waitSignal(w.folder_available, timeout=3000):
        os.rename(folder, away)
    path_away = write_pdf(away / 'new.pdf', 2)
    with qtbot.waitSignal(w.group_ready, timeout=6000) as blocker:
        os.rename(away, folder)
    assert blocker.args[0] == [Ready(str(folder / 'new.pdf'), 2)]


def test_trickling_arrivals_stay_one_group(tmp_path, qtbot, make_watcher):
    cfg = dict(CFG, group_window_seconds=1.0)
    w = FolderWatcher(str(tmp_path), cfg)
    w.start()
    emitted = []
    w.group_ready.connect(emitted.append)
    for i in range(4):
        write_pdf(tmp_path / ('t%d.pdf' % i), 1)
        qtbot.wait(700)                       # each arrives before the window would close
    qtbot.waitUntil(lambda: len(emitted) > 0, timeout=5000)
    qtbot.wait(1500)
    w.stop()
    assert [len(g) for g in emitted] == [4]


def test_set_folder_snapshots_silently_then_announces_new(tmp_path, qtbot, make_watcher):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    write_pdf(b / 'old.pdf', 1)
    w = make_watcher(a)
    w.start()
    with qtbot.waitSignal(w.folder_available, timeout=1000) as sig:
        w.set_folder(str(b))
    assert sig.args[0] is True
    with qtbot.assertNotEmitted(w.group_ready, wait=1500):
        pass
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        path = write_pdf(b / 'new.pdf', 1)
    assert blocker.args[0] == [Ready(path, 1)]


def test_set_folder_same_folder_is_noop(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.assertNotEmitted(w.folder_available, wait=200):
        w.set_folder(str(tmp_path).upper() + '\\')


def test_set_folder_to_missing_reports_unavailable(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.folder_available, timeout=1000) as sig:
        w.set_folder(str(tmp_path / 'nope'))
    assert sig.args[0] is False


def test_set_folder_flushes_collected_group_first(tmp_path, qtbot, make_watcher):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    w = make_watcher(a)
    w.start()
    path = write_pdf(a / 'x.pdf', 1)
    w._finish(Ready(path, 1))                 # collected, group window still open
    with qtbot.waitSignal(w.group_ready, timeout=500) as blocker:
        w.set_folder(str(b))
    assert blocker.args[0] == [Ready(path, 1)]


def test_forget_announced_lets_same_name_chime_again(tmp_path, qtbot, make_watcher):
    w = make_watcher(tmp_path)
    w.start()
    with qtbot.waitSignal(w.group_ready, timeout=5000):
        path = write_pdf(tmp_path / 'a.pdf', 1)
    with qtbot.waitSignal(w.removed, timeout=3000):
        os.remove(path)
    w.forget_announced(path)
    with qtbot.waitSignal(w.group_ready, timeout=5000) as blocker:
        write_pdf(tmp_path / 'a.pdf', 2)
    assert blocker.args[0] == [Ready(path, 2)]


def test_unopenable_logged_once(tmp_path, qtbot, make_watcher, caplog):
    import logging
    caplog.set_level(logging.INFO, logger='watcher')
    w = make_watcher(tmp_path)
    w.start()
    (tmp_path / 'bad.pdf').write_bytes(b'junk')
    qtbot.wait(1800)                          # ~3 open attempts before the 2 s timeout
    assert sum('Not openable yet' in r.getMessage() for r in caplog.records) == 1
