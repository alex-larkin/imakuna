# Tests for viewer.py and page_row.py: toolbar, strip, carousel, focus (needs pytest-qt)
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Rewritten for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.
#   Updated by Claude (Claude Opus 5.5) on 01 Dec, 2026: CHIME FAILED marker.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: themes, trays, page-1 view, folders, delete,
#   keep screen on.
#   Updated by Claude (Claude Opus 5.5) on 07 Dec, 2026: folder-switch test lists both folders first.
#
# Each layout test builds the exact situation it names (a 1.0 lesson: a layout bug
# hid behind a different bug that happened to trigger a re-render).

import os

import pypdfium2 as pdfium
import pytest
import yaml
from PySide6.QtCore import QEvent, QObject, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QContextMenuEvent, QPalette
from PySide6.QtWidgets import QApplication, QSpinBox, QStyle, QStyleOptionSpinBox, QWidgetAction

import config
from arrivals import Ready
from history import Position, DocumentHistory
from make_fixtures import write_pdf
import viewer
from theme import DARK, LIGHT
from totals import FolderTotals
from viewer import STRIP_MARGIN, MainWindow


class FakeWatcher(QObject):
    group_ready = Signal(list)
    removed = Signal(str)
    folder_available = Signal(bool)

    def __init__(self):
        super().__init__()
        self.set_folder_calls = []
        self.forgotten = []

    def stop(self):
        pass

    def set_folder(self, folder):
        self.set_folder_calls.append(folder)
        self.folder_available.emit(os.path.isdir(folder))

    def forget_announced(self, path):
        self.forgotten.append(path)


class FakeAnnouncer(QObject):
    chime_failed = Signal()
    chime_ok = Signal()

    def __init__(self):
        super().__init__()
        self.enqueued = []
        self.chime = None
        self.speech = None

    def enqueue(self, a):
        self.enqueued.append(a)

    def set_chime_enabled(self, on):
        self.chime = on

    def set_speech_enabled(self, on):
        self.speech = on


def _pdf(path, sizes, mtime):
    """Write a blank PDF with one page per (width_pt, height_pt) and set its mtime."""
    doc = pdfium.PdfDocument.new()
    for w, h in sizes:
        doc.new_page(w, h)
    doc.save(str(path))
    doc.close()
    os.utime(path, (mtime, mtime))
    return str(path)


def _window(qtbot, folder, width=1200, offscreen=False, **overrides):
    """offscreen=True: never shown on screen even on a real platform (for QT_QPA_PLATFORM=windows runs)."""
    s, fb = config.strings()
    cfg_path = str(folder / 'cfg.yaml')
    extra = {k: overrides.pop(k) for k in ('awake',) if k in overrides}
    cfg = {**config.DEFAULTS, 'watch_folder': str(folder), 'watch_folders': [str(folder)], **overrides}
    totals_path = str(folder / 'totals.json')
    win = MainWindow(cfg, DocumentHistory.from_folder(str(folder)), FakeWatcher(), FakeAnnouncer(),
                     FolderTotals.load(totals_path, str(folder)), totals_path, s, fb, config_path=cfg_path,
                     **extra)
    qtbot.addWidget(win)
    win.resize(width, 800)
    if offscreen:
        win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    if not offscreen:
        qtbot.waitExposed(win)
    qtbot.wait(50)
    return win


def _box(row, doc, page=0):
    return next(b for b in row.boxes if b.doc == doc and b.page == page)


def _fully_visible(row, doc, page=0):
    b = _box(row, doc, page)
    left = row.horizontalScrollBar().value()
    return b.x >= left and b.right <= left + row.viewport().width()


# -- toolbar -------------------------------------------------------------------

