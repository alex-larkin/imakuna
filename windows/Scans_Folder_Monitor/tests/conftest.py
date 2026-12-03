# Test setup for Scans Folder Monitor
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: test windows are offscreen.
#
# Puts the tool folder (and tests/, for make_fixtures) on sys.path so tests can
# `import history`, `import config`, etc.
#
# Test windows render offscreen, so a test run never flashes windows over whatever
# the user is doing. To watch them, set QT_QPA_PLATFORM=windows before running pytest.

import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')   # must happen before QApplication exists

TOOL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (TOOL_DIR, TESTS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
