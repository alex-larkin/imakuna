# Tests for theme.py
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from theme import DARK, LIGHT, current_theme


def test_tray_darker_than_row_in_both_themes():
    for t in (LIGHT, DARK):
        assert QColor(t.tray).lightness() < QColor(t.strip_bg).lightness()
        assert QColor(t.tray).lightness() < QColor(t.carousel_bg).lightness()


def test_dark_focus_is_bright():
    assert QColor(DARK.focus).lightness() > 120 and QColor(LIGHT.focus).lightness() < 80


def test_current_theme_follows_scheme(qapp):
    # The offscreen platform (the default for tests, so no windows flash) ignores
    # setColorScheme. Run with QT_QPA_PLATFORM=windows to cover this; it opens no window.
    try:
        qapp.styleHints().setColorScheme(Qt.ColorScheme.Dark)
        if qapp.styleHints().colorScheme() != Qt.ColorScheme.Dark:
            pytest.skip('this Qt platform cannot force dark mode')
        assert current_theme() is DARK
        qapp.styleHints().setColorScheme(Qt.ColorScheme.Light)
        assert current_theme() is LIGHT
    finally:
        qapp.styleHints().unsetColorScheme()
