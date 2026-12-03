# Tests for cache.py
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

from cache import ByteLRU


def test_evicts_least_recently_used_by_bytes():
    c = ByteLRU(100)
    c.put('a', 'A', 40)
    c.put('b', 'B', 40)
    c.put('c', 'C', 40)                     # 120 > 100: 'a' goes
    assert c.get('a') is None
    assert c.get('b') == 'B' and c.get('c') == 'C'


def test_get_refreshes_recency():
    c = ByteLRU(100)
    c.put('a', 'A', 40)
    c.put('b', 'B', 40)
    c.get('a')
    c.put('c', 'C', 40)                     # 'b' is now the oldest
    assert c.get('b') is None
    assert c.get('a') == 'A'


def test_replacing_a_key_does_not_double_count():
    c = ByteLRU(100)
    c.put('a', 'A', 60)
    c.put('a', 'A2', 60)
    c.put('b', 'B', 40)
    assert c.get('a') == 'A2' and len(c) == 2


def test_oversize_item_still_stored_alone():
    c = ByteLRU(100)
    c.put('a', 'A', 10)
    c.put('big', 'X', 500)                  # never refuse: the page must still be drawable
    assert c.get('big') == 'X' and len(c) == 1


def test_clear():
    c = ByteLRU(100)
    c.put('a', 'A', 10)
    c.clear()
    assert len(c) == 0
