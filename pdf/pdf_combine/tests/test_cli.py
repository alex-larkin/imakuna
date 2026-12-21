# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: --allow-mismatch warnings, bad YAML, --if-exists; option overrides YAML

"""Tests for the pdf_combine command line: options, config fallback, exit codes."""

import os
import subprocess
import sys

import pytest
from pypdf import PdfReader, PdfWriter

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "pdf_combine.py")


def make_pdf(path, pages):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    with open(path, "wb") as f:
        writer.write(f)


def write_config(tmp_path, folder="", expected=None):
    """A tmp YAML config; output is named out.pdf."""
    cfg = tmp_path / "cfg" / "pdf_combine.yaml"
    cfg.parent.mkdir(exist_ok=True)
    cfg.write_text(
        f'paths:\n  input_folder: "{folder}"\n'
        'output_filename:\n  prefix: ""\n  middle: "out"\n  suffix: ""\n'
        f"page_selection:\n  expected_pages: {expected if expected is not None else 'null'}\n",
        encoding="utf-8",
    )
    return cfg


def run(tmp_path, *args, cfg=None, timeout=30):
    cfg = cfg or write_config(tmp_path)
    return subprocess.run(
        [sys.executable, SCRIPT, *args],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout,
        env={**os.environ, "PDF_COMBINE_CONFIG": str(cfg)},
    )


@pytest.fixture
def pdfs(tmp_path):
    folder = tmp_path / "pdfs"
    folder.mkdir()
    make_pdf(folder / "a.pdf", 3)
    make_pdf(folder / "b.pdf", 3)
    return folder


def test_cli_combines_with_skip(tmp_path, pdfs):
    r = run(tmp_path, str(pdfs), "--skip-pages", "1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(PdfReader(str(pdfs / "out.pdf")).pages) == 4


def test_cli_uses_yaml_folder_when_none_given(tmp_path, pdfs):
    r = run(tmp_path, cfg=write_config(tmp_path, folder=str(pdfs).replace("\\", "/")))
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(PdfReader(str(pdfs / "out.pdf")).pages) == 6


def test_cli_mismatch_without_allow_exits_3(tmp_path, pdfs):
    make_pdf(pdfs / "short.pdf", 2)
    r = run(tmp_path, str(pdfs), "--expected-pages", "3", "--skip-pages", "1")
    assert r.returncode == 3
    assert "short.pdf: 2 pages (1 kept)" in r.stdout
    assert not (pdfs / "out.pdf").exists()


def test_cli_allow_mismatch_exits_0(tmp_path, pdfs):
    make_pdf(pdfs / "short.pdf", 2)
    r = run(tmp_path, str(pdfs), "--expected-pages", "3", "--allow-mismatch")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (pdfs / "out.pdf").exists()


def test_cli_expected_pages_from_yaml(tmp_path, pdfs):
    make_pdf(pdfs / "short.pdf", 2)
    r = run(tmp_path, str(pdfs), cfg=write_config(tmp_path, expected=3))
    assert r.returncode == 3


def test_cli_bad_yaml_expected_pages_exits_1(tmp_path, pdfs):
    r = run(tmp_path, str(pdfs), cfg=write_config(tmp_path, expected="banana"))
    assert r.returncode == 1
    assert "expected_pages" in r.stdout + r.stderr


def test_cli_numeric_string_yaml_expected_pages_accepted(tmp_path, pdfs):
    r = run(tmp_path, str(pdfs), cfg=write_config(tmp_path, expected='"3"'))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (pdfs / "out.pdf").exists()


def test_cli_bad_expected_pages_option_exits_2(tmp_path, pdfs):
    assert run(tmp_path, str(pdfs), "--expected-pages", "0").returncode == 2


def test_cli_bad_skip_list_exits_1(tmp_path, pdfs):
    r = run(tmp_path, str(pdfs), "--skip-pages", "5-3")
    assert r.returncode == 1
    assert "5-3" in r.stdout + r.stderr


def test_cli_bad_folder_exits_1(tmp_path):
    r = run(tmp_path, str(tmp_path / "nope"))
    assert r.returncode == 1


def test_cli_no_tty_never_prompts(tmp_path):
    r = run(tmp_path, timeout=10)
    assert r.returncode == 2
    assert "input_folder" in r.stdout + r.stderr


def test_cli_allow_mismatch_prints_the_mismatches_as_warnings(tmp_path, pdfs):
    make_pdf(pdfs / "short.pdf", 2)
    r = run(tmp_path, str(pdfs), "--expected-pages", "3", "--allow-mismatch")
    assert r.returncode == 0
    assert "short.pdf: 2 pages (2 kept)" in r.stdout + r.stderr
    assert "Warning" in r.stdout + r.stderr


def test_cli_malformed_yaml_exits_1_with_message(tmp_path, pdfs):
    cfg = tmp_path / "bad.yaml"
    cfg.write_text("paths: [unclosed\n", encoding="utf-8")
    r = run(tmp_path, str(pdfs), cfg=cfg)
    assert r.returncode == 1
    assert "bad.yaml" in r.stdout + r.stderr
    assert "Traceback" not in r.stderr


def test_cli_existing_output_default_makes_new_name(tmp_path, pdfs):
    assert run(tmp_path, str(pdfs)).returncode == 0
    first = (pdfs / "out.pdf").read_bytes()
    assert run(tmp_path, str(pdfs)).returncode == 0
    assert (pdfs / "out.pdf").read_bytes() == first
    assert (pdfs / "out (2).pdf").exists()


def test_cli_if_exists_overwrite(tmp_path, pdfs):
    for _ in range(2):
        assert run(tmp_path, str(pdfs), "--if-exists", "overwrite").returncode == 0
    assert (pdfs / "out.pdf").exists()
    assert not (pdfs / "out (2).pdf").exists()


def test_cli_if_exists_from_yaml(tmp_path, pdfs):
    cfg = write_config(tmp_path)
    cfg.write_text(cfg.read_text(encoding="utf-8").replace(
        'suffix: ""\n', 'suffix: ""\n  if_exists: \'overwrite\'\n'), encoding="utf-8")
    for _ in range(2):
        assert run(tmp_path, str(pdfs), cfg=cfg).returncode == 0
    assert not (pdfs / "out (2).pdf").exists()


def test_cli_if_exists_rejects_ask(tmp_path, pdfs):
    assert run(tmp_path, str(pdfs), "--if-exists", "ask").returncode == 2


def test_cli_if_exists_option_overrides_yaml(tmp_path, pdfs):
    cfg = write_config(tmp_path)
    cfg.write_text(cfg.read_text(encoding="utf-8").replace(
        'suffix: ""\n', 'suffix: ""\n  if_exists: \'overwrite\'\n'), encoding="utf-8")
    for _ in range(2):
        assert run(tmp_path, str(pdfs), "--if-exists", "new-name", cfg=cfg).returncode == 0
    assert (pdfs / "out (2).pdf").exists()