def test_muted_only_when_both_off(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    assert not win.muted_label.isVisible()
    win.chime_box.setChecked(False)
    assert not win.muted_label.isVisible()
    win.speech_box.setChecked(False)
    assert win.muted_label.isVisible()
    win.chime_box.setChecked(True)
    assert not win.muted_label.isVisible()


def test_muted_shown_at_startup_when_config_has_both_off(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, chime_enabled=False, speech_enabled=False)
    assert win.muted_label.isVisible()
    assert win.announcer.chime is False and win.announcer.speech is False


def test_chime_failed_marker(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    assert not win.chime_failed_label.isVisible()
    win.announcer.chime_failed.emit()
    assert win.chime_failed_label.isVisible()
    win.announcer.chime_ok.emit()                 # the next chime that plays clears it
    assert not win.chime_failed_label.isVisible()
    win.announcer.chime_failed.emit()
    win.chime_box.setChecked(False)               # and so does switching the chime off
    assert not win.chime_failed_label.isVisible()


def test_toolbar_changes_persist(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    win.chime_box.setChecked(False)
    win.full_size_box.setChecked(False)
    win.zoom_box.setValue(150)
    with open(tmp_path / 'cfg.yaml', encoding='utf-8') as f:
        saved = yaml.safe_load(f)
    assert saved['chime_enabled'] is False
    assert saved['full_size_at_100'] is False
    assert saved['zoom_percent'] == 150
    assert win.announcer.chime is False


# -- strip ---------------------------------------------------------------------

def test_zoom_sets_page_width(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 600)], 1000)
    win = _window(qtbot, tmp_path)
    assert (_box(win.strip, 0).w, _box(win.strip, 0).h) == (603, 1600)
    win.zoom_box.setValue(100)
    assert _box(win.strip, 0).w == 301


def test_full_size_page_drawn_at_100(tmp_path, qtbot):
    _pdf(tmp_path / 'letter.pdf', [(612, 792)], 1000)
    win = _window(qtbot, tmp_path)
    assert _box(win.strip, 0).w == 816
    win.full_size_box.setChecked(False)
    assert _box(win.strip, 0).w == 1632


def test_few_docs_right_aligned_without_hscroll(tmp_path, qtbot):
    # The strip's vertical bar is always on, so this pins the other half of the 1.0
    # lesson: content that grows taller than the view must not disturb right-alignment.
    _pdf(tmp_path / 'a.pdf', [(100, 100)], 1000)       # short: content is far narrower than the window
    _pdf(tmp_path / 'b.pdf', [(100, 100)], 2000)
    win = _window(qtbot, tmp_path)

    def check():
        vw = win.strip.viewport().width()
        assert win.strip.horizontalScrollBar().maximum() == 0
        assert win.strip.canvas.width() == vw
        assert win.strip.boxes[-1].right == vw - STRIP_MARGIN
    check()
    # Now a tall document arrives, so the content gets taller than the view (vertical overflow).
    tall = _pdf(tmp_path / 'c.pdf', [(100, 2000)], 3000)   # 3 x 267 px still fits in 1200
    win.watcher.group_ready.emit([Ready(tall, 1)])
    qtbot.wait(50)
    assert win.strip.canvas.height() > win.strip.viewport().height()
    check()


def test_left_right_step_pages_across_docs_and_scroll_into_view(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300), (226, 300)], 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)], 2000)
    win = _window(qtbot, tmp_path, width=700)            # one 603-px page fits, two don't
    assert win.focus == Position(1, 0) and _fully_visible(win.strip, 1)
    expected = [Position(0, 1), Position(0, 0), Position(0, 0)]
    for want in expected:
        qtbot.keyClick(win, Qt.Key_Left)
        assert win.focus == want
        assert _fully_visible(win.strip, want.document, want.page)
    qtbot.keyClick(win, Qt.Key_Right)
    assert win.focus == Position(0, 1)
    assert _fully_visible(win.strip, 0, 1)


def test_new_arrival_takes_focus_and_is_visible(tmp_path, qtbot):
    for i in range(3):
        _pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)], 1000 + i)
    win = _window(qtbot, tmp_path, width=700)
    for _ in range(3):
        qtbot.keyClick(win, Qt.Key_Left)
    assert win.focus == Position(0, 0)
    win.strip.verticalScrollBar().setValue(300)          # the user scrolled down an old document
    new = write_pdf(tmp_path / 'new.pdf', 2)
    win.watcher.group_ready.emit([Ready(new, 2)])
    assert win.focus == Position(3, 0)
    assert _fully_visible(win.strip, 3, 0)
    assert win.strip.verticalScrollBar().value() == 0     # its top is in view
    assert 'new.pdf' in win.info.text()
    assert win.big.isVisible() and win.big.text() == '2 pages'
    assert len(win.announcer.enqueued) == 1


def test_only_newest_max_documents(tmp_path, qtbot):
    for i in range(5):
        _pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)], 1000 + i)
    win = _window(qtbot, tmp_path, max_documents=3)
    assert [os.path.basename(d.path) for d in win.store.docs] == ['r2.pdf', 'r3.pdf', 'r4.pdf']
    assert len(win.carousel.boxes) == 3


def test_vanished_file_not_counted(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    kept = write_pdf(tmp_path / 'kept.pdf', 1)
    gone = write_pdf(tmp_path / 'gone.pdf', 1)
    os.remove(gone)
    win.watcher.group_ready.emit([Ready(kept, 1), Ready(gone, 1)])
    assert (win.totals.pdfs, win.totals.pages) == (1, 1)
    assert win.history.index_of(gone) is None
    assert [d.path for d in win.store.docs] == [kept]


def test_removed_focused_doc_moves_focus_to_newest(tmp_path, qtbot):
    paths = [_pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)], 1000 + i) for i in range(3)]
    win = _window(qtbot, tmp_path)
    qtbot.keyClick(win, Qt.Key_Left)
    qtbot.keyClick(win, Qt.Key_Left)
    assert win.focus == Position(0, 0)
    os.remove(paths[0])
    win.watcher.removed.emit(paths[0])
    assert len(win.store.docs) == 2
    assert win.focus == Position(1, 0)


