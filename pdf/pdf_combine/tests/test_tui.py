# Tests for the pdf_combine settings screen (pure parts, and the loop with a fake key reader)
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: rewritten for the numbered settings screen; stricter loop tests, error handling; final-review fixes (Back, bool select, page-count failure, labels)
#   Updated by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin: "end" in skip pages
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import io
import os
import re

import pytest
import yaml
from rich.console import Console

import key_reader
import pdf_combine
import pdf_combine_tui as tui

TOOL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _cfg(folder=""):
    return {
        "paths": {"input_folder": folder},
        "output_filename": {"prefix": "", "middle": "out", "suffix": "", "if_exists": "ask"},
        "sorting": {"sort_ascending": True},
        "page_normalization": {"normalize": True, "target_page_size": "a4"},
        "page_selection": {"skip_pages": "", "expected_pages": None},
        "ui": {"language": "eng"},
    }


# ------------------------------ pure functions ------------------------------

def test_action_for_key():
    assert tui.action_for_key("3") == ("edit", 3)
    assert tui.action_for_key("7") == ("edit", 7)
    assert tui.action_for_key("8") == ("ignore", None)
    assert tui.action_for_key("c") == ("combine", None)
    assert tui.action_for_key("q") == ("quit", None)
    assert tui.action_for_key("escape") == ("quit", None)
    assert tui.action_for_key("x") == ("ignore", None)


def test_validate_skip_accepts_end():
    assert tui._validate_skip("2-end") is True
    assert isinstance(tui._validate_skip("end-2"), str)


def test_apply_edit_each_setting():
    cfg = _cfg("C:/some/folder")
    before = copy_of(cfg)
    assert tui.apply_edit(cfg, 1, "C:/other")["paths"]["input_folder"] == "C:/other"
    assert tui.apply_edit(cfg, 2, " 1, 3-5 ")["page_selection"]["skip_pages"] == "1, 3-5"
    assert tui.apply_edit(cfg, 3, "")["page_selection"]["expected_pages"] is None
    assert tui.apply_edit(cfg, 3, "4")["page_selection"]["expected_pages"] == 4
    off = tui.apply_edit(cfg, 4, "none")["page_normalization"]
    assert off == {"normalize": False, "target_page_size": "a4"}
    on = tui.apply_edit(tui.apply_edit(cfg, 4, "none"), 4, "a5")["page_normalization"]
    assert on == {"normalize": True, "target_page_size": "a5"}
    of = tui.apply_edit(cfg, 5, {"prefix": "p_", "middle_choice": "folder", "middle_text": "x", "suffix": "_s"})
    assert of["output_filename"] == {"prefix": "p_", "middle": None, "suffix": "_s", "if_exists": "ask"}
    of = tui.apply_edit(cfg, 5, {"prefix": "", "middle_choice": "none", "middle_text": "x", "suffix": ""})
    assert of["output_filename"]["middle"] == ""
    of = tui.apply_edit(cfg, 5, {"prefix": "", "middle_choice": "custom", "middle_text": "Mid", "suffix": ""})
    assert of["output_filename"]["middle"] == "Mid"
    assert tui.apply_edit(cfg, 6, "new-name")["output_filename"]["if_exists"] == "new-name"
    assert tui.apply_edit(cfg, 7, False)["sorting"]["sort_ascending"] is False
    assert cfg == before, "apply_edit must not change its input"


def copy_of(cfg):
    import copy
    return copy.deepcopy(cfg)


def test_table_rows_marks_existing_output(tmp_path):
    cfg = _cfg(str(tmp_path))
    rows = tui.table_rows(cfg)
    assert [r[0] for r in rows] == ["1", "2", "3", "4", "5", "6", "7"]
    assert rows[4][2] == "out.pdf"
    assert rows[3][2].startswith("A4")
    assert tui.tr("label_exists_marker") not in rows[5][2]
    (tmp_path / "out.pdf").write_bytes(b"x")
    assert tui.tr("label_exists_marker") in tui.table_rows(cfg)[5][2]
    cfg["page_normalization"]["normalize"] = False
    assert tui.table_rows(cfg)[3][2] == tui.tr("label_not_resized")


