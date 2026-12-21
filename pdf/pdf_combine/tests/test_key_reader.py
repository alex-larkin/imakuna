# Tests for key_reader (single-keypress reader), driven through a pipe, no terminal
#   Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import pytest
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

import key_reader

NUMBERS = {"1", "2", "3", "c", "q", "escape"}


def _read(keys: str, allowed):
    with create_pipe_input() as inp:
        inp.send_text(keys)
        return key_reader.read_key(allowed, input=inp, output=DummyOutput())


def test_ignores_keys_not_allowed():
    assert _read("x3", NUMBERS) == "3"


def test_letters_are_lower_cased():
    assert _read("C", NUMBERS) == "c"


def test_enter():
    assert _read("\r", {"enter"}) == "enter"


def test_enter_ignored_when_not_allowed():
    assert _read("\rq", NUMBERS) == "q"


def test_lone_escape():
    assert _read("\x1b", NUMBERS) == "escape"


def test_ctrl_c_raises():
    with pytest.raises(KeyboardInterrupt):
        _read("\x03", NUMBERS)