def test_burst_overlay_shows_scan_count(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    group = [Ready(write_pdf(tmp_path / ('b%d.pdf' % i), 1), 1) for i in range(6)]
    win.watcher.group_ready.emit(group)
    assert win.big.isVisible() and win.big.text() == '6 new scans'


# -- carousel ------------------------------------------------------------------

def test_carousel_heights_equal_all_pages_shown(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 600)], 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)] * 3, 2000)
    _pdf(tmp_path / 'c.pdf', [(157, 2592)], 3000)        # very tall: cropped to its top, 2:1
    win = _window(qtbot, tmp_path)
    boxes = win.carousel.boxes
    assert [(b.doc, b.page) for b in boxes] == [(0, 0), (1, 0), (1, 1), (1, 2), (2, 0)]
    assert {b.h for b in boxes} == {config.DEFAULTS['thumbnail_height']}
    assert boxes[-1].w == 50
    assert all(a.right <= b.x for a, b in zip(boxes, boxes[1:]))   # newest on the right


def test_carousel_click_focuses_doc(tmp_path, qtbot):
    for i in range(3):
        _pdf(tmp_path / ('r%d.pdf' % i), [(226, 300), (226, 300)], 1000 + i)
    win = _window(qtbot, tmp_path)
    b = _box(win.carousel, 0, 1)                    # click its second page: focus goes to page 1 of doc 0
    qtbot.mouseClick(win.carousel.canvas, Qt.LeftButton, pos=QPoint(b.x + b.w // 2, b.y + b.h // 2))
    assert win.focus == Position(0, 0)
    assert _fully_visible(win.strip, 0, 0)


def test_failed_doc_shown_as_card(tmp_path, qtbot):
    (tmp_path / 'bad.pdf').write_bytes(b'junk')
    win = _window(qtbot, tmp_path)
    assert win.store.docs[0].failed
    assert len(win.strip.boxes) == 1 and len(win.carousel.boxes) == 1
    win.strip.canvas.grab()                          # paints the card without raising


# -- keyboard focus ------------------------------------------------------------

def _active_window(qtbot, tmp_path):
    _pdf(tmp_path / 'a.pdf', [(226, 300)], 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)], 2000)
    win = _window(qtbot, tmp_path)
    win.activateWindow()
    qtbot.waitActive(win)
    return win


def _key_to_focused(qtbot, key):
    """Send a key the way a real keypress goes: to whichever widget has the focus."""
    qtbot.keyClick(QApplication.focusWidget(), key)


def test_zoom_edit_returns_focus(tmp_path, qtbot):
    win = _active_window(qtbot, tmp_path)
    win.zoom_box.setFocus()
    qtbot.keyClick(win.zoom_box, Qt.Key_Return)
    assert QApplication.focusWidget() is win
    assert not win.chime_box.focusPolicy() & Qt.TabFocus
    _key_to_focused(qtbot, Qt.Key_Left)
    assert win.focus == Position(0, 0)


def test_zoom_arrow_click_returns_focus(tmp_path, qtbot):
    win = _active_window(qtbot, tmp_path)
    opt = QStyleOptionSpinBox()
    win.zoom_box.initStyleOption(opt)
    up = win.zoom_box.style().subControlRect(QStyle.CC_SpinBox, opt, QStyle.SC_SpinBoxUp, win.zoom_box)
    qtbot.mouseClick(win.zoom_box, Qt.LeftButton, pos=up.center())
    assert win.zoom_box.value() == 225
    assert QApplication.focusWidget() is win
    _key_to_focused(qtbot, Qt.Key_Left)
    assert win.focus == Position(0, 0)


def test_clicking_strip_takes_focus_back(tmp_path, qtbot):
    win = _active_window(qtbot, tmp_path)
    win.zoom_box.setFocus()
    b = _box(win.strip, 0)
    qtbot.mouseClick(win.strip.canvas, Qt.LeftButton, pos=QPoint(b.x + 10, b.y + 10))
    assert QApplication.focusWidget() is win
    _key_to_focused(qtbot, Qt.Key_Right)
    assert win.focus == Position(1, 0)


