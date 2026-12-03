# Scans Folder Monitor: a horizontal, lazily painted row of pages
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: themes, trays, page-count badges,
#   right-click signal; no style sheet (it froze the scrollbars' palette on a live theme switch).
#
# One widget serves as both the big strip and the thumbnail carousel. Positions come
# from layout.lay_out_row (pure, tested); only pages that intersect the area being
# painted are rendered, and rendered pages live in a byte-capped LRU, so 30 tall
# documents at 200% never sit in memory all at once.
#
# The "source" object supplies the content:
#   sizes()                       -> [[(w, h), ...] per doc]  logical px
#   render(doc, page, w, h, dpr)  -> QImage, or None for a PDF that can't be opened
#   key(doc, page)                -> hashable identity of that page's content
#   card_text(doc)                -> text drawn on an error card ('' for none)
#   badge(doc)                    -> (optional) page count to show in a circle, or None
#
# A document showing 2+ pages sits on a "tray" (a rounded rectangle, darker than the
# row) so its pages read as one item.

import logging

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QScrollArea, QWidget

from cache import ByteLRU
from layout import doc_span, lay_out_row, scroll_to_show, tray_rects
from theme import current_theme

log = logging.getLogger(__name__)

FOCUS_WIDTH = 3
CARD_COLOR = QColor('#f4f4f4')
CARD_BORDER = QColor('#c03030')
_FAILED = object()                        # cached "this page can't be rendered"


class _Canvas(QWidget):
    def __init__(self, row):
        super().__init__()
        self._row = row
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self._row._paint(painter, event.rect())
        finally:
            painter.end()

    def mousePressEvent(self, event):
        self.window().setFocus()          # take the arrow keys back from the zoom box
        if event.button() == Qt.LeftButton:
            self._row._click(event.position().toPoint())

    def mouseDoubleClickEvent(self, event):
        # The first press of the double-click already focused the page via mousePressEvent.
        if event.button() == Qt.LeftButton:
            self._row._double_click(event.position().toPoint())

    def contextMenuEvent(self, event):
        self._row._context(event.pos(), event.globalPos())


