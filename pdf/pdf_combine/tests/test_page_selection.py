# Tests for page_selection.py
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages

import re

import pytest

from page_selection import (
    PageCountMismatch,
    find_page_count_mismatches,
    kept_page_indices,
    parse_page_ranges,
    skipped_pages,
)


def pages(text, n=10):
    """The 1-based pages `text` skips in an n-page PDF."""
    return skipped_pages(parse_page_ranges(text), n)


def test_parse_blank_is_empty():
    assert parse_page_ranges("") == []
    assert parse_page_ranges(None) == []
    assert parse_page_ranges("  ") == []


def test_parse_list_and_range():
    assert pages("1, 3-5") == {1, 3, 4, 5}


def test_parse_tolerates_spaces_and_empty_items():
    assert pages(" 1 ,3 - 5, ") == {1, 3, 4, 5}


def test_parse_single_page_range():
    assert pages("2-2") == {2}


def test_range_to_end():
    assert pages("2-end", 5) == {2, 3, 4, 5}


def test_end_alone_is_last_page_any_case():
    assert pages("END", 5) == {5}


def test_end_combines_with_other_items():
    assert pages("1, end", 4) == {1, 4}


def test_end_with_spaces_and_mixed_case():
    assert pages("2 - End", 3) == {2, 3}


def test_end_to_end_is_last_page():
    assert pages("end-end", 3) == {3}


def test_range_to_end_past_page_count_skips_nothing():
    assert pages("5-end", 3) == set()


def test_page_past_count_skips_nothing():
    assert pages("7", 4) == set()


@pytest.mark.parametrize(
    "bad", ["0", "5-3", "abc", "1-", "-2", "1-2-3", "1.5", "end-2", "x-end", "0-end", "endd"]
)
def test_parse_rejects(bad):
    with pytest.raises(ValueError, match=re.escape(bad.strip())):
        parse_page_ranges(bad)


def test_kept_indices():
    assert kept_page_indices(5, parse_page_ranges("1, 3")) == [1, 3, 4]


def test_kept_indices_ignores_out_of_range():
    assert kept_page_indices(3, parse_page_ranges("5, 9")) == [0, 1, 2]


def test_kept_indices_range_to_end():
    assert kept_page_indices(4, parse_page_ranges("2-end")) == [0]


def test_mismatch_wrong_count():
    r = find_page_count_mismatches({"a.pdf": 4, "b.pdf": 3}, 4, [])
    assert r == [PageCountMismatch("b.pdf", 3, 3)]


def test_no_expected_means_no_count_check():
    assert find_page_count_mismatches({"a.pdf": 7}, None, []) == []


def test_zero_kept_is_mismatch_even_without_expected():
    r = find_page_count_mismatches({"a.pdf": 1, "b.pdf": 3}, None, parse_page_ranges("1"))
    assert r == [PageCountMismatch("a.pdf", 1, 0)]


def test_end_on_one_page_pdf_is_mismatch():
    r = find_page_count_mismatches({"a.pdf": 1, "b.pdf": 3}, None, parse_page_ranges("end"))
    assert r == [PageCountMismatch("a.pdf", 1, 0)]