def test_removing_unrelated_file_keeps_scroll(tmp_path, qtbot):
    paths = [_pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)], 1000 + i) for i in range(4)]
    win = _window(qtbot, tmp_path, width=700)
    qtbot.keyClick(win, Qt.Key_Left)                       # focus r2
    bar, vbar = win.strip.horizontalScrollBar(), win.strip.verticalScrollBar()
    bar.setValue(bar.value() - 100)                        # the user nudged the strip by hand
    vbar.setValue(200)                                     # and scrolled down a little
    on_screen = _box(win.strip, 2).x - bar.value()
    os.remove(paths[0])
    win.watcher.removed.emit(paths[0])
    assert win.focus == Position(1, 0)                     # same document, new index
    assert _box(win.strip, 1).x - bar.value() == on_screen  # still where he left it
    assert vbar.value() == 200


def test_settings_survive_bad_zoom_in_config(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, zoom_percent=5000)
    assert win.cfg['zoom_percent'] == win.zoom_box.value() == 400


# -- 3.0: themes, trays, right-click ---------------------------------------------

def test_containers_have_no_style_sheets(tmp_path, qtbot):
    # A style sheet on a container freezes its children's palette when they are first
    # polished, so a live Windows light->dark switch never reached the "Zoom:" label,
    # the zoom box or the totals (black on black, reported 02 Dec 2026).
    win = _window(qtbot, tmp_path)
    for w in (win.settings_bar, win.strip, win.carousel):
        assert w.styleSheet() == '', w


def test_toolbar_follows_live_theme_switch(tmp_path, qtbot, qapp):
    # Needs a platform that can force the scheme (QT_QPA_PLATFORM=windows); never shown on screen.
    qapp.styleHints().setColorScheme(Qt.ColorScheme.Light)
    try:
        if qapp.styleHints().colorScheme() != Qt.ColorScheme.Light:
            pytest.skip('this Qt platform cannot force the color scheme')
        win = _window(qtbot, tmp_path, offscreen=True)
        qapp.styleHints().setColorScheme(Qt.ColorScheme.Dark)
        qtbot.wait(50)
        for w in (win.zoom_label, win.zoom_box, win.totals_label, win.chime_box):
            assert w.palette().color(QPalette.WindowText).lightness() > 128, w
    finally:
        qapp.styleHints().unsetColorScheme()


def test_live_theme_switch_recolors(tmp_path, qtbot, qapp):
    _pdf(tmp_path / 'a.pdf', [(226, 300), (226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    win._apply_theme(DARK)
    assert win.strip._background == QColor(DARK.strip_bg)
    assert win.carousel._background == QColor(DARK.carousel_bg)
    assert win.strip._focus_color == QColor(DARK.focus)
    win.strip.canvas.grab()                              # paints tray + focus in dark without raising
    qapp.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Light)   # what Windows sends
    assert win.strip._background == QColor(win.strip._theme.strip_bg)
    assert win.strip._theme in (LIGHT, DARK) and win.strip._theme is not None


def test_right_click_on_page_emits_context(tmp_path, qtbot, monkeypatch):
    _pdf(tmp_path / 'a.pdf', [(226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    monkeypatch.setattr(win, '_exec_menu', lambda menu, pos: None)   # a real menu would block the test
    b = _box(win.strip, 0)
    pos = QPoint(b.x + 5, b.y + 5)
    with qtbot.waitSignal(win.strip.context_requested, timeout=500) as sig:
        QApplication.sendEvent(win.strip.canvas, QContextMenuEvent(
            QContextMenuEvent.Mouse, pos, win.strip.canvas.mapToGlobal(pos)))
    assert sig.args[:2] == [0, 0]


def test_right_click_on_empty_space_emits_nothing(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    with qtbot.assertNotEmitted(win.strip.context_requested, wait=100):
        QApplication.sendEvent(win.strip.canvas, QContextMenuEvent(
            QContextMenuEvent.Mouse, QPoint(2, 2), win.strip.canvas.mapToGlobal(QPoint(2, 2))))


def test_multi_page_doc_pages_close_together(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300), (226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    assert _box(win.strip, 0, 1).x - _box(win.strip, 0, 0).right == 3
    assert _box(win.carousel, 0, 1).x - _box(win.carousel, 0, 0).right == 2
    win.strip.canvas.grab()                     # paints trays without raising


# -- 3.0: page-1-only view, focus kept in place ----------------------------------

def test_page1_mode_first_pages_and_badges(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)] * 3, 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)], 2000)
    (tmp_path / 'c.pdf').write_bytes(b'junk')
    os.utime(tmp_path / 'c.pdf', (3000, 3000))
    win = _window(qtbot, tmp_path, show_all_pages=False)
    assert [(b.doc, b.page) for b in win.strip.boxes] == [(0, 0), (1, 0), (2, 0)]
    assert [(b.doc, b.page) for b in win.carousel.boxes] == [(0, 0), (1, 0), (2, 0)]
    for row in (win.strip, win.carousel):
        assert [row.source.badge(i) for i in range(3)] == [3, None, None]
    win.strip.canvas.grab()
    win.carousel.canvas.grab()


def test_all_pages_mode_has_no_badges(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)] * 3, 1000)
    win = _window(qtbot, tmp_path)
    assert win.strip.source.badge(0) is None


def test_page1_mode_left_steps_whole_docs(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)] * 3, 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)], 2000)
    win = _window(qtbot, tmp_path, show_all_pages=False)
    qtbot.keyClick(win, Qt.Key_Left)
    assert win.focus == Position(0, 0)


