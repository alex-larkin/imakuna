# Tests for folder_combo.py (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 02 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from folder_combo import FolderCombo

ONEDRIVE = 'C:\\Users\\x\\OneDrive\\Scans'


def _combo(qtbot, paths, selected):
    c = FolderCombo()
    qtbot.addWidget(c)
    c.set_folders(paths, selected, 'Add folder…')
    return c


def test_closed_shows_name_open_shows_paths(qtbot):
    c = _combo(qtbot, [ONEDRIVE, 'D:\\Other'], ONEDRIVE)
    assert c.display_text() == 'Scans'
    assert [c.itemText(i) for i in range(c.count())] == [ONEDRIVE, 'D:\\Other', 'Add folder…']
    assert c.toolTip() == ONEDRIVE
    c.show()
    c.grab()                                    # paintEvent with the short name doesn't raise


def test_drive_root_shows_whole_path(qtbot):
    assert _combo(qtbot, ['D:\\'], 'D:\\').display_text() == 'D:\\'


def test_add_item_emits_and_keeps_selection(qtbot):
    c = _combo(qtbot, ['D:\\A', 'D:\\B'], 'D:\\B')
    c.setCurrentIndex(2)                        # what a click on the Add item does first
    with qtbot.waitSignal(c.add_requested, timeout=500):
        c.activated.emit(2)
    assert c.selected() == 'D:\\B' and c.currentIndex() == 1


def test_choosing_other_folder_emits_path(qtbot):
    c = _combo(qtbot, ['D:\\A', 'D:\\B'], 'D:\\A')
    c.setCurrentIndex(1)
    with qtbot.waitSignal(c.folder_chosen, timeout=500) as sig:
        c.activated.emit(1)
    assert sig.args == ['D:\\B']


def test_choosing_same_folder_emits_nothing(qtbot):
    c = _combo(qtbot, ['D:\\A', 'D:\\B'], 'D:\\A')
    with qtbot.assertNotEmitted(c.folder_chosen, wait=100):
        c.activated.emit(0)


def test_wheel_does_not_change_folder(qtbot):
    c = _combo(qtbot, ['D:\\A', 'D:\\B'], 'D:\\A')
    c.show()
    QApplication.sendEvent(c, QWheelEvent(QPointF(5, 5), QPointF(c.mapToGlobal(QPoint(5, 5))),
                                          QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                                          Qt.NoScrollPhase, False))
    assert c.selected() == 'D:\\A'


def test_never_takes_keyboard_focus(qtbot):
    assert _combo(qtbot, ['D:\\A'], 'D:\\A').focusPolicy() == Qt.NoFocus


def test_popup_elides_left_and_fits_screen(qtbot):
    long_path = 'D:\\' + '\\'.join(['folder%02d' % i for i in range(60)])
    c = _combo(qtbot, [long_path, 'D:\\A'], 'D:\\A')
    c.show()
    c.showPopup()
    try:
        assert c.view().textElideMode() == Qt.ElideLeft
        screen_w = c.screen().availableGeometry().width()
        assert c.view().minimumWidth() <= screen_w
        assert c.view().minimumWidth() > c.fontMetrics().horizontalAdvance('D:\\A') + 40
    finally:
        c.hidePopup()
