# Scans Folder Monitor: a row of settings that overflows into a » button
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Why not QToolBar: its built-in overflow button only works for toolbars docked in a
# QMainWindow. The settings live in a plain top row (so the totals and red markers can
# never overflow), and there Qt DISABLES its button - clicking it did nothing.
#
# Items are laid out left to right at their size hints. Those that don't fit are hidden
# from the right end, in order (never skipping ahead to a smaller item), and the » button
# appears right after the last visible item. The window builds the menu (more_clicked).

from typing import List

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtWidgets import QSizePolicy, QToolButton, QWidget


class OverflowRow(QWidget):
    more_clicked = Signal()

    def __init__(self, spacing=12, parent=None):
        super().__init__(parent)
        self._items: List[QWidget] = []
        self._spacing = spacing
        self.more_button = QToolButton(self)
        self.more_button.setText('»')
        self.more_button.setAutoRaise(True)
        self.more_button.setFocusPolicy(Qt.NoFocus)      # arrow keys and Delete stay with the window
        self.more_button.clicked.connect(self.more_clicked)
        self.more_button.hide()
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # may shrink: that's the point

    def add(self, widget: QWidget) -> None:
        widget.setParent(self)
        self._items.append(widget)
        self._relayout()

    def hidden_items(self) -> List[QWidget]:
        return [w for w in self._items if w.isHidden()]

    def sizeHint(self) -> QSize:
        widths = [w.sizeHint().width() for w in self._items]
        return QSize(sum(widths) + self._spacing * max(0, len(widths) - 1), self._row_height())

    def minimumSizeHint(self) -> QSize:
        return QSize(self.more_button.sizeHint().width(), self._row_height())

    def _row_height(self) -> int:
        return max([w.sizeHint().height() for w in self._items] + [self.more_button.sizeHint().height()])

    def _relayout(self) -> None:
        width, height = self.width(), self.height()
        hints = [w.sizeHint() for w in self._items]
        needed = sum(h.width() for h in hints) + self._spacing * max(0, len(hints) - 1)
        fits_all = needed <= width
        button_w = self.more_button.sizeHint().width()
        room = width if fits_all else width - button_w - self._spacing
        x, overflowing = 0, False
        for w, hint in zip(self._items, hints):
            if not overflowing and x + hint.width() <= room:
                w.setGeometry(QRect(x, (height - hint.height()) // 2, hint.width(), hint.height()))
                w.show()
                x += hint.width() + self._spacing
            else:
                overflowing = True                       # keep the order: everything after hides too
                w.hide()
        if overflowing:
            bh = self.more_button.sizeHint().height()
            self.more_button.setGeometry(QRect(x, (height - bh) // 2, button_w, bh))
            self.more_button.show()
        else:
            self.more_button.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout()

    def showEvent(self, event):
        super().showEvent(event)
        self._relayout()
