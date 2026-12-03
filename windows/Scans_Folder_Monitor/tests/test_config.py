# Tests for config.py
#   Written by Claude (Claude Opus 5.5) on 30 Nov, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT
#   Updated for 2.0 by Claude (Claude Opus 5.5) on 01 Dec, 2026.
#   Updated for 3.0 by Claude (Claude Opus 5.5) on 02 Dec, 2026: folder list and new settings.

import os

import yaml

import config


def test_v3_defaults(tmp_path):
    cfg = config.load_config(str(tmp_path / 'cfg.yaml'))
    assert cfg['show_all_pages'] is True and cfg['keep_screen_on'] is True
    assert cfg['keep_screen_on_minutes'] == 15
    assert cfg['watch_folders'] == [cfg['watch_folder']]


def test_v2_config_gets_watch_folders(tmp_path):
    p = tmp_path / 'cfg.yaml'
    p.write_text('watch_folder: D:\\Scans\n', encoding='utf-8')
    assert config.load_config(str(p))['watch_folders'] == ['D:\\Scans']
    assert yaml.safe_load(p.read_text(encoding='utf-8'))['watch_folders'] == ['D:\\Scans']   # saved


def test_watch_folder_added_if_absent(tmp_path):
    p = tmp_path / 'cfg.yaml'
    p.write_text('watch_folder: D:\\B\nwatch_folders: [D:\\A]\n', encoding='utf-8')
    assert config.load_config(str(p))['watch_folders'] == ['D:\\A', 'D:\\B']


def test_duplicate_folders_dropped(tmp_path):
    p = tmp_path / 'cfg.yaml'
    p.write_text('watch_folder: D:\\A\nwatch_folders: [D:\\A, d:\\a\\]\n', encoding='utf-8')
    assert config.load_config(str(p))['watch_folders'] == ['D:\\A']


def test_defaults_list_not_shared(tmp_path):
    cfg = config.load_config(str(tmp_path / 'cfg.yaml'))
    cfg['watch_folders'].append('X:\\')
    assert config.DEFAULTS['watch_folders'] == []


def test_add_folder_dedupes():
    cfg = {'watch_folders': ['D:\\A']}
    assert config.add_folder(cfg, 'd:\\a\\') == 'D:\\A'
    assert config.add_folder(cfg, 'D:\\B') == 'D:\\B'
    assert cfg['watch_folders'] == ['D:\\A', 'D:\\B']


def test_creates_defaults_when_missing(tmp_path):
    path = str(tmp_path / 'cfg.yaml')
    cfg = config.load_config(path)
    assert os.path.exists(path)
    assert cfg['burst_limit'] == 5
    assert cfg['group_window_seconds'] == 2.0
    assert cfg['ready_timeout_seconds'] == 60
    assert cfg['watch_folder'] == os.path.join(os.path.expanduser('~'), 'OneDrive', 'Scans')


def test_fills_missing_keys(tmp_path):
    path = tmp_path / 'cfg.yaml'
    path.write_text('burst_limit: 9\n', encoding='utf-8')
    cfg = config.load_config(str(path))
    assert cfg['burst_limit'] == 9
    assert cfg['poll_seconds'] == 3


def test_every_string_id_has_english():
    strings, fallbacks = config.strings()
    assert 'eng' in fallbacks
    for string_id, entry in strings.items():
        assert entry.get('eng'), string_id


def test_v2_defaults(tmp_path):
    cfg = config.load_config(str(tmp_path / 'cfg.yaml'))
    assert cfg['chime_enabled'] is True
    assert cfg['speech_enabled'] is True
    assert cfg['zoom_percent'] == 200
    assert cfg['full_size_at_100'] is True
    assert cfg['full_size_min_width_pt'] == 500
    assert cfg['thumbnail_height'] == 100
    assert cfg['max_documents'] == 30


def test_save_config_round_trip(tmp_path):
    path = str(tmp_path / 'cfg.yaml')
    cfg = config.load_config(path)
    cfg['zoom_percent'] = 150
    config.save_config(cfg, path)
    assert config.load_config(path)['zoom_percent'] == 150


def test_corrupt_config_falls_back_to_defaults_without_overwriting(tmp_path):
    path = tmp_path / 'cfg.yaml'
    path.write_text('zoom_percent: [unclosed\n', encoding='utf-8')
    cfg = config.load_config(str(path))
    assert cfg['zoom_percent'] == 200
    assert path.read_text(encoding='utf-8') == 'zoom_percent: [unclosed\n'   # kept for the user to see


def test_save_config_leaves_no_temp_file(tmp_path):
    path = str(tmp_path / 'cfg.yaml')
    config.save_config(dict(config.DEFAULTS), path)
    assert os.listdir(tmp_path) == ['cfg.yaml']
