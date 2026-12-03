# Scans Folder Monitor: folder diffs and what to announce for a group of arrivals
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: settle_group().
#
# Pure logic, no Qt. A "group" is the set of files that became ready within one
# grouping window. A small group is announced file by file; a group larger than
# burst_limit (OneDrive catching up, a re-upload) gets one summary announcement.

import os
from dataclasses import dataclass
from typing import Callable, List, Literal, Optional, Set, Tuple

from history import natural_key


@dataclass(frozen=True)
class Ready:
    path: str
    pages: int          # 0 = could not be opened


@dataclass(frozen=True)
class Announcement:
    kind: Literal['document', 'failed', 'burst']
    pages: int = 0
    count: int = 0
    failed: int = 0


def diff(previous: Set[str], current: Set[str]) -> Tuple[Set[str], Set[str]]:
    """Return (added, removed)."""
    return current - previous, previous - current


def plan_announcements(group: List[Ready], burst_limit: int) -> List[Announcement]:
    if len(group) > burst_limit:
        failed = sum(1 for r in group if r.pages == 0)
        return [Announcement('burst', count=len(group), failed=failed)]
    return [Announcement('document', pages=r.pages) if r.pages > 0 else Announcement('failed')
            for r in group]


def settle_group(group: List[Ready], mtime_of: Callable[[str], Optional[float]]) -> List[Tuple[Ready, float]]:
    """Drop files that vanished before the group was announced; order the rest oldest first.

    mtime_of(path) returns None for a file that no longer exists. Order is
    (mtime, natural name), the same as the history, so the last item is the newest.
    """
    settled = []
    for r in group:
        mtime = mtime_of(r.path)
        if mtime is not None:
            settled.append((r, mtime))
    settled.sort(key=lambda item: (item[1], natural_key(os.path.basename(item[0].path))))
    return settled
