# Scans Folder Monitor: light and dark colors for the strip and carousel
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# The rows follow Windows' light/dark mode. In both, the tray behind a multi-page PDF
# is DARKER than the row (it reads as a recessed well and keeps white paper bright).
# The focus outline is navy in light mode and bright blue in dark mode, where navy
# would vanish against the dark tray. Badge fill is ARGB: semi-opaque black.

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication


@dataclass(frozen=True)
class Theme:
    dark: bool
    strip_bg: str
    carousel_bg: str
    tray: str
    focus: str
    text: str
    badge_fill: str
    badge_text: str


LIGHT = Theme(False, strip_bg='#d9d9d9', carousel_bg='#c8c8c8', tray='#b0b0b0', focus='#000080',
              text='#1a1a1a', badge_fill='#b0000000', badge_text='#ffffff')
DARK = Theme(True, strip_bg='#4a4a4a', carousel_bg='#3a3a3a', tray='#2a2a2a', focus='#4da3ff',
             text='#f0f0f0', badge_fill='#b0000000', badge_text='#ffffff')


def current_theme() -> Theme:
    dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return DARK if dark else LIGHT
