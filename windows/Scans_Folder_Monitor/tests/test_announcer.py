# Tests for announcer.py (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.
#   Updated by Claude (Claude Opus 5.5) on 01 Dec, 2026: chime_failed/chime_ok signals.

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtTextToSpeech import QTextToSpeech

import announcer
import config
from announcer import Announcer
from arrivals import Announcement


class FakeChime(QObject):
    playingChanged = Signal()

    def __init__(self, log):
        super().__init__()
        self.log = log
        self._playing = False

    def play(self):
        self.log.append('chime')
        self._playing = True
        self.playingChanged.emit()
        QTimer.singleShot(30, self._end)

    def _end(self):
        self._playing = False
        self.playingChanged.emit()

    def isPlaying(self):
        return self._playing


class StuckChime(FakeChime):
    """Like QSoundEffect after it went stale: says it's playing and never finishes."""

    def play(self):
        self.log.append('stuck chime')
        self._playing = True
        self.playingChanged.emit()


class FakeSpeaker(QObject):
    stateChanged = Signal(QTextToSpeech.State)

    def __init__(self, log):
        super().__init__()
        self.log = log
        self.speaking = False

    def say(self, text):
        assert not self.speaking, 'speech overlapped'
        self.speaking = True
        self.log.append(text)
        self.stateChanged.emit(QTextToSpeech.State.Speaking)
        QTimer.singleShot(50, self._end)

    def _end(self):
        self.speaking = False
        self.stateChanged.emit(QTextToSpeech.State.Ready)


def _announcer(log):
    strs, fb = config.strings()
    return Announcer(None, strs, fb, 0.0, chime=FakeChime(log), speaker=FakeSpeaker(log))


def test_text_for(qtbot):
    a = _announcer([])
    assert a.text_for(Announcement('document', pages=1)) == 'One page'
    assert a.text_for(Announcement('document', pages=3)) == '3 pages'
    assert a.text_for(Announcement('failed')) == 'Scan could not be opened'
    assert a.text_for(Announcement('burst', count=6)) == '6 new scans'
    assert a.text_for(Announcement('burst', count=6, failed=1)) == '6 new scans, 1 could not be opened'


def test_queue_order_with_fake_engine(qtbot):
    log = []
    a = _announcer(log)
    a.enqueue(Announcement('document', pages=3))
    a.enqueue(Announcement('burst', count=12))
    qtbot.waitUntil(lambda: len(log) == 4, timeout=3000)
    assert log == ['chime', '3 pages', 'chime', '12 new scans']


def test_missing_speaker_still_chimes_each(qtbot):
    log = []
    strs, fb = config.strings()
    a = Announcer(None, strs, fb, 0.0, chime=FakeChime(log), speaker=None)
    a.enqueue(Announcement('document', pages=1))
    a.enqueue(Announcement('document', pages=2))
    qtbot.waitUntil(lambda: len(log) == 2, timeout=3000)
    assert log == ['chime', 'chime']


def test_chime_disabled_speaks_only(qtbot):
    log = []
    a = _announcer(log)
    a.set_chime_enabled(False)
    a.enqueue(Announcement('document', pages=3))
    qtbot.waitUntil(lambda: len(log) == 1, timeout=3000)
    qtbot.wait(200)
    assert log == ['3 pages']


def test_speech_disabled_chimes_only(qtbot):
    log = []
    a = _announcer(log)
    a.set_speech_enabled(False)
    a.enqueue(Announcement('document', pages=3))
    qtbot.waitUntil(lambda: len(log) == 1, timeout=3000)
    qtbot.wait(200)
    assert log == ['chime']


def test_both_disabled_is_silent(qtbot):
    log = []
    a = _announcer(log)
    a.set_chime_enabled(False)
    a.set_speech_enabled(False)
    a.enqueue(Announcement('document', pages=3))
    qtbot.wait(300)
    assert log == []
    a.set_chime_enabled(True)                 # and the queue isn't stuck afterwards
    a.set_speech_enabled(True)
    a.enqueue(Announcement('document', pages=1))
    qtbot.waitUntil(lambda: len(log) == 2, timeout=3000)
    assert log == ['chime', 'One page']


def test_chime_ok_signal(qtbot):
    log = []
    a = _announcer(log)
    with qtbot.waitSignal(a.chime_ok, timeout=3000):
        a.enqueue(Announcement('document', pages=1))


def test_stuck_chime_emits_failed_and_still_speaks(qtbot, monkeypatch):
    monkeypatch.setattr(announcer, 'CHIME_WATCHDOG_MS', 100)
    log, failed = [], []
    strs, fb = config.strings()
    a = Announcer(None, strs, fb, 0.0, chime=StuckChime(log), speaker=FakeSpeaker(log))
    a.chime_failed.connect(lambda: failed.append(1))
    a.enqueue(Announcement('document', pages=2))
    a.enqueue(Announcement('document', pages=1))
    qtbot.waitUntil(lambda: len(log) == 4, timeout=3000)
    assert log == ['stuck chime', '2 pages', 'stuck chime', 'One page']
    assert len(failed) == 2
