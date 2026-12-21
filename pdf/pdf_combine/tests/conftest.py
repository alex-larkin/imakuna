# Test setup for pdf_combine
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: point PDF_COMBINE_CONFIG at a temp file
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#
# Puts the tool folder on sys.path so tests can `import page_selection`, etc.
# Also points PDF_COMBINE_CONFIG at a fresh temp file BEFORE pdf_combine is
# imported, so tests never read or create the real pdf_combine.yaml.

import os
import sys
import tempfile

TOOL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if TOOL_DIR not in sys.path:
    sys.path.insert(0, TOOL_DIR)

os.environ["PDF_COMBINE_CONFIG"] = os.path.join(tempfile.mkdtemp(), "pdf_combine.yaml")
