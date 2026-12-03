# Tests for overflow_row.py (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox

from overflow_row import OverflowRow


def _row(qtbot, width, n=4):
    row = OverflowRow(spacing=12)
    qtbot.addWidget(row)
    boxes = []
    for i in range(n):
        cb = QCheckBox('Setting number %d' % i)
        row.add(cb)
        boxes.append(cb)
    row.resize(width, 40)
    row.show()
    qtbot.wait(20)
    return row, boxes


def test_everything_fits_no_button(qtbot):
    row, boxes = _row(qtbot, 2000)
    assert all(b.isVisible() for b in boxes)
    assert not row.more_button.isVisible()
    assert row.hidden_items() == []


def test_rightmost_items_hide_first_and_button_shows(qtbot):
    row, boxes = _row(qtbot, 2000)
    full = sum(b.sizeHint().width() for b in boxes) + 3 * 12
    row.resize(full - boxes[-1].sizeHint().width() // 2, 40)   # the last one no longer fits
    qtbot.wait(20)
    assert [b.isVisible() for b in boxes] == [True, True, True, False]
    assert row.more_button.isVisible()
    assert row.hidden_items() == [boxes[3]]
    right = row.more_button.geometry().right()
    assert right < row.width()                                  # the button itself is on screen


def test_order_kept_even_if_a_later_small_item_would_fit(qtbot):
    row = OverflowRow(spacing=12)
    qtbot.addWidget(row)
    big, small = QCheckBox('A very very very long setting label here'), QCheckBox('S')
    first = QCheckBox('First')
    for w in (first, big, small):
        row.add(w)
    row.resize(first.sizeHint().width() + 12 + small.sizeHint().width() + 60, 40)
    row.show()
    qtbot.wait(20)
    assert row.hidden_items() == [big, small]                   # never skip ahead


def test_growing_brings_items_back(qtbot):
    row, boxes = _row(qtbot, 200)
    assert row.hidden_items()
    row.resize(2000, 40)
    qtbot.wait(20)
    assert row.hidden_items() == [] and not row.more_button.isVisible()


def test_more_button_emits_and_takes_no_focus(qtbot):
    row, _ = _row(qtbot, 200)
    assert row.more_button.focusPolicy() == Qt.NoFocus
    with qtbot.waitSignal(row.more_clicked, timeout=500):
        qtbot.mouseClick(row.more_button, Qt.LeftButton)
