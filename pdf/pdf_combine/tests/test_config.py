# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: if_exists config tests; a6 is now the unknown page size; null if_exists

"""Tests for load_config(): coercion of hand-edited values and malformed YAML."""

import pytest

import pdf_combine
from pdf_combine import ConfigError, load_config, render_config


@pytest.fixture
def cfg_file(tmp_path, monkeypatch):
    path = tmp_path / "pdf_combine.yaml"
    monkeypatch.setenv("PDF_COMBINE_CONFIG", str(path))
    return path


def test_integer_skip_pages_becomes_text(cfg_file):
    cfg_file.write_text("page_selection:\n  skip_pages: 1\n", encoding="utf-8")
    assert load_config()["page_selection"]["skip_pages"] == "1"


def test_numeric_prefix_and_suffix_become_text(cfg_file):
    cfg_file.write_text("output_filename:\n  prefix: 01\n  suffix: 2026\n", encoding="utf-8")
    of = load_config()["output_filename"]
    assert (of["prefix"], of["suffix"]) == ("1", "2026")


def test_blank_values_become_empty_text(cfg_file):
    cfg_file.write_text("paths:\n  input_folder:\npage_selection:\n  skip_pages:\noutput_filename:\n  prefix:\n", encoding="utf-8")
    cfg = load_config()
    assert cfg["paths"]["input_folder"] == ""
    assert cfg["page_selection"]["skip_pages"] == ""
    assert cfg["output_filename"]["prefix"] == ""


def test_null_middle_is_kept_meaningful(cfg_file):
    cfg_file.write_text("output_filename:\n  middle: null\n", encoding="utf-8")
    assert load_config()["output_filename"]["middle"] is None


def test_unknown_page_size_falls_back_with_warning(cfg_file, capsys):
    cfg_file.write_text("page_normalization:\n  target_page_size: a6\n", encoding="utf-8")
    assert load_config()["page_normalization"]["target_page_size"] == "a4"
    assert "a6" in capsys.readouterr().err


def test_page_size_case_is_normalized(cfg_file):
    cfg_file.write_text("page_normalization:\n  target_page_size: Letter\n", encoding="utf-8")
    assert load_config()["page_normalization"]["target_page_size"] == "letter"


def test_malformed_yaml_raises_config_error_naming_the_file(cfg_file):
    cfg_file.write_text("paths: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError) as exc:
        load_config()
    assert str(cfg_file) in str(exc.value)


def test_positive_int_rejects_infinity():
    with pytest.raises(ValueError):
        pdf_combine._positive_int(float("inf"))


def test_if_exists_config_backfill_and_fallback(cfg_file, capsys):
    cfg_file.write_text("paths:\n  input_folder: ''\n", encoding="utf-8")
    assert load_config()["output_filename"]["if_exists"] == "ask"
    cfg_file.write_text("output_filename:\n  if_exists: 'Overwrite '\n", encoding="utf-8")
    assert load_config()["output_filename"]["if_exists"] == "overwrite"
    capsys.readouterr()
    cfg_file.write_text("output_filename:\n  if_exists: 'sometimes'\n", encoding="utf-8")
    cfg = load_config()
    assert cfg["output_filename"]["if_exists"] == "ask"
    assert "sometimes" in capsys.readouterr().err
    cfg["output_filename"]["if_exists"] = "new-name"
    cfg_file.write_text(render_config(cfg), encoding="utf-8")
    assert load_config()["output_filename"]["if_exists"] == "new-name"


def test_null_if_exists_becomes_ask_silently(cfg_file, capsys):
    cfg_file.write_text("output_filename:\n  if_exists:\n", encoding="utf-8")
    assert load_config()["output_filename"]["if_exists"] == "ask"
    assert capsys.readouterr().err == ""
