# Scans Folder Monitor: chime + spoken page count, one announcement at a time
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: chime/speech switches.
#   Updated by Claude (Claude Opus 5.5) on 01 Dec, 2026: chime plays through WinChime
#   (QSoundEffect went silent after ~2 minutes idle); chime_failed/chime_ok signals.
#
# Each announcement is: play the chime, wait for it to finish, speak the text, wait
# for speech to finish, then start the next. Speech is never cut off - an interrupted
# page count defeats checking by ear. Watchdog timers move the queue on if the sound
# or speech engine never reports back, so a broken audio device can't stall it.
# The toolbar can switch the chime and the speech off separately; each switch is
# read as an announcement starts. With both off, announcements are dropped (the
# window shows a red MUTED marker so that state is never invisible).
# A chime that doesn't finish in time emits chime_failed (the window shows a red
# CHIME FAILED marker); the next one that does emits chime_ok.

import logging
from collections import deque

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtTextToSpeech import QTextToSpeech

from arrivals import Announcement
from chime import WinChime
from config import text

log = logging.getLogger(__name__)

CHIME_WATCHDOG_MS = 3000
SPEECH_WATCHDOG_MS = 15000
CHIME_VOLUME = 0.6
_DEFAULT = object()   # 'build the real engine'; None means 'no engine'


class Announcer(QObject):
    chime_failed = Signal()
    chime_ok = Signal()

    def __init__(self, chime_path, strings, fallbacks, voice_rate=0.0,
                 chime=_DEFAULT, speaker=_DEFAULT, parent=None):
        super().__init__(parent)
        self._strings, self._fallbacks = strings, fallbacks
        self._queue = deque()
        self._stage = 'idle'            # idle -> chime -> speak -> between -> (next or idle)
        self._current = None
        self._chime_on = True
        self._speech_on = True

        if chime is _DEFAULT:
            chime = None
        if chime is None and chime_path:
            chime = WinChime(chime_path, CHIME_VOLUME, self)
        self._chime = chime
        if self._chime is not None:
            self._chime.playingChanged.connect(self._on_chime_changed)

        if speaker is _DEFAULT:
            speaker = self._make_speaker(voice_rate)
        self._speaker = speaker
        if self._speaker is not None:
            self._speaker.stateChanged.connect(self._on_speech_state)

        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._on_watchdog)

    def _make_speaker(self, voice_rate):
        try:
            tts = QTextToSpeech(self)
            tts.setRate(voice_rate)
            return tts
        except Exception:
            log.exception('Text-to-speech unavailable; chimes only')
            return None

    # -- public ----------------------------------------------------------------

    def text_for(self, a: Announcement) -> str:
        s, fb = self._strings, self._fallbacks
        if a.kind == 'document':
            return text(s, fb, 'speak_one_page') if a.pages == 1 else text(s, fb, 'speak_n_pages', n=a.pages)
        if a.kind == 'failed':
            return text(s, fb, 'speak_scan_failed')
        msg = text(s, fb, 'speak_n_new_scans', n=a.count)
        if a.failed:
            msg += text(s, fb, 'speak_n_failed_suffix', n=a.failed)
        return msg

    def set_chime_enabled(self, on: bool) -> None:
        self._chime_on = bool(on)

    def set_speech_enabled(self, on: bool) -> None:
        self._speech_on = bool(on)

    def enqueue(self, a: Announcement) -> None:
        if not (self._chime_on or self._speech_on):
            log.info('Muted, not announced: %s', self.text_for(a))
            return
        self._queue.append(a)
        if self._stage == 'idle':
            self._next()

    # -- state machine ---------------------------------------------------------

    def _next(self):
        if not self._queue:
            self._stage = 'idle'
            return
        self._current = self._queue.popleft()
        log.info('Announce: %s', self.text_for(self._current))
        if self._chime is not None and self._chime_on:
            self._stage = 'chime'
            self._watchdog.start(CHIME_WATCHDOG_MS)
            self._chime.play()
        else:
            self._speak()

    def _on_chime_changed(self):
        if self._stage == 'chime' and not self._chime.isPlaying():
            self.chime_ok.emit()
            self._speak()

    def _speak(self):
        self._watchdog.stop()
        if self._speaker is None or not self._speech_on:
            self._done()
            return
        self._stage = 'speak'
        self._watchdog.start(SPEECH_WATCHDOG_MS)
        self._speaker.say(self.text_for(self._current))

    def _on_speech_state(self, state):
        if self._stage != 'speak':
            return
        if state == QTextToSpeech.State.Ready:
            self._done()
        elif state == QTextToSpeech.State.Error:
            log.warning('Speech engine error; continuing')
            self._done()

    def _on_watchdog(self):
        log.warning('Audio watchdog fired during %s stage; moving on', self._stage)
        if self._stage == 'chime':
            self.chime_failed.emit()
            self._speak()
        elif self._stage == 'speak':
            self._done()

    def _done(self):
        self._watchdog.stop()
        self._stage = 'between'      # not idle: enqueue() must not start a second chain
        self._current = None
        # Defer so a synchronous Ready from the engine can't recurse into the next say().
        QTimer.singleShot(0, self._next)