def _many(tmp_path):
    for i in range(6):
        _pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)] * 3, 1000 + i)


def _screen_x(win, doc, page):
    return _box(win.strip, doc, page).x - win.strip.horizontalScrollBar().value()


def test_switch_to_page1_puts_page1_where_focused_page_was(tmp_path, qtbot):
    _many(tmp_path)
    win = _window(qtbot, tmp_path, width=900, zoom_percent=100)
    win._set_focus(2, 2)
    before = _screen_x(win, 2, 2)
    win.show_all_box.setChecked(False)
    assert win.focus == Position(2, 0)
    assert _screen_x(win, 2, 0) == before
    assert win.cfg['show_all_pages'] is False
    win.show_all_box.setChecked(True)                 # back: page 1 stays put and keeps focus
    assert win.focus == Position(2, 0) and _screen_x(win, 2, 0) == before


def test_zoom_change_keeps_focused_page_in_place(tmp_path, qtbot):
    _many(tmp_path)
    win = _window(qtbot, tmp_path, width=900, zoom_percent=100)
    win._set_focus(2, 1)
    before = _screen_x(win, 2, 1)
    win.zoom_box.setValue(125)
    assert _screen_x(win, 2, 1) == before


def test_zoom_change_scales_vertical_scroll(tmp_path, qtbot):
    _pdf(tmp_path / 'tall.pdf', [(226, 3000)], 1000)
    win = _window(qtbot, tmp_path, zoom_percent=100)
    vbar = win.strip.verticalScrollBar()
    vbar.setValue(400)
    win.zoom_box.setValue(200)
    assert vbar.value() == 800


# -- 3.0: folders, toolbar row ---------------------------------------------------

