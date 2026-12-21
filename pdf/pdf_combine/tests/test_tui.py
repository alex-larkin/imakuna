# Tests for the pdf_combine TUI's pure parts
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import os
import re

import yaml

import pdf_combine_tui as tui

TOOL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _cfg():
    return {
        "paths": {"input_folder": ""},
        "output_filename": {"prefix": "", "middle": "", "suffix": ""},
        "sorting": {"sort_ascending": True},
        "page_normalization": {"normalize": True, "target_page_size": "a4"},
        "page_selection": {"skip_pages": "", "expected_pages": None},
        "ui": {"language": "eng"},
    }


def _answers(**over):
    a = {
        "folder": "C:/some/folder", "skip_pages": "1, 3-5", "expected_pages": "",
        "normalize": True, "page_size": "letter",
        "middle_choice": "none", "middle_text": "",
        "prefix": "p_", "suffix": "_s",
    }
    a.update(over)
    return a


def test_sets_skip_pages_and_other_fields():
    out = tui.settings_from_answers(_cfg(), _answers())
    assert out["page_selection"]["skip_pages"] == "1, 3-5"
    assert out["paths"]["input_folder"] == "C:/some/folder"
    assert out["page_normalization"] == {"normalize": True, "target_page_size": "letter"}
    assert out["output_filename"] == {"prefix": "p_", "middle": "", "suffix": "_s"}


def test_does_not_mutate_input_and_keeps_other_keys():
    cfg = _cfg()
    out = tui.settings_from_answers(cfg, _answers())
    assert cfg["page_selection"]["skip_pages"] == ""
    assert out["sorting"] == {"sort_ascending": True}
    assert out["ui"] == {"language": "eng"}


def test_expected_pages_blank_is_none_and_number_is_int():
    assert tui.settings_from_answers(_cfg(), _answers(expected_pages=""))["page_selection"]["expected_pages"] is None
    assert tui.settings_from_answers(_cfg(), _answers(expected_pages="  "))["page_selection"]["expected_pages"] is None
    assert tui.settings_from_answers(_cfg(), _answers(expected_pages="4"))["page_selection"]["expected_pages"] == 4


def test_middle_choices():
    assert tui.settings_from_answers(_cfg(), _answers(middle_choice="folder"))["output_filename"]["middle"] is None
    assert tui.settings_from_answers(_cfg(), _answers(middle_choice="none"))["output_filename"]["middle"] == ""
    out = tui.settings_from_answers(_cfg(), _answers(middle_choice="custom", middle_text="Report"))
    assert out["output_filename"]["middle"] == "Report"


def test_not_normalizing_keeps_previous_page_size():
    out = tui.settings_from_answers(_cfg(), _answers(normalize=False, page_size=None))
    assert out["page_normalization"] == {"normalize": False, "target_page_size": "a4"}


def test_every_string_id_used_exists():
    with open(os.path.join(TOOL_DIR, "pdf_combine_tui.py"), encoding="utf-8") as f:
        source = f.read()
    ids = set(re.findall(r"""\btr\(\s*["']([a-z_0-9]+)["']""", source))
    assert ids, "found no tr('...') calls"
    with open(os.path.join(TOOL_DIR, "pdf_combine_String_ID_Translations.yaml"), encoding="utf-8") as f:
        strings = yaml.safe_load(f)["strings"]
    missing = sorted(i for i in ids if i not in strings or "eng" not in strings[i])
    assert not missing, f"string IDs missing from the translations file: {missing}"
