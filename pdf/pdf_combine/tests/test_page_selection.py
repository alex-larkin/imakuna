# Tests for page_selection.py
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import re

import pytest

from page_selection import (
    PageCountMismatch,
    find_page_count_mismatches,
    kept_page_indices,
    parse_page_ranges,
)


def test_parse_blank_is_empty():
    assert parse_page_ranges("") == set()
    assert parse_page_ranges(None) == set()
    assert parse_page_ranges("  ") == set()


def test_parse_list_and_range():
    assert parse_page_ranges("1, 3-5") == {1, 3, 4, 5}


def test_parse_tolerates_spaces_and_empty_items():
    assert parse_page_ranges(" 1 ,3 - 5, ") == {1, 3, 4, 5}


def test_parse_single_page_range():
    assert parse_page_ranges("2-2") == {2}


@pytest.mark.parametrize("bad", ["0", "5-3", "abc", "1-", "-2", "1-2-3", "1.5"])
def test_parse_rejects(bad):
    with pytest.raises(ValueError, match=re.escape(bad.strip())):
        parse_page_ranges(bad)


def test_kept_indices():
    assert kept_page_indices(5, {1, 3}) == [1, 3, 4]


def test_kept_indices_ignores_out_of_range():
    assert kept_page_indices(3, {5, 9}) == [0, 1, 2]


def test_mismatch_wrong_count():
    r = find_page_count_mismatches({"a.pdf": 4, "b.pdf": 3}, 4, set())
    assert r == [PageCountMismatch("b.pdf", 3, 3)]


def test_no_expected_means_no_count_check():
    assert find_page_count_mismatches({"a.pdf": 7}, None, set()) == []


def test_zero_kept_is_mismatch_even_without_expected():
    r = find_page_count_mismatches({"a.pdf": 1, "b.pdf": 3}, None, {1})
    assert r == [PageCountMismatch("a.pdf", 1, 0)]