def test_combo_lists_folders_and_shows_selected_name(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    assert win.folder_combo.selected() == str(tmp_path)
    assert win.folder_combo.display_text() == tmp_path.name


def test_switch_folder_reloads_strip_and_totals(tmp_path, qtbot):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    _pdf(a / 'x.pdf', [(226, 300)], 1000)
    _pdf(b / 'y.pdf', [(226, 300)], 1000)
    win = _window(qtbot, a, watch_folders=[str(a), str(b)])   # the dropdown only offers listed folders
    win.folder_totals.for_folder(str(b)).add(4)
    win.folder_combo.folder_chosen.emit(str(b))
    assert [os.path.basename(d.path) for d in win.store.docs] == ['y.pdf']
    assert win.totals_label.text().startswith('1 PDFs')
    assert win.cfg['watch_folder'] == str(b)
    assert win.watcher.set_folder_calls == [str(b)]
    assert win.folder_combo.selected() == str(b)
    with open(tmp_path / 'a' / 'cfg.yaml', encoding='utf-8') as f:
        assert yaml.safe_load(f)['watch_folder'] == str(b)


def test_arrival_counts_toward_current_folder_only(tmp_path, qtbot):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    win = _window(qtbot, a)
    win.folder_combo.folder_chosen.emit(str(b))
    win.watcher.group_ready.emit([Ready(write_pdf(b / 'n.pdf', 2), 2)])
    assert (win.folder_totals.for_folder(str(b)).pdfs, win.folder_totals.for_folder(str(a)).pdfs) == (1, 0)
    reloaded = FolderTotals.load(str(a / 'totals.json'), str(a))
    assert reloaded.for_folder(str(b)).pages == 2


def test_reset_clears_only_current_folder(tmp_path, qtbot, monkeypatch):
    win = _window(qtbot, tmp_path)
    win.folder_totals.for_folder('D:\\Other').add(3)
    win.totals.add(1)
    monkeypatch.setattr(win, '_exec_menu', lambda menu, pos: menu.actions()[0])
    win._totals_menu(QPoint(0, 0))
    assert (win.totals.pdfs, win.folder_totals.for_folder('D:\\Other').pdfs) == (0, 1)


def test_add_folder_appends_selects_and_saves(tmp_path, qtbot, monkeypatch):
    new = tmp_path / 'new'
    new.mkdir()
    win = _window(qtbot, tmp_path)
    monkeypatch.setattr(viewer.QFileDialog, 'getExistingDirectory', staticmethod(lambda *a, **k: str(new)))
    win.folder_combo.add_requested.emit()
    assert win.cfg['watch_folders'] == [str(tmp_path), str(new)]
    assert win.folder_combo.selected() == str(new) and win.cfg['watch_folder'] == str(new)
    with open(tmp_path / 'cfg.yaml', encoding='utf-8') as f:
        assert yaml.safe_load(f)['watch_folders'] == [str(tmp_path), str(new)]


def test_add_existing_folder_selects_it(tmp_path, qtbot, monkeypatch):
    win = _window(qtbot, tmp_path)
    monkeypatch.setattr(viewer.QFileDialog, 'getExistingDirectory',
                        staticmethod(lambda *a, **k: str(tmp_path).upper() + '\\'))
    win.folder_combo.add_requested.emit()
    assert win.cfg['watch_folders'] == [str(tmp_path)]
    assert win.watcher.set_folder_calls == []


def test_add_folder_cancel_keeps_selection(tmp_path, qtbot, monkeypatch):
    win = _window(qtbot, tmp_path)
    monkeypatch.setattr(viewer.QFileDialog, 'getExistingDirectory', staticmethod(lambda *a, **k: ''))
    win.folder_combo.add_requested.emit()
    assert win.folder_combo.selected() == str(tmp_path)
    assert win.cfg['watch_folders'] == [str(tmp_path)]


def test_switch_to_missing_folder_shows_notice(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    win.totals.add(1)
    win.folder_combo.folder_chosen.emit(str(tmp_path / 'gone'))
    assert win.store.docs == [] and win.focus is None
    assert win.totals_label.text().startswith('0 PDFs')
    assert 'gone' in win.strip._message


def test_reselect_same_folder_keeps_focus(tmp_path, qtbot):
    _pdf(tmp_path / 'a.pdf', [(226, 300)], 1000)
    _pdf(tmp_path / 'b.pdf', [(226, 300)], 2000)
    win = _window(qtbot, tmp_path)
    qtbot.keyClick(win, Qt.Key_Left)
    win._switch_folder(str(tmp_path) + '\\')
    assert win.focus == Position(0, 0) and win.watcher.set_folder_calls == []


def test_settings_bar_order(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    items = win.settings_bar._items
    assert items[:4] == [win.chime_box, win.speech_box, win.show_all_box, win.full_size_box]
    assert win.zoom_label.parent() is items[4] and win.zoom_box.parent() is items[4]
    assert items[5] is win.keep_awake_box and len(items) == 6


def test_totals_and_markers_visible_when_narrow(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, width=520, chime_enabled=False, speech_enabled=False)
    qtbot.wait(50)
    for w in (win.totals_label, win.muted_label, win.folder_combo):
        assert w.isVisible() and not w.visibleRegion().isEmpty(), w
        right = w.mapTo(win, w.rect().topRight()).x()
        assert right <= win.width(), w
    assert not win.keep_awake_box.isVisible() or win.keep_awake_box.visibleRegion().isEmpty()


# -- 3.0: delete to the Recycle Bin ----------------------------------------------
# Never the real Recycle Bin in tests: _trash is replaced by os.remove.

@pytest.fixture
def deleting(monkeypatch):
    def setup(win, confirm=True, trash_ok=True):
        asked, failed = [], []
        monkeypatch.setattr(win, '_confirm_delete', lambda p, n: asked.append((p, n)) or confirm)
        monkeypatch.setattr(win, '_trash', lambda p: (os.remove(p) or True) if trash_ok else False)
        monkeypatch.setattr(win, '_show_delete_failed', failed.append)
        return asked, failed
    return setup


def _three(tmp_path):
    return [_pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)] * (i + 1), 1000 + i) for i in range(3)]


def test_delete_key_confirms_trashes_and_focuses_next_older(tmp_path, qtbot, deleting):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    win._set_focus(1, 0)
    asked, _ = deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert asked == [(paths[1], 2)]
    assert not os.path.exists(paths[1])
    assert [d.path for d in win.store.docs] == [paths[0], paths[2]]
    assert win.focus == Position(0, 0)
    assert win.watcher.forgotten == [paths[1]]
    assert (win.totals.pdfs, win.totals.pages) == (0, 0)       # unchanged


def test_deleting_oldest_focuses_next_newer(tmp_path, qtbot, deleting):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    win._set_focus(0, 0)
    deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert win.store.docs[win.focus.document].path == paths[1]


def _six(tmp_path):
    return [_pdf(tmp_path / ('r%d.pdf' % i), [(226, 300)], 1000 + i) for i in range(6)]


