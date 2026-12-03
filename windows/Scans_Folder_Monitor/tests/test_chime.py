# Tests for chime.py (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# PlaySound and MessageBeep are replaced with fakes, so these tests make no sound.

import array
import wave

import chime
from chime import WinChime, scaled_copy


def _wav(path, samples, rate=8000):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array('h', samples).tobytes())
    return str(path)


def _samples(path):
    with wave.open(str(path), 'rb') as r:
        a = array.array('h')
        a.frombytes(r.readframes(r.getnframes()))
        return list(a)


def test_scaled_copy_scales_and_reports_length(tmp_path):
    src = _wav(tmp_path / 'in.wav', [1000, -1000, 32767, -32768] * 2000)   # 8000 frames = 1 s
    ms = scaled_copy(src, 0.5, str(tmp_path / 'out.wav'))
    assert ms == 1000
    assert _samples(tmp_path / 'out.wav')[:4] == [500, -500, 16383, -16384]


def test_play_reports_playing_for_the_wav_length(tmp_path, qtbot, monkeypatch):
    calls = []
    monkeypatch.setattr(chime.winsound, 'PlaySound', lambda path, flags: calls.append((path, flags)))
    monkeypatch.setattr(chime.tempfile, 'gettempdir', lambda: str(tmp_path))
    src = _wav(tmp_path / 'in.wav', [100] * 800)                         # 100 ms
    c = WinChime(src, 0.6)
    states = []
    c.playingChanged.connect(lambda: states.append(c.isPlaying()))
    c.play()
    assert states == [True]
    path, flags = calls[0]
    assert path != src and path.startswith(str(tmp_path))                 # the scaled copy
    assert flags & chime.winsound.SND_ASYNC and flags & chime.winsound.SND_NODEFAULT
    qtbot.waitUntil(lambda: states == [True, False], timeout=1000)


def test_failed_play_beeps_and_never_reports_playing(tmp_path, qtbot, monkeypatch):
    beeps = []

    def broken(path, flags):
        raise RuntimeError('Failed to play sound')
    monkeypatch.setattr(chime.winsound, 'PlaySound', broken)
    monkeypatch.setattr(chime.winsound, 'MessageBeep', lambda kind=0: beeps.append(kind))
    monkeypatch.setattr(chime.tempfile, 'gettempdir', lambda: str(tmp_path))
    c = WinChime(_wav(tmp_path / 'in.wav', [100] * 800), 0.6)
    states = []
    c.playingChanged.connect(lambda: states.append(c.isPlaying()))
    c.play()
    qtbot.wait(200)
    assert states == [] and not c.isPlaying()
    assert beeps == [chime.winsound.MB_ICONEXCLAMATION]


def test_unreadable_wav_falls_back_to_original_path(tmp_path, qtbot, monkeypatch):
    calls = []
    monkeypatch.setattr(chime.winsound, 'PlaySound', lambda path, flags: calls.append(path))
    monkeypatch.setattr(chime.tempfile, 'gettempdir', lambda: str(tmp_path))
    bad = tmp_path / 'bad.wav'
    bad.write_bytes(b'not a wav')
    c = WinChime(str(bad), 0.6)
    c.play()
    assert calls == [str(bad)]
