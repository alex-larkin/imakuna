# Scans Folder Monitor: has a new file finished arriving?
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Pure logic, no Qt, no file access: the caller passes in size, attributes and the
# current time. A file is worth trying to open once its size has held still for
# stable_seconds, is above zero, and OneDrive says its bytes are local. If it hasn't
# opened timeout_seconds after its size last changed, the caller reports it as failed.

from dataclasses import dataclass
from typing import Dict, Literal

FILE_ATTRIBUTE_OFFLINE = 0x1000
FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x40000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x400000
NOT_LOCAL_MASK = FILE_ATTRIBUTE_OFFLINE | FILE_ATTRIBUTE_RECALL_ON_OPEN | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS

State = Literal['wait', 'try_open', 'timed_out']


@dataclass
class _Seen:
    first_seen: float
    size: int
    size_since: float


class ReadyTracker:
    def __init__(self, stable_seconds: float, timeout_seconds: float):
        self.stable_seconds = stable_seconds
        self.timeout_seconds = timeout_seconds
        self._seen: Dict[str, _Seen] = {}

    def observe(self, path: str, size: int, attrs: int, now: float) -> State:
        s = self._seen.get(path)
        if s is None:
            s = self._seen[path] = _Seen(now, size, now)
        elif size != s.size:
            s.size, s.size_since = size, now
        # Timeout runs from the last size change, so a slow but progressing download isn't failed.
        if now - s.size_since >= self.timeout_seconds:
            return 'timed_out'
        if size > 0 and not (attrs & NOT_LOCAL_MASK) and now - s.size_since >= self.stable_seconds:
            return 'try_open'
        return 'wait'

    def forget(self, path: str) -> None:
        self._seen.pop(path, None)