def test_combine_precheck(tmp_path):
    assert tui.combine_precheck(_cfg("")) == "error_folder_missing"
    assert tui.combine_precheck(_cfg(str(tmp_path / "missing"))) == "error_folder_missing"
    empty = _cfg(str(tmp_path))
    empty["output_filename"]["middle"] = ""
    assert tui.combine_precheck(empty) == "error_output_name_empty"
    assert tui.combine_precheck(_cfg(str(tmp_path))) is None


def test_resolve_if_exists(tmp_path):
    cfg = _cfg(str(tmp_path))
    assert tui.resolve_if_exists(cfg) == "overwrite"
    (tmp_path / "out.pdf").write_bytes(b"x")
    assert tui.resolve_if_exists(cfg) == "ask"
    for choice in ("overwrite", "new-name"):
        cfg["output_filename"]["if_exists"] = choice
        assert tui.resolve_if_exists(cfg) == choice


def test_output_name_validation():
    assert tui._validate_output_name("", "", "") == tui.tr("error_output_name_empty")
    assert tui._validate_output_name("a", "", "") is True
    assert tui._validate_output_name("", "x", "") is True


def test_middle_text_resolution():
    assert tui._middle_text("folder", "", "C:/a/Reports") == "Reports"
    assert tui._middle_text("none", "ignored", "C:/a/Reports") == ""
    assert tui._middle_text("custom", "Mid", "C:/a/Reports") == "Mid"


# ------------------------------ strings ------------------------------

_ID_LITERAL = re.compile(r"""["']((?:prompt|menu|label|error|result|hint|confirm)_[a-z0-9_]+)["']""")


def _source():
    with open(os.path.join(TOOL_DIR, "pdf_combine_tui.py"), encoding="utf-8") as f:
        return f.read()


