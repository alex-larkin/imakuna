# Scans Folder Monitor: watch the scan folder and report finished arrivals
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: log "not openable" once per file.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: set_folder(), forget_announced().
#
# Two triggers rescan the folder: QFileSystemWatcher (instant) and a backup poll
# timer (OneDrive and change notifications don't always agree). New candidate PDFs
# go into a pending set; a tick timer checks each one with ReadyTracker until it
# opens (Ready(path, pages)) or times out (Ready(path, 0)). Ready files collect into
# a group until group_window_seconds pass with no new ready file (at most
# GROUP_MAX_SECONDS), then group_ready fires once for the whole group.
#
# Files already in the folder at start() (or at first sight, if it was missing at
# launch) are a silent snapshot: history, not arrivals. A folder that goes away and
# comes back is diffed against what was known, so nothing that landed meanwhile is lost. A path is announced at most once
# per session, so OneDrive touching a file again never re-chimes - unless the app itself
# deleted that file (forget_announced), so a re-scan with the same name still chimes.
#
# set_folder() retargets the same watcher (the window keeps its signal connections):
# a switch is a fresh start, with the new folder's files as a silent snapshot.

import logging
import os
import time

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from arrivals import Ready, diff
from history import is_candidate, norm_folder
from pdf_doc import PdfDoc, PdfOpenError
from readiness import ReadyTracker

log = logging.getLogger(__name__)

TICK_MS = 500
GROUP_MAX_SECONDS = 10.0   # a trickle keeps a group open, but never longer than this
_MISSING = object()
_ERROR = object()


