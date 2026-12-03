# Tests for layout.py
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: trays, scroll anchoring.

from layout import (Box, doc_span, lay_out_row, page_px, page_zoom, restore_scroll, scroll_to_show, thumb_px,
                    tray_rects)


def test_tray_rects_only_multi_page_docs():
    boxes, _, _ = lay_out_row([[(100, 200)], [(100, 200), (100, 300)]], 0, 16, 3, 40)
    assert tray_rects(boxes, 6) == [(1, boxes[1].x - 6, 16 - 6, 203 + 12, 300 + 12)]


def test_restore_scroll_keeps_screen_x():
    assert restore_scroll(box_x=1000, box_w=300, screen_x=200, view_w=800, max_scroll=5000) == 800


def test_restore_scroll_nudges_box_into_view():
    # restoring x=700 would leave the right 200 px of a 300-px box off an 800-px view
    assert restore_scroll(box_x=1000, box_w=300, screen_x=700, view_w=800, max_scroll=5000) == 500


def test_restore_scroll_box_wider_than_view_keeps_x():
    assert restore_scroll(box_x=1000, box_w=1300, screen_x=-100, view_w=800, max_scroll=5000) == 1100


def test_restore_scroll_clamped_to_range():
    assert restore_scroll(box_x=100, box_w=300, screen_x=400, view_w=800, max_scroll=50) == 0


def test_page_zoom_document_uses_zoom():
    assert page_zoom(226, 200, True, 500) == 200


def test_page_zoom_letter_width_at_100_only_when_ticked():
    assert page_zoom(612, 200, True, 500) == 100
    assert page_zoom(612, 200, False, 500) == 200


def test_page_px():
    assert page_px(226, 600, 200) == (603, 1600)
    assert page_px(226, 600, 100) == (301, 800)


def test_thumb_px_normal_page_keeps_shape():
    assert thumb_px(200, 300, 100) == (67, 100, 300)


def test_thumb_px_tall_page_cropped_to_top_two_to_one():
    assert thumb_px(157, 2592, 100) == (50, 100, 314)


SIZES = [[(100, 50)], [(60, 40), (60, 80)]]


def test_lay_out_row_right_aligns_when_narrower_than_view():
    boxes, total_w, total_h = lay_out_row(SIZES, view_w=1000, margin=10, page_gap=4, doc_gap=20)
    assert boxes == [Box(0, 0, 746, 10, 100, 50), Box(1, 0, 866, 10, 60, 40), Box(1, 1, 930, 10, 60, 80)]
    assert boxes[-1].right == 990            # newest page ends one margin from the right edge
    assert (total_w, total_h) == (1000, 100)


def test_lay_out_row_overflow_starts_at_margin():
    boxes, total_w, _ = lay_out_row(SIZES, view_w=200, margin=10, page_gap=4, doc_gap=20)
    assert boxes[0].x == 10
    assert total_w == 264


def test_lay_out_row_empty():
    assert lay_out_row([], view_w=300, margin=10, page_gap=4, doc_gap=20) == ([], 300, 20)


def test_doc_span():
    boxes, _, _ = lay_out_row(SIZES, view_w=1000, margin=10, page_gap=4, doc_gap=20)
    assert doc_span(boxes, 1) == (866, 124)


def test_scroll_to_show_already_visible():
    assert scroll_to_show(120, 50, view_left=100, view_w=200) == 100


def test_scroll_to_show_off_left():
    assert scroll_to_show(40, 50, view_left=100, view_w=200, pad=5) == 35


def test_scroll_to_show_off_right():
    assert scroll_to_show(280, 50, view_left=100, view_w=200, pad=5) == 135


def test_scroll_to_show_wider_than_view_aligns_left_edge():
    assert scroll_to_show(500, 400, view_left=0, view_w=200, pad=5) == 495