def _strings():
    with open(os.path.join(TOOL_DIR, "pdf_combine_String_ID_Translations.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)["strings"]


def test_every_string_id_used_exists():
    ids = set(_ID_LITERAL.findall(_source()))
    assert ids, "found no string IDs"
    strings = _strings()
    missing = sorted(i for i in ids if i not in strings or "eng" not in strings[i])
    assert not missing, f"string IDs missing from the translations file: {missing}"


def test_no_unused_string_ids():
    used = set(_ID_LITERAL.findall(_source()))
    unused = sorted(set(_strings()) - used)
    assert not unused, f"string IDs in the translations file that the TUI never uses: {unused}"


def test_tr_calls_use_literal_ids():
    bad = re.findall(r"(?<!def )\btr\(\s*(?![\"'])", _source())
    assert not bad, "tr() must be called with a literal string ID"


# ------------------------------ display ------------------------------

def _render(renderable):
    buf = io.StringIO()
    Console(file=buf, width=120, force_terminal=False).print(renderable)
    return buf.getvalue()


def test_bracketed_filename_survives_in_mismatch_table():
    from page_selection import PageCountMismatch
    text = _render(tui._mismatch_table([PageCountMismatch("scan [draft].pdf", 3, 2)]))
    assert "scan [draft].pdf" in text


def test_bracketed_values_survive_in_settings_table(tmp_path):
    cfg = _cfg("in [x]")
    cfg["output_filename"]["prefix"] = "[a]"
    text = _render(tui._settings_table(cfg))
    assert "in [x]" in text and "[a]out.pdf" in text


def test_mismatch_question_defaults_to_cancel():
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from questionary.prompts.common import InquirerControl
    with create_pipe_input() as inp:
        q = tui._mismatch_question(input=inp, output=DummyOutput())
        controls = [c for c in q.application.layout.find_all_controls() if isinstance(c, InquirerControl)]
        assert [c.get_pointed_at().value for c in controls] == [False]


def test_escape_cancels_a_question():
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    with create_pipe_input() as inp:
        q = tui._esc_cancels(tui._mismatch_question(input=inp, output=DummyOutput()))
        inp.send_text("\x1b")
        assert q.unsafe_ask() is None


# ------------------------------ the loop ------------------------------

@pytest.fixture
def screen(tmp_path, monkeypatch):
    """A saved config pointing at a real folder, a captured console, and a fake key reader."""
    folder = tmp_path / "scans"
    folder.mkdir()
    monkeypatch.setenv("PDF_COMBINE_CONFIG", str(tmp_path / "pdf_combine.yaml"))
    cfg = pdf_combine.load_config()
    cfg["paths"]["input_folder"] = str(folder)
    cfg["output_filename"]["middle"] = "out"
    pdf_combine.save_config(cfg)

    class Screen:
        pass

    s = Screen()
    s.folder = folder
    s.yaml_path = tmp_path / "pdf_combine.yaml"
    s.yaml_before = s.yaml_path.read_bytes()
    s.out = io.StringIO()
    s.calls = []
    s.keys = []
    monkeypatch.setattr(tui, "console", Console(file=s.out, width=120))

    def fake_read_key(allowed, **kwargs):
        assert allowed in (tui.TABLE_KEYS, tui.AFTER_RUN_KEYS), f"unexpected allowed set {allowed}"
        key = s.keys.pop(0)
        if key == "ctrl-c":
            raise KeyboardInterrupt
        assert key in allowed, f"scripted key {key!r} is not allowed here ({sorted(allowed)})"
        return key

    def fake_combine(**kwargs):
        s.calls.append(kwargs)
        return str(folder / "out.pdf")

    monkeypatch.setattr(key_reader, "read_key", fake_read_key)
    monkeypatch.setattr(pdf_combine, "combine_pdfs", fake_combine)
    monkeypatch.setattr(tui, "_page_count", lambda path: 7)
    monkeypatch.setattr(tui, "_edit", lambda settings, number: tui.apply_edit(settings, 3, "4"))
    return s


def test_quit_discards_unsaved_edits(screen):
    screen.keys = ["3", "escape"]
    assert tui.run_tui() == 0
    assert not screen.keys
    assert screen.yaml_path.read_bytes() == screen.yaml_before
    assert not screen.calls


def test_combine_saves_then_runs_and_enter_returns(screen):
    screen.keys = ["3", "c", "enter", "q"]
    assert tui.run_tui() == 0
    assert not screen.keys
    saved = yaml.safe_load(screen.yaml_path.read_text(encoding="utf-8"))
    assert saved["page_selection"]["expected_pages"] == 4
    assert len(screen.calls) == 1
    assert screen.calls[0]["expected_pages"] == 4
    assert screen.calls[0]["if_exists"] == "overwrite"  # ask + no existing file
    assert "Saved" in screen.out.getvalue()


def test_ask_back_returns_without_saving(screen, monkeypatch):
    (screen.folder / "out.pdf").write_bytes(b"x")
    monkeypatch.setattr(tui, "_ask_existing", lambda settings: None)
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    assert not screen.keys
    assert not screen.calls
    assert screen.yaml_path.read_bytes() == screen.yaml_before


def test_ask_new_name_passes_new_name(screen, monkeypatch):
    (screen.folder / "out.pdf").write_bytes(b"x")
    monkeypatch.setattr(tui, "_ask_existing", lambda settings: "new-name")
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    assert not screen.keys
    assert screen.calls[0]["if_exists"] == "new-name"


def test_precheck_error_stays_on_screen_and_saves_nothing(screen):
    cfg = pdf_combine.load_config()
    cfg["paths"]["input_folder"] = ""
    pdf_combine.save_config(cfg)
    before = screen.yaml_path.read_bytes()
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    assert not screen.keys
    assert not screen.calls
    assert tui.tr("error_folder_missing") in screen.out.getvalue()
    assert screen.yaml_path.read_bytes() == before


def test_ctrl_c_at_table_returns_0(screen):
    screen.keys = ["ctrl-c"]
    assert tui.run_tui() == 0
    assert not screen.keys


def test_escape_after_run_quits(screen):
    screen.keys = ["c", "escape"]
    assert tui.run_tui() == 0
    assert not screen.keys
    assert len(screen.calls) == 1


def test_ctrl_c_after_run_quits(screen):
    screen.keys = ["c", "ctrl-c"]
    assert tui.run_tui() == 0
    assert len(screen.calls) == 1
    assert not screen.keys


def test_cancelled_mismatch_shows_cancelled_and_continues(screen, monkeypatch):
    def cancelled(**kwargs):
        raise tui._Aborted()

    monkeypatch.setattr(pdf_combine, "combine_pdfs", cancelled)
    screen.keys = ["c", "enter", "q"]
    assert tui.run_tui() == 0
    assert tui.tr("result_cancelled") in screen.out.getvalue()
    assert not screen.keys


def test_save_error_is_shown_and_returns_to_after_run_prompt(screen, monkeypatch):
    def cannot_save(cfg):
        raise PermissionError("read-only file")

    monkeypatch.setattr(pdf_combine, "save_config", cannot_save)
    screen.keys = ["c", "enter", "q"]
    assert tui.run_tui() == 0
    assert "read-only file" in screen.out.getvalue()
    assert not screen.calls
    assert not screen.keys


def test_page_count_oserror_still_shows_saved_and_returns_to_after_run_prompt(screen, monkeypatch):
    def cannot_read(path):
        raise OSError("cannot read output")

    monkeypatch.setattr(tui, "_page_count", cannot_read)
    screen.keys = ["c", "enter", "q"]
    assert tui.run_tui() == 0
    text = screen.out.getvalue()
    assert "Saved" in text and "out.pdf" in text and "cannot read output" not in text
    assert not screen.keys


def test_blank_folder_with_folder_name_middle_shows_none_label():
    cfg = _cfg("")
    cfg["output_filename"]["middle"] = None
    assert tui.table_rows(cfg)[4][2] == tui.tr("label_none")


# ------------------------------ error pause ------------------------------

def _run_tui_capturing(monkeypatch, exc):
    buf = io.StringIO()
    monkeypatch.setattr(tui, "console", Console(file=buf, width=120))
    seen = {}

    def fake_input(prompt=""):
        seen["at_pause"] = buf.getvalue()
        return ""

    def boom(settings):
        raise exc

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr(tui, "_loop", boom)
    return tui.run_tui(), seen


def test_unexpected_error_is_printed_before_the_pause(monkeypatch):
    code, seen = _run_tui_capturing(monkeypatch, RuntimeError("kaboom [x]"))
    assert code == 1
    assert "kaboom [x]" in seen["at_pause"]


def test_config_error_is_printed_before_the_pause(monkeypatch):
    code, seen = _run_tui_capturing(monkeypatch, pdf_combine.ConfigError("cannot read C:/cfg.yaml"))
    assert code == 1
    assert "cannot read C:/cfg.yaml" in seen["at_pause"]


# ------------------- final-review fixes: pipe-driven questions -------------------

def _run_question(question_factory, keys):
    """Build a question on a pipe input, send keys, return its answer."""
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    with create_pipe_input() as inp:
        inp.send_text(keys)
        return question_factory(inp, DummyOutput())


def _existing_settings(tmp_path):
    (tmp_path / "out.pdf").write_bytes(b"x")
    return _cfg(str(tmp_path))


def test_ask_existing_enter_on_default_is_back(tmp_path):
    settings = _existing_settings(tmp_path)
    answer = _run_question(
        lambda inp, out: tui._ask_existing(settings, input=inp, output=out), "\r")
    assert answer is None


def test_ask_existing_other_choices(tmp_path):
    settings = _existing_settings(tmp_path)
    up2 = "\x1b[A\x1b[A\r"   # Back -> new name -> overwrite
    up1 = "\x1b[A\r"
    assert _run_question(lambda i, o: tui._ask_existing(settings, input=i, output=o), up2) == "overwrite"
    assert _run_question(lambda i, o: tui._ask_existing(settings, input=i, output=o), up1) == "new-name"


def test_select_returns_real_bool_for_sort_order():
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    import questionary
    choices = [questionary.Choice("A-Z", value=True), questionary.Choice("Z-A", value=False)]
    with create_pipe_input() as inp:
        q = questionary.select("sort", choices=choices, default=True, input=inp, output=DummyOutput())
        inp.send_text("\x1b[B\r")
        assert tui._ask(q) is False
    with create_pipe_input() as inp:
        q = questionary.select("sort", choices=choices, default=False, input=inp, output=DummyOutput())
        inp.send_text("\r")
        assert tui._ask(q) is False  # default pointed at the current value (Z-A)


def test_sort_edit_default_is_current_value(monkeypatch):
    seen = {}
    monkeypatch.setattr(tui, "_select", lambda prompt, choices, default: seen.update(default=default) or False)
    settings = _cfg("")
    settings["sorting"]["sort_ascending"] = False
    out = tui._edit(settings, 7)
    assert seen["default"] is False
    assert out["sorting"]["sort_ascending"] is False


def test_back_in_the_loop_does_not_save_or_combine(screen, monkeypatch):
    """The real _ask_existing (Back = None through questionary), not a stub."""
    (screen.folder / "out.pdf").write_bytes(b"x")
    # Fake questionary: "choose" the Back choice and hand back its value as questionary stores it.
    monkeypatch.setattr(tui.questionary, "select", lambda prompt, choices, **kw: choices)
    monkeypatch.setattr(tui, "_ask", lambda choices: [c for c in choices if c.title == "Back"][0].value)
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    assert screen.yaml_path.read_bytes() == screen.yaml_before
    assert not screen.calls


def test_loop_guards_against_unknown_if_exists(screen, monkeypatch):
    (screen.folder / "out.pdf").write_bytes(b"x")
    monkeypatch.setattr(tui, "_ask_existing", lambda settings: "Back")
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    assert screen.yaml_path.read_bytes() == screen.yaml_before
    assert not screen.calls


def test_page_count_failure_is_still_a_success(screen, monkeypatch):
    def boom(path):
        raise ValueError("bad pdf")
    monkeypatch.setattr(tui, "_page_count", boom)
    screen.keys = ["c", "q"]
    assert tui.run_tui() == 0
    text = screen.out.getvalue()
    assert "out.pdf" in text
    assert "Saved" in text and "Error" not in text and "Unexpected" not in text


def test_page_size_labels_are_title_case():
    seen = {}
    import copy
    def fake_select(prompt, choices, default):
        seen["titles"] = [c.title for c in choices]
        return "none"
    orig = tui._select
    tui._select = fake_select
    try:
        tui._edit(_cfg(""), 4)
    finally:
        tui._select = orig
    assert seen["titles"] == ["Don't resize", "Letter", "A4", "A5", "Legal", "A3"]


def test_output_name_blank_folder_label_is_not_a_dot(monkeypatch):
    seen = {}
    def fake_select(prompt, choices, default):
        seen["titles"] = [c.title for c in choices]
        return "none"
    monkeypatch.setattr(tui, "_select", fake_select)
    monkeypatch.setattr(tui.questionary, "text", lambda *a, **k: k.get("default", ""))
    monkeypatch.setattr(tui, "_ask", lambda x: x)
    settings = _cfg("")
    settings["output_filename"]["middle"] = None
    tui._edit(settings, 5)
    assert "(.)" not in seen["titles"][0]
    assert "(none)" in seen["titles"][0]
