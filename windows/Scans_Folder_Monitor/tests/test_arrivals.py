# Tests for arrivals.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.

from arrivals import Announcement, Ready, diff, plan_announcements


def test_diff():
    added, removed = diff({'a', 'b'}, {'b', 'c'})
    assert added == {'c'}
    assert removed == {'a'}


def test_small_group_announced_individually():
    result = plan_announcements([Ready('a', 2), Ready('b', 0)], burst_limit=5)
    assert result == [Announcement('document', pages=2), Announcement('failed')]


def test_burst_over_limit():
    group = [Ready(str(i), 1) for i in range(5)] + [Ready('bad', 0)]
    assert plan_announcements(group, burst_limit=5) == [Announcement('burst', count=6, failed=1)]


def test_exactly_limit_is_not_burst():
    group = [Ready(str(i), 1) for i in range(5)]
    result = plan_announcements(group, burst_limit=5)
    assert result == [Announcement('document', pages=1)] * 5


def test_settle_group_drops_missing():
    from arrivals import settle_group
    group = [Ready('gone.pdf', 1), Ready('here.pdf', 2)]
    mtimes = {'here.pdf': 5.0}
    assert settle_group(group, mtimes.get) == [(Ready('here.pdf', 2), 5.0)]


def test_settle_group_orders_by_mtime_then_natural_name():
    from arrivals import settle_group
    group = [Ready('x(10).pdf', 1), Ready('x(2).pdf', 1), Ready('early.pdf', 1)]
    mtimes = {'x(10).pdf': 9.0, 'x(2).pdf': 9.0, 'early.pdf': 1.0}
    assert [r.path for r, _ in settle_group(group, mtimes.get)] == ['early.pdf', 'x(2).pdf', 'x(10).pdf']
