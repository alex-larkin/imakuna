# Scans Folder Monitor: main window
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Rewritten for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: toolbar, strip, carousel.
#   Updated by Claude (Claude Opus 5.5) on 01 Dec, 2026: red CHIME FAILED marker.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: folder dropdown and per-folder totals,
#   all-pages / page-1 view, focus kept in place, light/dark themes, overflowing settings bar.
#
# Layout, top to bottom:
#   top row   [Scans v]  MUTED  CHIME FAILED
#             [x] Chime [x] Announcement [x] Show all pages [x] Letter/A4  Zoom: [200] %
#             [x] Keep screen on  >>      ...      12 PDFs · 19 pages   (right-click -> Reset)
#             Only the settings bar overflows (into >>); the dropdown, markers and totals never do.
#   strip     the newest max_documents documents, every page side by side at a fixed
#             zoom, newest at the right edge; the focused page has an outline
#   carousel  the same documents as fixed-height thumbnails; outline = focused document
#   status    Document n of N · Page p of P · Arrived ... · file name
#
# Left/Right move the focus one PAGE at a time across documents (one PDF at a time in
# page-1 mode). A new scan always takes the focus. The window never raises, focuses or
# flashes itself on arrival - the chime and voice are the alert (only a second launch
# brings it forward).

import ctypes
import logging
import os
import time

from PySide6.QtCore import QEvent, QFile, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox,
                               QSizePolicy, QSpinBox, QStatusBar, QVBoxLayout, QWidget, QWidgetAction)

from arrivals import plan_announcements, settle_group
from config import add_folder, save_config, text
from doc_store import DocStore
from folder_combo import FolderCombo
from history import Entry, Position, DocumentHistory, norm_folder, step
from layout import page_px, page_zoom, restore_scroll, thumb_px
from overflow_row import OverflowRow
from page_row import PageRow
from screen_awake import should_keep_awake
from theme import current_theme

log = logging.getLogger(__name__)

BIG_COUNT_MS = 4000
OVERLAY_MARGIN = 10
STRIP_MARGIN = 16
STRIP_PAGE_GAP = 3                  # 3.0: pages of one PDF sit close together on a tray
STRIP_DOC_GAP = 40
STRIP_TRAY = dict(tray_pad=6, tray_radius=8, badge_size=26, badge_inset=6)
THUMB_MARGIN = 8
THUMB_PAGE_GAP = 2
THUMB_DOC_GAP = 14
THUMB_TRAY = dict(tray_pad=3, tray_radius=4, badge_size=16, badge_inset=3)
STRIP_CACHE_BYTES = 150 * 1024 * 1024
THUMB_CACHE_BYTES = 30 * 1024 * 1024
ZOOM_RANGE = (10, 400)              # 800% of a letter page is ~350 MB per render
RETRY_FAILED_MS = (1500, 5000)      # re-try a new arrival that wouldn't open (OneDrive busy)
AWAKE_CHECK_MS = 30_000             # how often the keep-screen-on rule is re-checked
DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_REMOTE = 2, 3, 4   # GetDriveTypeW results


def drive_type(path):
    """Windows drive type of the volume holding path (DRIVE_FIXED = a local disk)."""
    root = os.path.splitdrive(os.path.abspath(path))[0] + '\\'
    return ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(root))


class _StripSource:
    """Feeds the big strip: each page at the zoom (or 100% for letter/A4 width)."""

    def __init__(self, win):
        self.win = win

    def _zoom(self, width_pt):
        c = self.win.cfg
        return page_zoom(width_pt, c['zoom_percent'], c['full_size_at_100'], c['full_size_min_width_pt'])

    def sizes(self):
        return [[page_px(w, h, self._zoom(w)) for w, h in self.win._shown_sizes(d)] for d in self.win.store.docs]

    def badge(self, doc):
        return self.win._badge(doc)

    def render(self, doc, page, w, h, dpr):
        d = self.win.store.docs[doc]
        if d.failed:
            return None
        width_pt = d.sizes[page][0]
        return d.pdf.render_scaled(page, w * dpr / width_pt)

    def key(self, doc, page):
        d = self.win.store.docs[doc]
        return ('strip', d.path, d.mtime, page)

    def card_text(self, doc):
        return self.win.tr_('card_open_failed', name=os.path.basename(self.win.store.docs[doc].path))


