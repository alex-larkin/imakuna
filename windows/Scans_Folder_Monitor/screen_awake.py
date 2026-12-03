# Scans Folder Monitor: keep the display on while scanning
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# The rule (a design decision): the display stays on while the window is active, OR
# for keep_screen_on_minutes after the last scan arrived. Otherwise Windows' normal
# sleep and lock timers run, so a forgotten background window can't drain a battery.
#
# SetThreadExecutionState is what media players use. Its flags belong to the calling
# THREAD, so ScreenAwake must only be used from the GUI thread.

import ctypes
import logging
from typing import Callable, Optional

log = logging.getLogger(__name__)

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def should_keep_awake(enabled: bool, active: bool, last_arrival: Optional[float], now: float,
                      hold_minutes: float) -> bool:
    """True if the display should be kept on. Times are time.monotonic() seconds."""
    if not enabled:
        return False
    recent = last_arrival is not None and now - last_arrival < hold_minutes * 60
    return active or recent


def _win_set(on: bool) -> bool:
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if on else 0)
    return ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags)) != 0


class ScreenAwake:
    def __init__(self, setter: Callable[[bool], bool] = _win_set):
        self._setter = setter
        self.on = False

    def set(self, on: bool) -> None:
        on = bool(on)
        if on == self.on:
            return
        self.on = on
        if not self._setter(on):
            log.warning('SetThreadExecutionState failed (wanted screen %s)', 'on' if on else 'free')
            return
        log.info('Screen kept on' if on else 'Screen allowed to sleep')