class FolderWatcher(QObject):
    group_ready = Signal(list)          # list[Ready], in arrival order
    removed = Signal(str)               # path of a candidate that disappeared
    folder_available = Signal(bool)     # emitted at start() and on every change

    def __init__(self, folder: str, cfg: dict, parent=None):
        super().__init__(parent)
        self.folder = os.path.normpath(folder)
        self._tracker = ReadyTracker(cfg['stable_seconds'], cfg['ready_timeout_seconds'])
        self._known = set()
        self._pending = set()
        self._announced = set()
        self._logged_unopenable = set()  # log the first failed open per file, not every tick
        self._group = []
        self._available = None
        self._seen_once = False          # has the folder ever been read this session?
        self._group_started = 0.0

        self._fs = QFileSystemWatcher(self)
        self._fs.directoryChanged.connect(self._rescan)

        self._poll = QTimer(self)
        self._poll.setInterval(int(cfg['poll_seconds'] * 1000))
        self._poll.timeout.connect(self._rescan)

        self._tick = QTimer(self)
        self._tick.setInterval(TICK_MS)
        self._tick.timeout.connect(self._check_pending)

        self._group_timer = QTimer(self)
        self._group_timer.setSingleShot(True)
        self._group_timer.setInterval(int(cfg['group_window_seconds'] * 1000))
        self._group_timer.timeout.connect(self._flush_group)

    # -- lifecycle -------------------------------------------------------------

    def start(self) -> None:
        self._snapshot()
        self._poll.start()
        self._tick.start()

    def set_folder(self, folder: str) -> None:
        """Watch a different folder. Its existing files are history, not arrivals."""
        if norm_folder(folder) == norm_folder(self.folder):
            return
        self._flush_group()                     # arrivals already collected are still announced
        self._group_timer.stop()
        if self._fs.directories():
            self._fs.removePaths(self._fs.directories())
        for path in self._pending:
            self._tracker.forget(path)          # half-arrived files in the old folder: dropped
        self._known, self._pending = set(), set()
        self._announced, self._logged_unopenable = set(), set()
        self._available = None                  # so folder_available always fires for the new one
        self._seen_once = False
        self.folder = os.path.normpath(folder)
        log.info('Switched to %s', self.folder)
        self._snapshot()

    def forget_announced(self, path: str) -> None:
        """The app deleted this file: a later file with the same name is a new arrival."""
        self._announced.discard(path)

    def _snapshot(self) -> None:
        current = self._scan()
        if current is _ERROR:
            current = _MISSING                  # can't read it yet; the poll keeps trying
        if current is _MISSING:
            self._set_available(False)
        else:
            self._known = current               # silent snapshot: history, not arrivals
            self._seen_once = True
            self._set_available(True)

    def stop(self) -> None:
        for timer in (self._poll, self._tick, self._group_timer):
            timer.stop()
        if self._fs.directories():
            self._fs.removePaths(self._fs.directories())

    # -- internals -------------------------------------------------------------

    def _scan(self):
        """Set of candidate paths; _MISSING if the folder isn't there; _ERROR if it couldn't be read."""
        try:
            with os.scandir(self.folder) as it:
                found = set()
                for de in it:
                    try:
                        if de.is_file() and is_candidate(de.name, de.stat().st_file_attributes):
                            found.add(de.path)
                    except OSError:
                        pass                    # vanished between listing and stat
                return found
        except (FileNotFoundError, NotADirectoryError):
            return _MISSING
        except OSError as e:
            # Access denied, OneDrive restarting, a network hiccup: NOT "folder gone".
            # Keep all state and try again on the next poll.
            log.warning('Could not read %s (%s); will retry', self.folder, e)
            return _ERROR

    def _set_available(self, available: bool) -> None:
        if available == self._available:
            return
        self._available = available
        if available:
            self._fs.addPath(self.folder)
            log.info('Watching %s (%d known PDFs)', self.folder, len(self._known))
        else:
            # _known and _pending are kept, so files that land while the folder is
            # away are diffed and announced when it comes back.
            log.warning('Folder not available: %s', self.folder)
        self.folder_available.emit(available)

    def _rescan(self, *_):
        current = self._scan()
        if current is _ERROR:
            return
        if current is _MISSING:
            self._set_available(False)
            return
        if not self._seen_once:
            # Missing since launch: what's there on first sight is history, not arrivals.
            self._known = current
            self._seen_once = True
            self._set_available(True)
            return
        if not self._available:
            self._set_available(True)
        if self.folder not in self._fs.directories():
            self._fs.addPath(self.folder)       # watcher drops a path that was deleted and recreated
        added, removed = diff(self._known, current)
        self._known = current
        for path in sorted(added):
            if path not in self._announced:
                self._pending.add(path)
                log.info('Seen: %s', os.path.basename(path))
        for path in removed:
            self._pending.discard(path)
            self._tracker.forget(path)
            self._logged_unopenable.discard(path)
            self.removed.emit(path)

    def _check_pending(self):
        now = time.monotonic()
        for path in sorted(self._pending):
            try:
                st = os.stat(path)
            except OSError:
                continue                        # gone; the next rescan reports it removed
            state = self._tracker.observe(path, st.st_size, st.st_file_attributes, now)
            if state == 'try_open':
                try:
                    doc = PdfDoc.open(path)
                except PdfOpenError as e:
                    if path not in self._logged_unopenable:
                        self._logged_unopenable.add(path)
                        log.info('Not openable yet: %s (%s); retrying quietly', os.path.basename(path), e)
                    continue
                pages = doc.page_count
                doc.close()
                self._finish(Ready(path, pages))
            elif state == 'timed_out':
                log.warning('Gave up on %s: never became a readable PDF', os.path.basename(path))
                self._finish(Ready(path, 0))

    def _finish(self, ready: Ready):
        self._pending.discard(ready.path)
        self._tracker.forget(ready.path)
        self._logged_unopenable.discard(ready.path)
        self._announced.add(ready.path)
        self._group.append(ready)
        log.info('Ready: %s (%d pages)', os.path.basename(ready.path), ready.pages)
        # Sliding window: each new ready file extends the group (OneDrive often trickles a
        # backlog in over several seconds), capped so a long stream still gets announced.
        now = time.monotonic()
        if not self._group_timer.isActive():
            self._group_started = now
        if now - self._group_started < GROUP_MAX_SECONDS:
            self._group_timer.start()           # (re)start restarts the countdown

    def _flush_group(self):
        group, self._group = self._group, []
        if group:
            self.group_ready.emit(group)
