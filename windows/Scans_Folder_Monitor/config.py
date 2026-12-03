# Scans Folder Monitor: configuration and strings
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026: toolbar settings, save_config().
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: folder list, page view, screen-on settings.
#
# Loads Scans_Folder_Monitor_config.yaml (created with defaults on first run, and
# back-filled with any keys added in later versions) and the user-facing strings.

import logging
import os
import sys

import yaml

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(TOOL_DIR, 'Scans_Folder_Monitor_config.yaml')
TOTALS_PATH = os.path.join(TOOL_DIR, 'Scans_Folder_Monitor_totals.json')
LOG_PATH = os.path.join(TOOL_DIR, 'Scans_Folder_Monitor.log')
CHIME_PATH = os.path.join(TOOL_DIR, 'assets', 'chime.wav')
STRINGS_PATH = os.path.join(TOOL_DIR, 'Scans_Folder_Monitor_String_ID_Translations.yaml')

from translations import load_translations, t  # noqa: E402  (vendored copy, next to this file)

from history import norm_folder  # noqa: E402

DEFAULTS = {
    'watch_folder': os.path.join(os.path.expanduser('~'), 'OneDrive', 'Scans'),
    'burst_limit': 5,               # more than this many files in one group -> one summary announcement
    'group_window_seconds': 2.0,    # a group stays open this long after its first ready file
    'stable_seconds': 1.0,          # file size must be unchanged this long before trying to open it
    'ready_timeout_seconds': 60,    # give up and announce "could not be opened" after this
    'poll_seconds': 3,              # backup folder poll, in case change notifications are missed
    'voice_rate': 0.0,              # -1.0 (slow) .. 1.0 (fast)
    # 2.0 - the first four are also set from the toolbar, which saves them back here.
    'chime_enabled': True,
    'speech_enabled': True,
    'zoom_percent': 200,            # 100 = the PDF's point size (1 pt = 96/72 logical px)
    'full_size_at_100': True,       # draw letter/A4-width pages at 100% instead of zoom_percent
    'full_size_min_width_pt': 500,  # a page at least this wide counts as letter/A4 (612 / 595 pt)
    'thumbnail_height': 100,        # carousel thumbnail height, logical px
    'max_documents': 30,            # only the newest this many documents are in the strip and carousel
    # 3.0 - watch_folder is the selected one; watch_folders is the dropdown list (filled on load).
    'watch_folders': [],
    'show_all_pages': True,         # False = only page 1 of each PDF, with a page-count badge
    'keep_screen_on': True,         # display stays on while the window is active...
    'keep_screen_on_minutes': 15,   # ...or for this long after the last scan arrived
}

LANG = 'eng'


def add_folder(cfg, path):
    """Add path to cfg['watch_folders'] unless already listed; return the stored spelling. Doesn't save."""
    key = norm_folder(path)
    for existing in cfg['watch_folders']:
        if norm_folder(existing) == key:
            return existing
    cfg['watch_folders'].append(path)
    return path


def _normalize_folders(cfg):
    """De-duplicate watch_folders (first spelling wins) and make sure watch_folder is in it."""
    folders = {'watch_folders': []}
    for p in list(cfg.get('watch_folders') or []) + [cfg['watch_folder']]:
        add_folder(folders, str(p))
    cfg['watch_folders'] = folders['watch_folders']


def load_config(path=CONFIG_PATH):
    """Return the config dict, creating the file with defaults if missing and filling missing keys."""
    data = {}
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f) or {}
        except yaml.YAMLError:
            # A broken file must not stop the app (the safety net). Run on defaults and
            # leave the file as it is, so it can be looked at and fixed.
            logging.getLogger(__name__).exception('Bad settings file %s; using defaults', path)
            cfg = dict(DEFAULTS)
            _normalize_folders(cfg)
            return cfg
    missing = [k for k in DEFAULTS if k not in data]
    cfg = dict(DEFAULTS)
    cfg.update(data)
    before = list(cfg.get('watch_folders') or [])
    _normalize_folders(cfg)                 # always a fresh list: DEFAULTS' list is never shared
    if missing or cfg['watch_folders'] != before:
        save_config(cfg, path)
    return cfg


def save_config(cfg, path=CONFIG_PATH):
    """Write cfg back to the YAML file (the toolbar calls this whenever a setting changes)."""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('# Scans Folder Monitor settings. Edit and restart the app.\n')
        yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)
    os.replace(tmp, path)   # atomic: a crash mid-write can't leave a half file


def strings():
    """Return (strings, fallbacks) from the String_ID_Translations file."""
    return load_translations(STRINGS_PATH)


def text(strs, fallbacks, string_id, **kwargs):
    """Look up string_id in the user's language and fill in {placeholders}."""
    value = t(strs, fallbacks, string_id, LANG)
    return value.format(**kwargs) if kwargs else value