def test_delete_focuses_next_older_when_history_exceeds_strip(tmp_path, qtbot, deleting):
    # The real folder holds far more PDFs than max_documents: the reload pulls an older one in.
    paths = _six(tmp_path)
    win = _window(qtbot, tmp_path, max_documents=3)          # strip: r3 r4 r5
    win._set_focus(1, 0)                                      # r4
    deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert win.store.docs[win.focus.document].path == paths[3]


def test_delete_oldest_in_strip_focuses_next_newer_when_history_exceeds_strip(tmp_path, qtbot, deleting):
    paths = _six(tmp_path)
    win = _window(qtbot, tmp_path, max_documents=3)          # strip: r3 r4 r5
    win._set_focus(0, 0)                                      # r3, the oldest shown
    deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert win.store.docs[win.focus.document].path == paths[4]


def test_no_delete_on_drive_without_recycle_bin(tmp_path, qtbot, deleting, monkeypatch):
    # On network/removable drives Windows deletes permanently and still reports success.
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    asked, _ = deleting(win)
    trashed, refused = [], []
    monkeypatch.setattr(win, '_trash', lambda p: trashed.append(p) or True)
    monkeypatch.setattr(win, '_show_cannot_recycle', refused.append)
    monkeypatch.setattr(viewer, 'drive_type', lambda path: viewer.DRIVE_REMOTE)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert refused == ['r2.pdf'] and asked == [] and trashed == []
    assert os.path.exists(paths[2]) and len(win.store.docs) == 3


def test_local_test_folder_is_a_fixed_drive(tmp_path):
    assert viewer.drive_type(str(tmp_path)) == viewer.DRIVE_FIXED


def test_deleting_only_document_clears_focus(tmp_path, qtbot, deleting):
    _pdf(tmp_path / 'only.pdf', [(226, 300)], 1000)
    win = _window(qtbot, tmp_path)
    deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert win.store.docs == [] and win.focus is None


def test_cancel_keeps_file(tmp_path, qtbot, deleting):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    deleting(win, confirm=False)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert os.path.exists(paths[2]) and len(win.store.docs) == 3
    assert win.watcher.forgotten == []


def test_trash_failure_reports_and_keeps(tmp_path, qtbot, deleting):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    _, failed = deleting(win, trash_ok=False)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert failed == ['r2.pdf'] and len(win.store.docs) == 3
    assert os.path.exists(paths[2])


def test_delete_key_with_no_documents_does_nothing(tmp_path, qtbot, deleting):
    win = _window(qtbot, tmp_path)
    asked, _ = deleting(win)
    qtbot.keyClick(win, Qt.Key_Delete)
    assert asked == []


def test_context_menu_delete_on_carousel(tmp_path, qtbot, deleting, monkeypatch):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    asked, _ = deleting(win)
    monkeypatch.setattr(win, '_exec_menu', lambda menu, pos: menu.actions()[0])
    win.carousel.context_requested.emit(0, 0, QPoint(0, 0))
    assert asked == [(paths[0], 1)]


def test_context_menu_focuses_page_first_and_dismiss_keeps_file(tmp_path, qtbot, deleting, monkeypatch):
    paths = _three(tmp_path)
    win = _window(qtbot, tmp_path)
    asked, _ = deleting(win)
    monkeypatch.setattr(win, '_exec_menu', lambda menu, pos: None)    # menu closed without choosing
    win.strip.context_requested.emit(2, 1, QPoint(0, 0))
    assert win.focus == Position(2, 1)
    assert asked == [] and os.path.exists(paths[2])


def test_delete_prompt_names_file_and_pages(tmp_path, qtbot):
    win = _window(qtbot, tmp_path)
    assert win.delete_prompt_text('C:\\x\\a.pdf', 3) == 'Move a.pdf (3 pages) to the Recycle Bin?'
    assert win.delete_prompt_text('C:\\x\\a.pdf', 1) == 'Move a.pdf (1 page) to the Recycle Bin?'


# -- 3.0: keep the screen on -----------------------------------------------------

class FakeAwake:
    def __init__(self):
        self.on = False
        self.calls = []

    def set(self, on):
        self.calls.append(on)
        self.on = on


def _awake_window(qtbot, tmp_path, monkeypatch, active, **overrides):
    win = _window(qtbot, tmp_path, awake=FakeAwake(), **overrides)
    monkeypatch.setattr(win, '_is_active', lambda: active)
    return win


