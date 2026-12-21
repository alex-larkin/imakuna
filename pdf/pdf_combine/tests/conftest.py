# Test setup for pdf_combine
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Puts the tool folder on sys.path so tests can `import page_selection`, etc.

import os
import sys

TOOL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if TOOL_DIR not in sys.path:
    sys.path.insert(0, TOOL_DIR)
