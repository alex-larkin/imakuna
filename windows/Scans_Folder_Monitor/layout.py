# Scans Folder Monitor: sizes and positions for the strip and the carousel
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: tray_rects(), restore_scroll().
#
# Pure logic, no Qt. Both rows are the same shape: documents left to right, oldest
# first, each document's pages side by side, everything aligned along the top. When
# the row is narrower than the window it is right-aligned, so the newest document
# always sits at the right edge. Sizes are Qt logical pixels; 100% zoom = the PDF's
# point size at Qt's 96 logical px per inch (no real-world calibration).

from dataclasses import dataclass
from typing import List, Tuple

PT_TO_PX = 96 / 72
THUMB_MAX_ASPECT = 2.0          # a thumbnail page is at most twice as tall as it is wide


@dataclass(frozen=True)
class Box:
    doc: int
    page: int
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w


def page_zoom(width_pt: float, zoom_percent: float, full_size_at_100: bool, min_width_pt: float) -> float:
    """Zoom percent for one page: letter/A4-width pages drop to 100% when the box is ticked."""
    if full_size_at_100 and width_pt >= min_width_pt:
        return 100.0
    return float(zoom_percent)


def page_px(width_pt: float, height_pt: float, zoom_percent: float) -> Tuple[int, int]:
    scale = PT_TO_PX * zoom_percent / 100
    return round(width_pt * scale), round(height_pt * scale)


def thumb_px(width_pt: float, height_pt: float, thumb_h: int) -> Tuple[int, int, float]:
    """(w, h, visible_height_pt): fixed height; very tall pages show only their top part."""
    visible = min(height_pt, THUMB_MAX_ASPECT * width_pt)
    return round(width_pt * thumb_h / visible), thumb_h, visible


def lay_out_row(sizes: List[List[Tuple[int, int]]], view_w: int, margin: int,
                page_gap: int, doc_gap: int) -> Tuple[List[Box], int, int]:
    """Place every page. Returns (boxes, total_w, total_h)."""
    content_w = 2 * margin
    for d, pages in enumerate(sizes):
        if d:
            content_w += doc_gap
        content_w += sum(w for w, _ in pages) + page_gap * max(0, len(pages) - 1)
    offset = max(0, view_w - content_w)
    x = margin + offset
    boxes = []
    for d, pages in enumerate(sizes):
        if d:
            x += doc_gap
        for p, (w, h) in enumerate(pages):
            if p:
                x += page_gap
            boxes.append(Box(d, p, x, margin, w, h))
            x += w
    tallest = max((b.h for b in boxes), default=0)
    return boxes, max(view_w, content_w), tallest + 2 * margin


def doc_span(boxes: List[Box], doc: int) -> Tuple[int, int]:
    """(left, width) covering all of one document's pages."""
    mine = [b for b in boxes if b.doc == doc]
    left = min(b.x for b in mine)
    return left, max(b.right for b in mine) - left


def tray_rects(boxes: List[Box], pad: int) -> List[Tuple[int, int, int, int, int]]:
    """(doc, x, y, w, h) of the tray behind each document showing 2 or more pages."""
    trays = []
    for doc in sorted({b.doc for b in boxes}):
        mine = [b for b in boxes if b.doc == doc]
        if len(mine) < 2:
            continue
        left, width = doc_span(boxes, doc)
        top = min(b.y for b in mine)
        tallest = max(b.y + b.h for b in mine) - top
        trays.append((doc, left - pad, top - pad, width + 2 * pad, tallest + 2 * pad))
    return trays


def restore_scroll(box_x: int, box_w: int, screen_x: int, view_w: int, max_scroll: int) -> int:
    """Scroll value that puts a box's left edge back at screen_x, nudged so a box that fits is fully visible."""
    target = box_x - screen_x
    if box_w <= view_w:
        target = max(box_x + box_w - view_w, min(target, box_x))
    return max(0, min(target, max_scroll))


def scroll_to_show(left: int, width: int, view_left: int, view_w: int, pad: int = 0) -> int:
    """Smallest scroll change that shows [left, left+width] in full; too wide -> show its left edge."""
    left, width = left - pad, width + 2 * pad
    if width >= view_w or left < view_left:
        return left
    if left + width > view_left + view_w:
        return left + width - view_w
    return view_left