def test_arrival_keeps_screen_on_while_inactive_then_expires(tmp_path, qtbot, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(viewer.time, 'monotonic', lambda: now[0])
    win = _awake_window(qtbot, tmp_path, monkeypatch, active=False)
    win._update_awake()
    assert win.awake.on is False
    win.watcher.group_ready.emit([Ready(write_pdf(tmp_path / 'n.pdf', 1), 1)])
    assert win.awake.on is True
    now[0] += 14 * 60
    win._awake_timer.timeout.emit()                  # the 30 s re-check
    assert win.awake.on is True
    now[0] += 60
    win._awake_timer.timeout.emit()
    assert win.awake.on is False


def test_active_window_keeps_screen_on_and_checkbox_turns_it_off(tmp_path, qtbot, monkeypatch):
    win = _awake_window(qtbot, tmp_path, monkeypatch, active=True)
    win._update_awake()
    assert win.awake.on is True
    win.keep_awake_box.setChecked(False)
    assert win.awake.on is False
    win.keep_awake_box.setChecked(True)
    assert win.awake.on is True


def test_activation_change_reevaluates(tmp_path, qtbot, monkeypatch):
    active = [True]
    win = _window(qtbot, tmp_path, awake=FakeAwake())
    monkeypatch.setattr(win, '_is_active', lambda: active[0])
    QApplication.sendEvent(win, QEvent(QEvent.ActivationChange))
    assert win.awake.on is True
    active[0] = False
    QApplication.sendEvent(win, QEvent(QEvent.ActivationChange))
    assert win.awake.on is False


def test_close_releases_screen(tmp_path, qtbot, monkeypatch):
    win = _awake_window(qtbot, tmp_path, monkeypatch, active=True)
    win._update_awake()
    win.close()
    assert win.awake.on is False


def test_keep_screen_on_tooltip_names_minutes(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, keep_screen_on_minutes=20)
    assert '20 minutes' in win.keep_awake_box.toolTip()


# -- 3.0: the overflow button -----------------------------------------------------
# Qt disables a QToolBar's own overflow button outside a QMainWindow's toolbar area, so
# clicking it did nothing (reported 02 Dec 2026). The settings row is our own now.

def _overflow_button(win):
    return win.settings_bar.more_button


def test_overflow_button_menu_toggles_hidden_setting(tmp_path, qtbot, monkeypatch):
    win = _window(qtbot, tmp_path, width=900)               # Chime fits; the rest overflow
    assert not win.keep_awake_box.isVisible() and win.chime_box.isVisible()
    shown = []

    def pick(menu, pos):                                    # like QMenu.exec: trigger the item, return it
        shown.append([a.text() for a in menu.actions()])
        action = next(a for a in menu.actions() if a.text() == win.keep_awake_box.text())
        action.trigger()
        return action
    monkeypatch.setattr(win, '_exec_menu', pick)
    qtbot.mouseClick(_overflow_button(win), Qt.LeftButton)
    assert shown, 'clicking the overflow button showed no menu'
    assert win.keep_awake_box.text() in shown[0]
    assert win.chime_box.text() not in shown[0]               # it still fits: not repeated in the menu
    assert win.cfg['keep_screen_on'] is False and not win.keep_awake_box.isChecked()
    item = next(a for a in win._overflow_menu().actions() if a.text() == win.keep_awake_box.text())
    assert item.isCheckable() and not item.isChecked()        # the menu shows the current state


def test_overflow_menu_zoom_box_sets_zoom(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, width=900)
    assert not win.zoom_box.isVisible()
    menu = win._overflow_menu()
    spins = [a.defaultWidget().findChild(QSpinBox) for a in menu.actions() if isinstance(a, QWidgetAction)]
    assert len(spins) == 1 and spins[0].value() == win.zoom_box.value()
    spins[0].setValue(150)
    assert win.cfg['zoom_percent'] == 150 and win.zoom_box.value() == 150


def test_overflow_menu_empty_when_everything_fits(tmp_path, qtbot):
    win = _window(qtbot, tmp_path, width=2400)
    assert win._overflow_menu().actions() == []


def test_arrival_that_wont_open_yet_is_retried(tmp_path, qtbot, monkeypatch):
    import doc_store
    from pdf_doc import PdfDoc, PdfOpenError
    win = _window(qtbot, tmp_path)
    path = write_pdf(tmp_path / 'busy.pdf', 2)
    real_open, calls = PdfDoc.open, []

    def busy_once(p):                       # OneDrive holds the file the first time we read it
        calls.append(p)
        if len(calls) == 1:
            raise PdfOpenError('sharing violation')
        return real_open(p)
    monkeypatch.setattr(doc_store.PdfDoc, 'open', staticmethod(busy_once))
    win.watcher.group_ready.emit([Ready(path, 2)])
    assert win.store.docs[-1].failed
    qtbot.waitUntil(lambda: not win.store.docs[-1].failed, timeout=3000)
    assert win.store.docs[-1].page_count == 2
    assert win.focus == Position(len(win.store.docs) - 1, 0)