class _ThumbSource:
    """Feeds the carousel: fixed height, very tall pages cropped to their top."""

    def __init__(self, win):
        self.win = win

    def sizes(self):
        th = self.win.cfg['thumbnail_height']
        return [[thumb_px(w, h, th)[:2] for w, h in self.win._shown_sizes(d)] for d in self.win.store.docs]

    def badge(self, doc):
        return self.win._badge(doc)

    def render(self, doc, page, w, h, dpr):
        d = self.win.store.docs[doc]
        if d.failed:
            return None
        width_pt, height_pt = d.sizes[page]
        _, th, visible_pt = thumb_px(width_pt, height_pt, self.win.cfg['thumbnail_height'])
        return d.pdf.render_scaled(page, th * dpr / visible_pt, crop_bottom_pt=height_pt - visible_pt)

    def key(self, doc, page):
        d = self.win.store.docs[doc]
        return ('thumb', d.path, d.mtime, page)

    def card_text(self, doc):
        return ''


class MainWindow(QMainWindow):
    def __init__(self, cfg, history, watcher, announcer, folder_totals, totals_path, strings, fallbacks,
                 config_path=None, awake=None):
        super().__init__()
        self.awake = awake                  # ScreenAwake (None = don't touch the display)
        self._last_arrival = None           # time.monotonic() of the last scan, for the 15-minute hold
        self._closed = False
        self.cfg = cfg
        self.config_path = config_path
        self.history = history
        self.watcher = watcher
        self.announcer = announcer
        self.folder_totals = folder_totals                       # every folder's counts
        self.totals = folder_totals.for_folder(cfg['watch_folder'])   # the selected folder's
        self.totals_path = totals_path
        self._s, self._fb = strings, fallbacks

        lo, hi = ZOOM_RANGE
        cfg['zoom_percent'] = max(lo, min(hi, int(cfg['zoom_percent'])))   # a hand-edited value
        self.store = DocStore()
        self.focus = None                   # Position(doc index in store, page) or None

        self.setWindowTitle(self.tr_('window_title'))
        self.resize(1400, 860)
        self.setFocusPolicy(Qt.StrongFocus)

        self._build_toolbar()

        self.strip = PageRow(_StripSource(self), highlight='page', wheel_horizontal=False,
                             margin=STRIP_MARGIN, page_gap=STRIP_PAGE_GAP, doc_gap=STRIP_DOC_GAP,
                             cache_bytes=STRIP_CACHE_BYTES, role='strip', **STRIP_TRAY)
        # Always on: a vertical scrollbar that comes and goes would change the width the
        # right-alignment is computed from (re-laid out anyway, but this avoids flicker).
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.carousel = PageRow(_ThumbSource(self), highlight='doc', wheel_horizontal=True,
                                margin=THUMB_MARGIN, page_gap=THUMB_PAGE_GAP, doc_gap=THUMB_DOC_GAP,
                                cache_bytes=THUMB_CACHE_BYTES, role='carousel', **THUMB_TRAY)
        self.carousel.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.carousel.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.carousel.setFixedHeight(cfg['thumbnail_height'] + 2 * THUMB_MARGIN
                                     + self.carousel.horizontalScrollBar().sizeHint().height())
        self.strip.clicked.connect(lambda doc, page: self._set_focus(doc, page))
        self.carousel.clicked.connect(lambda doc, page: self._set_focus(doc, 0, whole_doc=True))
        self.strip.double_clicked.connect(lambda doc, page: self._open_externally(doc))
        self.carousel.double_clicked.connect(lambda doc, page: self._open_externally(doc))
        self.strip.context_requested.connect(self._doc_menu)
        self.carousel.context_requested.connect(lambda doc, page, pos: self._doc_menu(doc, 0, pos))

        central = QWidget()
        box = QVBoxLayout(central)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.strip, 1)
        box.addWidget(self.carousel)
        self.setCentralWidget(central)

        self.info = QLabel()
        # Ignored: long file names get clipped instead of forcing the window wider.
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.info.setMinimumWidth(1)
        bar = QStatusBar()
        bar.addWidget(self.info, 1)
        self.setStatusBar(bar)

        self.big = QLabel(self)
        self.big.setStyleSheet(
            'background: rgba(0,90,160,215); color: white; padding: 8px 24px; border-radius: 10px;')
        self.big.setFont(QFont(self.font().family(), 32, QFont.Bold))
        self.big.hide()
        self._big_timer = QTimer(self, singleShot=True, interval=BIG_COUNT_MS, timeout=self.big.hide)

        watcher.group_ready.connect(self.on_group_ready)
        watcher.removed.connect(self.on_removed)
        watcher.folder_available.connect(self.on_folder_available)
        announcer.chime_failed.connect(self.on_chime_failed)
        announcer.chime_ok.connect(self.on_chime_ok)
        # A bound method, not a lambda: Qt drops the connection when this window is destroyed.
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_color_scheme_changed)

        # Re-check the screen-on rule every 30 s, so the post-scan hold actually ends.
        self._awake_timer = QTimer(self, interval=AWAKE_CHECK_MS, timeout=self._update_awake)
        self._awake_timer.start()

        self._apply_audio_settings()
        self._refresh_totals()
        self._reload_and_focus_newest()

    # -- toolbar ---------------------------------------------------------------

    def _build_toolbar(self):
        # The top row is a plain widget, so only the settings bar inside it can overflow
        # (Qt hides a toolbar's items from the right end first, which would hide the totals).
        # Spacing by layout, NEVER a style sheet: a sheet on a container froze its children's
        # palette, so after a live switch to dark mode "Zoom:" was black on black (02 Dec 2026).
        row = QWidget()
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(8, 4, 8, 4)
        row_lay.setSpacing(12)
        self.setMenuWidget(row)

        self.folder_combo = FolderCombo()
        self.folder_combo.folder_chosen.connect(self._switch_folder)
        self.folder_combo.add_requested.connect(self._add_folder)
        self._refresh_folder_combo()
        row_lay.addWidget(self.folder_combo)

        # Not a QToolBar: outside a QMainWindow's toolbar area Qt disables a toolbar's own >>
        # button, so clicking it did nothing (02 Dec 2026). OverflowRow hides what doesn't fit
        # and its >> opens our menu of exactly those settings.
        tb = OverflowRow(spacing=12)
        tb.more_clicked.connect(self._show_overflow_menu)
        self.settings_bar = tb

        def checkbox(string_id, key):
            cb = QCheckBox(self.tr_(string_id))
            cb.setChecked(bool(self.cfg[key]))
            cb.setFocusPolicy(Qt.NoFocus)                # arrow keys always reach the window
            cb.toggled.connect(lambda on: self._setting_changed(key, bool(on)))
            tb.add(cb)
            return cb

        self.muted_label = QLabel(self.tr_('toolbar_muted'))
        self.muted_label.setToolTip(self.tr_('tooltip_muted'))
        self.muted_label.setStyleSheet(
            'background: #c00000; color: white; font-weight: bold; padding: 2px 10px; border-radius: 4px;')
        # A toolbar shows/hides its widgets through their QActions and only re-lays out
        # later; a plain container keeps the label's visibility immediate and reliable.
        holder = QWidget()
        lay = QHBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.muted_label)

        # A chime that didn't play: silence would otherwise read as "no scan arrived".
        self.chime_failed_label = QLabel(self.tr_('toolbar_chime_failed'))
        self.chime_failed_label.setToolTip(self.tr_('tooltip_chime_failed'))
        self.chime_failed_label.setStyleSheet(self.muted_label.styleSheet())
        self.chime_failed_label.hide()
        lay.addWidget(self.chime_failed_label)
        row_lay.addWidget(holder)                        # beside the dropdown: never in the overflow
        row_lay.addWidget(tb, 1)

        # All settings are one group, in the user's order; the rightmost overflow first.
        self.chime_box = checkbox('toolbar_chime', 'chime_enabled')
        self.speech_box = checkbox('toolbar_speech', 'speech_enabled')
        self.show_all_box = checkbox('toolbar_show_all_pages', 'show_all_pages')
        self.full_size_box = checkbox('toolbar_full_size', 'full_size_at_100')

        self.zoom_label = QLabel(self.tr_('toolbar_zoom'))
        self.zoom_box = QSpinBox()
        self.zoom_box.setRange(*ZOOM_RANGE)
        self.zoom_box.setSingleStep(25)
        self.zoom_box.setValue(int(self.cfg['zoom_percent']))
        self.zoom_box.setSuffix(self.tr_('toolbar_zoom_suffix'))
        self.zoom_box.setKeyboardTracking(False)         # apply on Enter / focus-out, not per keystroke
        self.zoom_box.setFocusPolicy(Qt.ClickFocus)
        # Hand the arrow keys back after every change (Enter, an arrow-button click, the
        # wheel) - keyboardTracking is off, so this never fires in the middle of typing.
        self.zoom_box.valueChanged.connect(self._zoom_changed)
        self.zoom_box.editingFinished.connect(self.setFocus)
        zoom = QWidget()                                 # label and box overflow together
        zoom_lay = QHBoxLayout(zoom)
        zoom_lay.setContentsMargins(0, 0, 0, 0)
        zoom_lay.setSpacing(6)
        zoom_lay.addWidget(self.zoom_label)
        zoom_lay.addWidget(self.zoom_box)
        tb.add(zoom)

        self.keep_awake_box = checkbox('toolbar_keep_screen_on', 'keep_screen_on')
        self.keep_awake_box.setToolTip(self.tr_('tooltip_keep_screen_on',
                                                minutes=self.cfg['keep_screen_on_minutes']))

        self.totals_label = QLabel()
        f = self.totals_label.font()
        f.setPointSize(12)
        f.setBold(True)
        self.totals_label.setFont(f)
        self.totals_label.setContextMenuPolicy(Qt.CustomContextMenu)
        self.totals_label.customContextMenuRequested.connect(self._totals_menu)
        row_lay.addWidget(self.totals_label)             # right end: never in the overflow

    def _overflow_menu(self):
        """A menu of the settings that don't fit in the bar right now (same order, same effect)."""
        menu = self._styled_menu()
        for cb in (self.chime_box, self.speech_box, self.show_all_box, self.full_size_box):
            self._add_overflow_checkbox(menu, cb)
        if not self.zoom_box.isVisible():
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(24, 4, 12, 4)
            lay.addWidget(QLabel(self.zoom_label.text()))
            spin = QSpinBox()
            spin.setRange(self.zoom_box.minimum(), self.zoom_box.maximum())
            spin.setSingleStep(self.zoom_box.singleStep())
            spin.setSuffix(self.zoom_box.suffix())
            spin.setValue(self.zoom_box.value())
            spin.setKeyboardTracking(False)      # apply on Enter, not per keystroke (like the bar's box)
            spin.valueChanged.connect(self.zoom_box.setValue)
            lay.addWidget(spin)
            action = QWidgetAction(menu)
            action.setDefaultWidget(row)
            menu.addAction(action)
        self._add_overflow_checkbox(menu, self.keep_awake_box)
        return menu

    def _add_overflow_checkbox(self, menu, cb):
        if cb.isVisible():
            return                                   # it fits: not repeated in the menu
        action = menu.addAction(cb.text())
        action.setCheckable(True)
        action.setChecked(cb.isChecked())
        action.setToolTip(cb.toolTip())
        action.toggled.connect(cb.setChecked)        # same path as clicking the checkbox itself

    def _show_overflow_menu(self):
        menu = self._overflow_menu()
        if menu.actions():
            button = self.settings_bar.more_button
            self._exec_menu(menu, button.mapToGlobal(button.rect().bottomLeft()))
        self.setFocus()                              # arrow keys back to the window

    # -- folders ---------------------------------------------------------------

    def _refresh_folder_combo(self):
        self.folder_combo.set_folders(self.cfg['watch_folders'], self.cfg['watch_folder'],
                                      self.tr_('combo_add_folder'))

    def _save_settings(self):
        if self.config_path:
            try:
                save_config(self.cfg, self.config_path)
            except OSError:
                log.exception('Could not save settings to %s', self.config_path)

    def _switch_folder(self, path):
        """Watch another folder: fresh start, its files are history (no chimes), its own totals."""
        if norm_folder(path) == norm_folder(self.cfg['watch_folder']):
            return
        log.info('Folder switched: %s -> %s', self.cfg['watch_folder'], path)
        self.cfg['watch_folder'] = path
        self._save_settings()
        self.totals = self.folder_totals.for_folder(path)
        self._refresh_totals()
        self._refresh_folder_combo()
        self.setFocus()
        self.watcher.set_folder(path)        # its folder_available reloads the strip (on_folder_available)

    def _add_folder(self):
        start = os.path.dirname(os.path.normpath(self.cfg['watch_folder']))
        path = QFileDialog.getExistingDirectory(self, self.tr_('picker_title'), start)
        self.setFocus()
        if not path:
            log.info('Add folder cancelled')
            return
        stored = add_folder(self.cfg, os.path.normpath(path))
        log.info('Folder added: %s', stored)
        self._save_settings()
        self._refresh_folder_combo()
        self._switch_folder(stored)

    def _zoom_changed(self, value):
        self._setting_changed('zoom_percent', int(value))
        self.setFocus()

    def createPopupMenu(self):
        return None                                      # no "hide toolbar" right-click menu

    def _setting_changed(self, key, value):
        old = self.cfg.get(key)
        if old == value:
            return
        self.cfg[key] = value
        log.info('Setting %s = %r', key, value)
        self._save_settings()
        if key in ('chime_enabled', 'speech_enabled'):
            self._apply_audio_settings()
        elif key == 'keep_screen_on':
            self._update_awake()
        elif key == 'zoom_percent':
            self._relayout_keeping_focus(zoom_ratio=value / old if old else 1.0)
        elif key == 'show_all_pages':
            # To page-1 mode: page 1 takes the spot the focused page had. Back: page 1 stays put.
            self._relayout_keeping_focus(new_page=0)
        elif key == 'full_size_at_100':
            self._relayout_keeping_focus()

    def _relayout_keeping_focus(self, new_page=None, zoom_ratio=1.0):
        """Re-lay out both rows after a view setting changed, keeping the focused page where it was."""
        screen_x = self._focus_screen_x()
        vbar = self.strip.verticalScrollBar()
        old_v = vbar.value()
        self.strip.relayout()
        self.carousel.relayout()
        if self.focus is None:
            return
        doc = self.focus.document
        self._set_focus(doc, self.focus.page if new_page is None else new_page, scroll=False)
        self._restore_focus_x(screen_x)
        vbar.setRange(0, max(0, self.strip.canvas.height() - self.strip.viewport().height()))
        vbar.setValue(round(old_v * zoom_ratio))
        self.carousel.show_doc(doc)

    def _restore_focus_x(self, screen_x, nudge=True):
        """Scroll the strip so the focused page's left edge is at screen_x (or just show it).

        nudge=False keeps the exact spot even if the page is partly off-screen: after a file
        is removed, the strip stays exactly where the user left it (2.0 behavior)."""
        box = next((b for b in self.strip.boxes
                    if b.doc == self.focus.document and b.page == self.focus.page), None)
        if box is None:
            return
        if screen_x is None:
            self.strip.show_page(box.doc, box.page)
            return
        bar, view_w = self.strip.horizontalScrollBar(), self.strip.viewport().width()
        max_scroll = max(0, self.strip.canvas.width() - view_w)
        bar.setRange(0, max_scroll)
        if nudge:
            bar.setValue(restore_scroll(box.x, box.w, screen_x, view_w, max_scroll))
        else:
            bar.setValue(max(0, min(box.x - screen_x, max_scroll)))

    def _apply_audio_settings(self):
        chime, speech = bool(self.cfg['chime_enabled']), bool(self.cfg['speech_enabled'])
        self.announcer.set_chime_enabled(chime)
        self.announcer.set_speech_enabled(speech)
        # Both off = the "silence means it failed" safety net is gone. Never let that be invisible.
        self.muted_label.setVisible(not (chime or speech))
        if not chime:
            self.chime_failed_label.hide()       # it can't fail while it's off

    def _is_active(self):
        return self.isActiveWindow()

    def _update_awake(self):
        """Display on while this window is active, or for keep_screen_on_minutes after a scan."""
        if self.awake is None or self._closed:
            return                          # after close, no late event may turn the display back on
        self.awake.set(should_keep_awake(bool(self.cfg['keep_screen_on']), self._is_active(),
                                         self._last_arrival, time.monotonic(),
                                         float(self.cfg['keep_screen_on_minutes'])))

    def _on_color_scheme_changed(self, _scheme):
        self._apply_theme()

    def _apply_theme(self, theme=None):
        """Recolor both rows for Windows' light/dark mode (also called live when it changes)."""
        theme = theme or current_theme()
        log.info('Theme: %s', 'dark' if theme.dark else 'light')
        self.strip.set_theme(theme)
        self.carousel.set_theme(theme)

    def on_chime_failed(self):
        log.warning('Chime did not play; showing the CHIME FAILED marker')
        self.chime_failed_label.show()

    def on_chime_ok(self):
        if not self.chime_failed_label.isHidden():
            log.info('Chime played again; hiding the CHIME FAILED marker')
        self.chime_failed_label.hide()

    # -- helpers ---------------------------------------------------------------

    def tr_(self, string_id, **kw):
        return text(self._s, self._fb, string_id, **kw)

    def _visible_pages(self, doc):
        """How many of this doc's pages are drawn: 1 in page-1-only mode."""
        return self.store.docs[doc].page_count if self.cfg['show_all_pages'] else 1

    def _shown_sizes(self, d):
        return d.sizes if self.cfg['show_all_pages'] else d.sizes[:1]

    def _badge(self, doc):
        """Page count for the circle in page-1-only mode; None for 1-page or unreadable PDFs."""
        d = self.store.docs[doc]
        if self.cfg['show_all_pages'] or d.failed or d.page_count < 2:
            return None
        return d.page_count

    def _focused_path(self):
        if self.focus is None or self.focus.document >= len(self.store.docs):
            return None
        return self.store.docs[self.focus.document].path

    def _reload(self):
        """Make the store match the newest max_documents entries, and re-lay out both rows."""
        self.store.sync(self.history.recent(int(self.cfg['max_documents'])))
        message = None if self.store.docs else self.tr_('notice_no_documents')
        self.strip.set_message(message)
        self.carousel.set_message(None)
        self.carousel.relayout()

    def _reload_and_focus_newest(self):
        self._reload()
        if self.store.docs:
            self._set_focus(len(self.store.docs) - 1, 0, whole_doc=True)
        else:
            self._clear_focus()

    def _clear_focus(self):
        self.focus = None
        self.strip.set_focus(None, None)
        self.carousel.set_focus(None, None)
        self.info.setText('')

    def _set_focus(self, doc, page, whole_doc=False, scroll=True):
        page = max(0, min(page, self._visible_pages(doc) - 1))   # a file may have shrunk; page-1 mode
        self.focus = Position(doc, page)
        self.strip.set_focus(doc, page)
        self.carousel.set_focus(doc, page)
        if scroll:
            if whole_doc:
                self.strip.show_doc(doc)
            self.strip.show_page(doc, page)              # too wide for the view: this page wins
            self.strip.verticalScrollBar().setValue(0)   # every page starts at its top (as in 1.0)
            self.carousel.show_doc(doc)
        self._update_status()

    def _focus_screen_x(self):
        """Where the focused page's left edge is on screen, or None."""
        if self.focus is None:
            return None
        box = next((b for b in self.strip.boxes
                    if b.doc == self.focus.document and b.page == self.focus.page), None)
        return None if box is None else box.x - self.strip.horizontalScrollBar().value()

    def _keep_focus_in_place(self, path, page, screen_x):
        """After a reload, re-find the focused document and keep it where it was on screen."""
        index = None if path is None else self.store.index_of(path)
        if index is None:
            self._reload_and_focus_newest()
            return
        self._set_focus(index, page, scroll=False)
        if screen_x is not None:
            self._restore_focus_x(screen_x, nudge=False)
        self.carousel.show_doc(index)

    def _retry_failed(self):
        if not any(d.failed for d in self.store.docs):
            return
        path, x = self._focused_path(), self._focus_screen_x()
        page = self.focus.page if self.focus else 0
        self._reload()                                   # DocStore re-tries every failed doc
        self._keep_focus_in_place(path, page, x)

    def _update_status(self):
        if self.focus is None:
            self.info.setText('')
            return
        d = self.store.docs[self.focus.document]
        arrived = time.strftime('%d %b %Y %H:%M', time.localtime(d.mtime))
        self.info.setText(self.tr_('status_separator').join([
            self.tr_('status_document_of', index=self.focus.document + 1, count=len(self.store.docs)),
            self.tr_('status_page_of', page=self.focus.page + 1, pages=d.page_count),
            self.tr_('status_arrived', time=arrived),
            os.path.basename(d.path),
        ]))

    def _flash(self, message):
        self.big.setText(message)
        self.big.adjustSize()
        self._place_overlay()
        self.big.show()
        self.big.raise_()               # z-order within this window only
        self._big_timer.start()

    def _place_overlay(self):
        top = self.strip.mapTo(self, self.strip.rect().topLeft()).y() + OVERLAY_MARGIN
        self.big.move((self.width() - self.big.width()) // 2, top)

    # -- totals ----------------------------------------------------------------

    def _refresh_totals(self):
        self.totals_label.setText(self.tr_('totals_label', pdfs=self.totals.pdfs, pages=self.totals.pages))

    def _open_externally(self, doc):
        """Double-click: open that PDF in the OS default PDF app."""
        if doc >= len(self.store.docs):
            return
        path = self.store.docs[doc].path
        ok = QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        log.info('Open in default app %s: %s', 'ok' if ok else 'FAILED', os.path.basename(path))

    def _styled_menu(self):
        """A right-click menu, built fresh each time with explicit colors for the current theme."""
        menu = QMenu(self)
        # Explicit colours: the platform style can paint this menu white-on-white in light mode.
        # (A sheet on a short-lived popup is safe; it's containers that must not have one.)
        dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        bg, fg, hi = ('#2b2b2b', '#f0f0f0', '#005aa0') if dark else ('#ffffff', '#1a1a1a', '#cce4f7')
        menu.setStyleSheet(
            'QMenu { background: %s; color: %s; border: 1px solid #808080; }'
            'QMenu::item { padding: 5px 24px; background: transparent; }'
            'QMenu::item:selected { background: %s; color: %s; }'
            % (bg, fg, hi, '#ffffff' if dark else '#000000'))
        return menu

    def _exec_menu(self, menu, global_pos):
        """Show a menu and return the chosen action (a seam for tests)."""
        return menu.exec(global_pos)

    def _save_totals(self):
        try:
            self.folder_totals.save(self.totals_path)
        except OSError:
            log.exception('Could not save totals to %s', self.totals_path)

    def _totals_menu(self, point):
        menu = self._styled_menu()
        reset = menu.addAction(self.tr_('menu_reset'))
        if self._exec_menu(menu, self.totals_label.mapToGlobal(point)) is reset:
            log.info('Totals reset for %s (were %d PDFs, %d pages)', self.cfg['watch_folder'],
                     self.totals.pdfs, self.totals.pages)
            self.totals.reset()
            self._save_totals()
            self._refresh_totals()

    # -- delete ----------------------------------------------------------------

    def _doc_menu(self, doc, page, global_pos):
        """Right-click on a page: focus it first (the outline shows which PDF), then offer Delete…"""
        if doc >= len(self.store.docs):
            return
        self._set_focus(doc, page)
        menu = self._styled_menu()
        delete = menu.addAction(self.tr_('menu_delete'))
        if self._exec_menu(menu, global_pos) is delete:
            self._request_delete(doc)

    def delete_prompt_text(self, path, pages):
        name = os.path.basename(path)
        if pages == 1:
            return self.tr_('confirm_delete_text_one', name=name)
        return self.tr_('confirm_delete_text_n', name=name, pages=pages)

    def _confirm_delete(self, path, pages):
        """Yes - delete (to Recycle Bin) / Cancel. Cancel is the default and the Esc button."""
        box = QMessageBox(QMessageBox.Warning, self.tr_('confirm_delete_title'),
                          self.delete_prompt_text(path, pages), parent=self)
        yes = box.addButton(self.tr_('button_delete_yes'), QMessageBox.DestructiveRole)
        cancel = box.addButton(self.tr_('button_cancel'), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        return box.clickedButton() is yes

    def _trash(self, path):
        """Move to the Recycle Bin. Never a permanent delete. True on success."""
        result = QFile.moveToTrash(path)
        return bool(result[0] if isinstance(result, tuple) else result)

    def _show_delete_failed(self, name):
        QMessageBox.warning(self, self.tr_('delete_failed_title'), self.tr_('delete_failed_text', name=name))

    def _show_cannot_recycle(self, name):
        QMessageBox.warning(self, self.tr_('delete_failed_title'), self.tr_('delete_no_recycle_text', name=name))

    def _request_delete(self, doc):
        if doc is None or not 0 <= doc < len(self.store.docs):
            return
        d = self.store.docs[doc]
        path, name = d.path, os.path.basename(d.path)
        # Pick who gets the focus NOW, by path: the reload below (and any arrival during the
        # dialog) shifts indexes - with more PDFs than max_documents an older one slides in.
        # The next OLDER document; if the oldest shown was deleted, the next newer.
        neighbor = doc - 1 if doc > 0 else doc + 1
        next_path = self.store.docs[neighbor].path if 0 <= neighbor < len(self.store.docs) else None
        kind = drive_type(path)
        if kind != DRIVE_FIXED:
            # Network and removable drives have no Recycle Bin: Windows would delete the file
            # PERMANENTLY and still report success. Never a permanent delete - refuse.
            log.warning('Delete refused, drive type %s has no Recycle Bin: %s', kind, path)
            self._show_cannot_recycle(name)
            self.setFocus()
            return
        if not self._confirm_delete(path, d.page_count):
            log.info('Delete cancelled: %s', name)
            self.setFocus()
            return
        if not self._trash(path):
            log.error('Could not move to the Recycle Bin (file kept): %s', path)
            self._show_delete_failed(name)
            self.setFocus()
            return
        log.info('Deleted to the Recycle Bin: %s', name)
        self.watcher.forget_announced(path)       # a re-scan with the same name must still chime
        self.history.remove(path)
        self._reload()
        index = None if next_path is None else self.store.index_of(next_path)
        if index is None and self.store.docs:
            index = max(0, min(doc - 1, len(self.store.docs) - 1))   # neighbor gone meanwhile
        if index is not None:
            self._set_focus(index, 0, whole_doc=True)
        else:
            self._clear_focus()
        self.setFocus()

    # -- watcher signals -------------------------------------------------------

    def on_group_ready(self, items):
        def mtime_of(path):
            try:
                return os.stat(path).st_mtime
            except OSError:
                return None
        settled = settle_group(items, mtime_of)
        for r in items:
            if all(r is not s for s, _ in settled):
                log.info('Vanished before it was announced, not counted: %s', os.path.basename(r.path))
        if not settled:
            return
        self._last_arrival = time.monotonic()
        self._update_awake()
        for r, mtime in settled:
            self.history.add(Entry(r.path, mtime))
            self.totals.add(r.pages)
        self._save_totals()
        self._refresh_totals()
        announcements = plan_announcements([r for r, _ in settled], self.cfg['burst_limit'])
        for a in announcements:
            self.announcer.enqueue(a)

        self._reload()
        newest = settled[-1][0]
        index = self.store.index_of(newest.path)
        if index is not None:
            self._set_focus(index, 0, whole_doc=True)
            readable = [r.path for r, _ in settled if r.pages > 0]
            if any(self.store.docs[i].failed for i in map(self.store.index_of, readable) if i is not None):
                # It opened for the watcher a moment ago, so it is readable: OneDrive was busy.
                for ms in RETRY_FAILED_MS:
                    QTimer.singleShot(ms, self._retry_failed)
        else:
            log.warning('Newest arrival %s is older than the newest %d documents; not shown',
                        os.path.basename(newest.path), self.cfg['max_documents'])
        last = announcements[-1]
        if last.kind == 'burst':
            self._flash(self.tr_('big_n_new_scans', n=last.count))
        elif last.kind == 'document':
            key = 'big_page_count_one' if last.pages == 1 else 'big_page_count_n'
            self._flash(self.tr_(key, n=last.pages))
        # Deliberately no raise_/activateWindow/alert: the window stays where the user put it.

    def on_removed(self, path):
        focused, x = self._focused_path(), self._focus_screen_x()
        page = self.focus.page if self.focus else 0
        self.history.remove(path)
        log.info('Removed: %s', os.path.basename(path))
        self._reload()
        self._keep_focus_in_place(focused, page, x)   # or the newest, if the focused one went

    def on_folder_available(self, ok):
        if ok:
            self.history = DocumentHistory.from_folder(self.cfg['watch_folder'])
            self._reload_and_focus_newest()
        else:
            self.store.sync([])
            self._clear_focus()
            self.carousel.relayout()
            self.strip.set_message(self.tr_('notice_folder_missing', folder=self.cfg['watch_folder']))

    # -- Qt events -------------------------------------------------------------

    def keyPressEvent(self, event):
        key = event.key()
        bar = self.strip.verticalScrollBar()
        if key in (Qt.Key_Left, Qt.Key_Right) and self.focus is not None:
            delta = -1 if key == Qt.Key_Left else 1
            new = step(self.focus, delta, len(self.store.docs), self._visible_pages)
            if new != self.focus:
                self._set_focus(new.document, new.page)
        elif key == Qt.Key_Delete:
            if self.focus is not None:
                self._request_delete(self.focus.document)
        elif key == Qt.Key_Up:
            bar.setValue(bar.value() - bar.singleStep() * 3)
        elif key == Qt.Key_Down:
            bar.setValue(bar.value() + bar.singleStep() * 3)
        elif key == Qt.Key_PageUp:
            bar.setValue(bar.value() - bar.pageStep())
        elif key == Qt.Key_PageDown:
            bar.setValue(bar.value() + bar.pageStep())
        else:
            super().keyPressEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange:
            self._update_awake()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.big.isVisible():
            self._place_overlay()

    def closeEvent(self, event):
        self._closed = True
        self._awake_timer.stop()
        if self.awake is not None:
            self.awake.set(False)
        self.watcher.stop()
        self.store.close()
        super().closeEvent(event)
