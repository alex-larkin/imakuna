# Scans Folder Monitor: the chime, played through Windows' own PlaySound
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Why not Qt's QSoundEffect: in PySide6 6.12 on Windows it gets stuck after about two
# minutes without audio. play() reports "playing" once and never finishes, and no
# later play() makes a sound, for the rest of the process. Reproduced on 01 Dec, 2026
# with a bare QSoundEffect and no app code. PlaySound opens a fresh stream for every
# call, so there is no long-lived player to go stale.
#
# PlaySound has no volume control and doesn't report when it finishes, so this class:
#   - writes a copy of the WAV with its samples scaled to the volume, once, at startup;
#   - reports "playing" for the WAV's known length, through the same play() /
#     isPlaying() / playingChanged interface the announcer already uses.
# If PlaySound fails it logs, gives a system beep, and never reports "playing", so the
# announcer's watchdog notices and the window shows the failure.

import array
import logging
import os
import sys
import tempfile
import wave
import winsound

from PySide6.QtCore import QObject, QTimer, Signal

log = logging.getLogger(__name__)

PLAY_FLAGS = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
END_MARGIN_MS = 300         # slack after the WAV's length: an idle sound card takes ~1 s to wake


def scaled_copy(src: str, volume: float, dest: str) -> int:
    """Write src to dest with 16-bit samples scaled by volume. Return the length in ms.

    Any other sample width is copied unscaled (louder, but it still plays)."""
    with wave.open(src, 'rb') as r:
        params = r.getparams()
        frames = r.readframes(params.nframes)
    if params.sampwidth == 2 and volume != 1.0:
        samples = array.array('h')
        samples.frombytes(frames)
        if sys.byteorder == 'big':      # WAV data is little-endian
            samples.byteswap()
        samples = array.array('h', (max(-32768, min(32767, int(s * volume))) for s in samples))
        if sys.byteorder == 'big':
            samples.byteswap()
        frames = samples.tobytes()
    with wave.open(dest, 'wb') as w:
        w.setparams(params)
        w.writeframes(frames)
    return int(1000 * params.nframes / params.framerate)


class WinChime(QObject):
    playingChanged = Signal()

    def __init__(self, path: str, volume: float = 1.0, parent=None):
        super().__init__(parent)
        self._path = path
        self._length_ms = 1000
        try:
            dest = os.path.join(tempfile.gettempdir(), 'Scans_Folder_Monitor_chime.wav')
            self._length_ms = scaled_copy(path, volume, dest)
            self._path = dest
        except (OSError, EOFError, wave.Error):
            log.exception('Could not prepare the chime at %d%% volume; using %s as is', volume * 100, path)
        self._playing = False
        self._end_timer = QTimer(self)
        self._end_timer.setSingleShot(True)
        self._end_timer.timeout.connect(self._end)

    def isPlaying(self) -> bool:
        return self._playing

    def play(self) -> None:
        try:
            winsound.PlaySound(self._path, PLAY_FLAGS)
        except RuntimeError:
            log.exception('PlaySound failed for %s', self._path)
            try:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except RuntimeError:
                log.exception('MessageBeep failed too')
            return
        self._playing = True
        self.playingChanged.emit()
        self._end_timer.start(self._length_ms + END_MARGIN_MS)

    def _end(self):
        self._playing = False
        self.playingChanged.emit()