class PageRow(QScrollArea):
    clicked = Signal(int, int)            # doc, page
    double_clicked = Signal(int, int)     # doc, page
    context_requested = Signal(int, int, QPoint)   # doc, page, global position (right-click on a page)

    def __init__(self, source, *, highlight, wheel_horizontal, margin, page_gap, doc_gap,
                 cache_bytes, role, tray_pad, tray_radius, badge_size, badge_inset, parent=None):
        super().__init__(parent)
        self.source = source
        self.highlight = highlight        # 'page' (strip) or 'doc' (carousel)
        self.role = role                  # 'strip' or 'carousel': picks the background color
        self.wheel_horizontal = wheel_horizontal
        self.margin, self.page_gap, self.doc_gap = margin, page_gap, doc_gap
        self.tray_pad, self.tray_radius = tray_pad, tray_radius
        self.badge_size, self.badge_inset = badge_size, badge_inset
        self.boxes = []
        self.focus = None                 # (doc, page) or None
        self._message = None
        self._cache = ByteLRU(cache_bytes)
        self._logged_render_errors = set()
        self._in_relayout = False

        self.canvas = _Canvas(self)
        self.setWidget(self.canvas)
        self.setWidgetResizable(False)    # we size the canvas ourselves
        self.setFocusPolicy(Qt.NoFocus)   # the window handles every key
        self.setFrameShape(QScrollArea.NoFrame)
        self.canvas.setAutoFillBackground(False)
        self._theme = None
        self.set_theme(current_theme())

    # -- public ----------------------------------------------------------------

    def set_theme(self, theme) -> None:
        """Colors for the background, trays, focus outline, notices and badges; repaints."""
        self._theme = theme
        self._background = QColor(theme.strip_bg if self.role == 'strip' else theme.carousel_bg)
        self._tray_color = QColor(theme.tray)
        self._focus_color = QColor(theme.focus)
        self._text_color = QColor(theme.text)
        self._badge_fill = QColor(theme.badge_fill)
        self._badge_text = QColor(theme.badge_text)
        # The area below a short canvas: a palette, never a style sheet (see the header).
        vp = self.viewport()
        pal = vp.palette()
        pal.setColor(QPalette.Window, self._background)
        vp.setPalette(pal)
        vp.setAutoFillBackground(True)
        self.canvas.update()

    def relayout(self) -> None:
        """Recompute every page position from the source and the current viewport width."""
        if self._in_relayout:
            return
        self._in_relayout = True
        try:
            sizes = [] if self._message is not None else self.source.sizes()
            view_w = self.viewport().width()
            self.boxes, total_w, total_h = lay_out_row(
                sizes, view_w, self.margin, self.page_gap, self.doc_gap)
            total_h = max(total_h, self.viewport().height()) if self._message is not None else total_h
            self.canvas.setFixedSize(total_w, total_h)
            self.canvas.update()
        finally:
            self._in_relayout = False

    def set_message(self, text) -> None:
        """Show a notice instead of pages (None = show pages again)."""
        self._message = text
        self.relayout()

    def set_focus(self, doc, page) -> None:
        self.focus = None if doc is None else (doc, page)
        self.canvas.update()

    def show_page(self, doc, page) -> None:
        box = self._find(doc, page)
        if box is not None:
            self._show_span(box.x, box.w)

    def show_doc(self, doc) -> None:
        if any(b.doc == doc for b in self.boxes):
            self._show_span(*doc_span(self.boxes, doc))

    def scroll_to_end(self) -> None:
        bar = self.horizontalScrollBar()
        bar.setValue(bar.maximum())

    # -- internals -------------------------------------------------------------

    def _find(self, doc, page):
        return next((b for b in self.boxes if b.doc == doc and b.page == page), None)

    def _show_span(self, left, width):
        bar = self.horizontalScrollBar()
        # The range must match the canvas we just sized, even before Qt's own update runs.
        bar.setRange(0, max(0, self.canvas.width() - self.viewport().width()))
        bar.setValue(scroll_to_show(left, width, bar.value(), self.viewport().width(), self.margin))

    def _pixmap(self, box, dpr):
        key = (self.source.key(box.doc, box.page), box.w, box.h, dpr)
        pix = self._cache.get(key)
        if pix is None:
            img = None
            try:
                img = self.source.render(box.doc, box.page, box.w, box.h, dpr)
            except Exception:             # pdfium can fail on a damaged page; draw a card instead
                if key[0] not in self._logged_render_errors:
                    self._logged_render_errors.add(key[0])
                    log.exception('Render failed for %r', key[0])
            if img is None or img.isNull():
                pix = _FAILED
                self._cache.put(key, pix, 0)
            else:
                pix = QPixmap.fromImage(img)
                pix.setDevicePixelRatio(dpr)
                self._cache.put(key, pix, img.sizeInBytes())
        return pix

    def _paint(self, painter, rect):
        painter.fillRect(rect, self._background)
        if self._message is not None:
            painter.setPen(self._text_color)
            f = painter.font()
            f.setPointSize(15)
            painter.setFont(f)
            painter.drawText(self.viewport().rect().adjusted(20, 20, -20, -20),
                             Qt.AlignCenter | Qt.TextWordWrap, self._message)
            return
        dpr = self.canvas.devicePixelRatioF()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._tray_color)
        for _, x, y, w, h in tray_rects(self.boxes, self.tray_pad):
            r = QRect(x, y, w, h)
            if r.intersects(rect):
                painter.drawRoundedRect(QRectF(r), self.tray_radius, self.tray_radius)
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setBrush(Qt.NoBrush)
        for b in self.boxes:
            r = QRect(b.x, b.y, b.w, b.h)
            if not r.intersects(rect):
                continue
            pix = self._pixmap(b, dpr)
            if pix is _FAILED:
                painter.fillRect(r, CARD_COLOR)
                painter.setPen(QPen(CARD_BORDER, 2))
                painter.drawRect(r.adjusted(1, 1, -1, -1))
                text = self.source.card_text(b.doc)
                if text:
                    painter.drawText(r.adjusted(8, 8, -8, -8), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, text)
            else:
                painter.drawPixmap(r, pix)
        self._paint_badges(painter, rect)
        self._paint_focus(painter)

    def _paint_badges(self, painter, rect):
        badge_of = getattr(self.source, 'badge', None)
        if badge_of is None:
            return
        size, inset = self.badge_size, self.badge_inset
        font = QFont(painter.font())
        font.setBold(True)
        font.setPixelSize(max(8, int(size * 0.55)))
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setFont(font)
        for b in self.boxes:
            if b.page != 0:
                continue
            circle = QRect(b.right - inset - size, b.y + inset, size, size)
            if not circle.intersects(rect):
                continue
            count = badge_of(b.doc)
            if count is None:
                continue
            painter.setPen(Qt.NoPen)
            painter.setBrush(self._badge_fill)
            painter.drawEllipse(circle)
            painter.setPen(self._badge_text)
            painter.drawText(circle, Qt.AlignCenter, str(count))
        painter.restore()

    def _paint_focus(self, painter):
        if self.focus is None:
            return
        doc, page = self.focus
        if self.highlight == 'page':
            box = self._find(doc, page)
            if box is None:
                return
            r = QRect(box.x, box.y, box.w, box.h)
        else:
            mine = [b for b in self.boxes if b.doc == doc]
            if not mine:
                return
            left, width = doc_span(self.boxes, doc)
            r = QRect(left, mine[0].y, width, max(b.h for b in mine))
        half = FOCUS_WIDTH // 2 + 1
        painter.setPen(QPen(self._focus_color, FOCUS_WIDTH))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(r.adjusted(-half, -half, half, half))

    def _box_at(self, point):
        return next((b for b in self.boxes if QRect(b.x, b.y, b.w, b.h).contains(point)), None)

    def _click(self, point):
        b = self._box_at(point)
        if b is not None:
            self.clicked.emit(b.doc, b.page)

    def _double_click(self, point):
        b = self._box_at(point)
        if b is not None:
            self.double_clicked.emit(b.doc, b.page)

    def _context(self, point, global_point):
        b = self._box_at(point)
        if b is not None:
            self.context_requested.emit(b.doc, b.page, global_point)

    # -- Qt events -------------------------------------------------------------

    def viewportEvent(self, event):
        # A scrollbar appearing or the window resizing changes the viewport width, and
        # right-alignment depends on it - so re-lay out on every viewport resize.
        if event.type() == QEvent.Resize:
            self.relayout()
            if self.focus is not None:
                if self.highlight == 'page':
                    self.show_page(*self.focus)
                else:
                    self.show_doc(self.focus[0])
        return super().viewportEvent(event)

    def wheelEvent(self, event):
        horizontal = self.wheel_horizontal or bool(event.modifiers() & Qt.ShiftModifier)
        if horizontal:
            bar = self.horizontalScrollBar()
            delta = event.angleDelta().y() or event.angleDelta().x()
            bar.setValue(bar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)
