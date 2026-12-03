# Tests for readiness.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

from history import is_candidate
from readiness import ReadyTracker


def _tracker():
    return ReadyTracker(stable_seconds=1.0, timeout_seconds=60.0)


def test_waits_until_size_stable():
    r = _tracker()
    assert r.observe('a.pdf', 100, 0, 0.0) == 'wait'
    assert r.observe('a.pdf', 200, 0, 0.5) == 'wait'
    assert r.observe('a.pdf', 200, 0, 1.0) == 'wait'
    assert r.observe('a.pdf', 200, 0, 1.6) == 'try_open'


def test_zero_size_never_ready():
    r = _tracker()
    for t in (0.0, 2.0, 5.0):
        assert r.observe('a.pdf', 0, 0, t) == 'wait'


def test_not_local_attr_blocks_ready():
    r = _tracker()
    r.observe('a.pdf', 100, 0x400000, 0.0)
    assert r.observe('a.pdf', 100, 0x400000, 5.0) == 'wait'
    assert r.observe('a.pdf', 100, 0, 5.1) == 'try_open'


def test_corrupt_file_times_out():
    r = _tracker()
    r.observe('a.pdf', 100, 0, 0.0)
    assert r.observe('a.pdf', 100, 0, 61.0) == 'timed_out'


def test_forget_restarts_clock():
    r = _tracker()
    r.observe('a.pdf', 100, 0, 0.0)
    r.forget('a.pdf')
    assert r.observe('a.pdf', 100, 0, 61.0) == 'wait'


def test_temp_names_are_not_candidates():
    for name in ('~$x.pdf', '.~x.pdf', 'x.pdf.tmp'):
        assert is_candidate(name) is False


def test_timeout_counts_from_last_size_change():
    r = _tracker()
    for t in range(0, 70, 5):                 # still downloading for 70 s
        assert r.observe('a.pdf', 100 + t, 0, float(t)) != 'timed_out'
    assert r.observe('a.pdf', 165, 0, 125.0) == 'timed_out'
