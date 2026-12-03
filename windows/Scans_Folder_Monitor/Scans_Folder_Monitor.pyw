# Scans Folder Monitor
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: toolbar settings saved to the config.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: per-folder totals, keep screen on.
#
# Launch by hand (desktop shortcut runs this with pythonw, so no console). Watches the
# scan folder; each new PDF chimes, speaks its page count and takes over the view.
# If you scan and hear nothing, the scan never arrived. See README.md.

import getpass
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import config  # noqa: E402
from announcer import Announcer  # noqa: E402
from history import DocumentHistory  # noqa: E402
from screen_awake import ScreenAwake  # noqa: E402
from totals import FolderTotals  # noqa: E402
from viewer import MainWindow  # noqa: E402
from watcher import FolderWatcher  # noqa: E402

SERVER_NAME = 'ScansFolderMonitor-' + getpass.getuser()
log = logging.getLogger('scans_folder_monitor')


def setup_logging():
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)-7s %(name)s: %(message)s'))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)

    def excepthook(exc_type, exc, tb):
        log.critical('Unhandled exception', exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)
    sys.excepthook = excepthook


def already_running() -> bool:
    """If another copy is running, ask it to come to the front and return True."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(b'raise')
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main():
    setup_logging()
    log.info('Starting')
    app = QApplication(sys.argv)
    if already_running():
        log.info('Another copy is running; asked it to come forward. Exiting.')
        return 0

    cfg = config.load_config()
    strings, fallbacks = config.strings()
    totals = FolderTotals.load(config.TOTALS_PATH, cfg['watch_folder'])
    history = DocumentHistory.from_folder(cfg['watch_folder'])
    watcher = FolderWatcher(cfg['watch_folder'], cfg)
    announcer = Announcer(config.CHIME_PATH, strings, fallbacks, cfg['voice_rate'])
    win = MainWindow(cfg, history, watcher, announcer, totals, config.TOTALS_PATH, strings, fallbacks,
                     config_path=config.CONFIG_PATH, awake=ScreenAwake())

    server = QLocalServer()
    server.removeServer(SERVER_NAME)

    def on_connection():
        conn = server.nextPendingConnection()
        conn.waitForReadyRead(300)
        if bytes(conn.readAll()).startswith(b'raise'):
            # The ONLY place the window brings itself forward: the user launched it again.
            win.showNormal()
            win.raise_()
            win.activateWindow()
        conn.close()
    server.newConnection.connect(on_connection)
    if not server.listen(SERVER_NAME):
        log.warning('Single-instance server failed: %s', server.errorString())

    win.show()
    watcher.start()
    code = app.exec()
    log.info('Completed (exit %s)', code)
    return code


if __name__ == '__main__':
    sys.exit(main())
