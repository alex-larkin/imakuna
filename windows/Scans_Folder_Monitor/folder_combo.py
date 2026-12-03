# Scans Folder Monitor: the watched-folder dropdown
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Closed, it shows only the selected folder's NAME (e.g. Scans). Open, it
# lists full paths, widened to fit the longest (up to the screen width); a path that
# still doesn't fit is cut at the LEFT, so its distinguishing tail stays visible. The
# last item is "Add folder…".
#
# Items hold full paths; only paintEvent swaps in the short name, so Qt's own selection
# logic never sees a changed item text. It never takes keyboard focus (arrow keys and
# Delete belong to the window) and ignores the wheel, so scrolling past it can't switch
# folders.

import os
from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QStyle, QStyledItemDelegate, QStyleOptionComboBox, QStylePainter)

POPUP_PADDING = 40          # room for the item's margins and a scrollbar


class FolderCombo(QComboBox):
    folder_chosen = Signal(str)     # a different folder was picked
    add_requested = Signal()        # "Add folder…" was picked (the selection is left unchanged)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paths: List[str] = []
        self._index = -1            # the selected folder's index (the Add item is never "selected")
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(16)
        # Some styles' default popup delegate ignores the view's elide mode; this one honors it.
        self.view().setItemDelegate(QStyledItemDelegate(self.view()))
        self.view().setTextElideMode(Qt.ElideLeft)
        self.activated.connect(self._on_activated)

    def set_folders(self, paths: List[str], selected: str, add_text: str) -> None:
        self.blockSignals(True)
        try:
            self.clear()
            self._paths = list(paths)
            for p in self._paths:
                self.addItem(p)
            self.addItem(add_text)
            self._index = self._paths.index(selected) if selected in self._paths else 0
            self.setCurrentIndex(self._index)
        finally:
            self.blockSignals(False)
        self.setToolTip(self.selected())
        self.update()

    def selected(self) -> str:
        return self._paths[self._index] if 0 <= self._index < len(self._paths) else ''

    def display_text(self) -> str:
        path = self.selected()
        name = os.path.basename(os.path.normpath(path))
        return name or path                     # a drive root (D:\) has no name: show it whole

    def _on_activated(self, index: int) -> None:
        if index >= len(self._paths):           # the Add item
            self.setCurrentIndex(self._index)
            self.add_requested.emit()
            return
        if index == self._index:
            return
        self._index = index
        self.setToolTip(self.selected())
        self.folder_chosen.emit(self._paths[index])

    # -- Qt events -------------------------------------------------------------

    def paintEvent(self, event):
        painter = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        opt.currentText = self.display_text()
        painter.drawComplexControl(QStyle.CC_ComboBox, opt)
        painter.drawControl(QStyle.CE_ComboBoxLabel, opt)

    def showPopup(self):
        fm = self.view().fontMetrics()
        longest = max((fm.horizontalAdvance(self.itemText(i)) for i in range(self.count())), default=0)
        screen_w = self.screen().availableGeometry().width()
        self.view().setTextElideMode(Qt.ElideLeft)
        self.view().setMinimumWidth(min(longest + POPUP_PADDING, screen_w))
        super().showPopup()

    def wheelEvent(self, event):
        event.ignore()
