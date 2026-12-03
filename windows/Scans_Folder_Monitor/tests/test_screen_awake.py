# Tests for screen_awake.py
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import pytest

from screen_awake import ScreenAwake, should_keep_awake


@pytest.mark.parametrize('enabled,active,last,now,want', [
    (True, True, None, 0, True),
    (True, False, None, 0, False),
    (True, False, 100.0, 100.0 + 14 * 60, True),
    (True, False, 100.0, 100.0 + 15 * 60, False),
    (False, True, 100.0, 100.0, False),
])
def test_policy(enabled, active, last, now, want):
    assert should_keep_awake(enabled, active, last, now, 15) is want


def test_setter_called_only_on_change():
    calls = []
    a = ScreenAwake(setter=lambda on: calls.append(on) or True)
    a.set(True)
    a.set(True)
    a.set(False)
    a.set(False)
    assert calls == [True, False] and a.on is False


def test_failed_setter_is_logged(caplog):
    a = ScreenAwake(setter=lambda on: False)
    a.set(True)
    assert any('SetThreadExecutionState failed' in r.getMessage() for r in caplog.records)
