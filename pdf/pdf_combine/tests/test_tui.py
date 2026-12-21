# Tests for the pdf_combine TUI's pure parts
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: markup escaping, error display, cancel default, name validation, overwrite row
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import io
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


def _render(renderable):
    from rich.console import Console
    buf = io.StringIO()
    Console(file=buf, width=120, force_terminal=False).print(renderable)
    return buf.getvalue()


def test_bracketed_filename_survives_in_mismatch_table():
    from page_selection import PageCountMismatch
    text = _render(tui._mismatch_table([PageCountMismatch("scan [draft].pdf", 3, 2)]))
    assert "scan [draft].pdf" in text


def test_bracketed_values_survive_in_summary(tmp_path):
    cfg = _cfg()
    cfg["paths"]["input_folder"] = str(tmp_path / "in [x]")
    cfg["output_filename"]["prefix"] = "[a]"
    text = _render(tui._summary_table(cfg))
    assert "in [x]" in text and "[a].pdf" in text


def test_summary_warns_when_output_exists(tmp_path):
    cfg = _cfg()
    cfg["paths"]["input_folder"] = str(tmp_path)
    cfg["output_filename"]["middle"] = "out"
    assert tui.tr("label_replaces_existing") not in _render(tui._summary_table(cfg))
    (tmp_path / "out.pdf").write_bytes(b"x")
    assert tui.tr("label_replaces_existing") in _render(tui._summary_table(cfg))


def test_mismatch_question_defaults_to_cancel():
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from questionary.prompts.common import InquirerControl
    with create_pipe_input() as inp:
        q = tui._mismatch_question(input=inp, output=DummyOutput())
        controls = [c for c in q.application.layout.find_all_controls() if isinstance(c, InquirerControl)]
        assert [c.get_pointed_at().value for c in controls] == [False]


def test_output_name_validation():
    assert tui._validate_output_name("", "", "") == tui.tr("error_output_name_empty")
    assert tui._validate_output_name("a", "", "") is True
    assert tui._validate_output_name("", "x", "") is True


def test_middle_text_resolution():
    assert tui._middle_text("folder", "", "C:/a/Reports") == "Reports"
    assert tui._middle_text("none", "ignored", "C:/a/Reports") == ""
    assert tui._middle_text("custom", "Mid", "C:/a/Reports") == "Mid"


def _run_tui_capturing(monkeypatch, exc):
    from rich.console import Console
    buf = io.StringIO()
    monkeypatch.setattr(tui, "console", Console(file=buf, width=120))
    seen = {}

    def fake_input(prompt=""):
        seen["at_pause"] = buf.getvalue()
        return ""

    def boom(cfg):
        raise exc

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(tui, "_run", boom)
    return tui.run_tui(), seen


def test_unexpected_error_is_printed_before_the_pause(monkeypatch):
    code, seen = _run_tui_capturing(monkeypatch, RuntimeError("kaboom [x]"))
    assert code == 1
    assert "kaboom [x]" in seen["at_pause"]


def test_config_error_is_printed_before_the_pause(monkeypatch):
    import pdf_combine
    code, seen = _run_tui_capturing(monkeypatch, pdf_combine.ConfigError("cannot read C:/cfg.yaml"))
    assert code == 1
    assert "cannot read C:/cfg.yaml" in seen["at_pause"]
