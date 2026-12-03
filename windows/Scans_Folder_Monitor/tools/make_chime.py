# Chime generator for Scans Folder Monitor
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Writes ../assets/chime.wav: a short, soft two-partial bell (880 Hz + 1320 Hz),
# 44.1 kHz 16-bit mono, peak about -12 dBFS. Stdlib only, so the sound can be
# regenerated or tweaked (edit the constants below) without any audio tools.

import math
import os
import struct
import wave

RATE = 44100
DURATION_S = 0.6
ATTACK_S = 0.005
DECAY_PER_S = 7.0          # higher = shorter ring
PEAK_DBFS = -12.0
PARTIALS = [(880.0, 1.0), (1320.0, 0.5)]

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'chime.wav')


def main():
    peak = 32767 * 10 ** (PEAK_DBFS / 20)
    norm = sum(a for _, a in PARTIALS)
    frames = bytearray()
    for i in range(int(RATE * DURATION_S)):
        t = i / RATE
        env = min(1.0, t / ATTACK_S) * math.exp(-DECAY_PER_S * t)
        s = sum(a * math.sin(2 * math.pi * f * t) for f, a in PARTIALS) / norm
        frames += struct.pack('<h', int(peak * env * s))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with wave.open(OUT, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))
    print('Wrote', os.path.abspath(OUT))


if __name__ == '__main__':
    main()
