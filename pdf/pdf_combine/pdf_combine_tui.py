# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: numbered settings screen replaces the step-by-step questions; save/page-count errors handled, blank-folder name label; Back no longer saves, page-size names, page-count failure shown as success

"""pdf_combine_tui.py -- the interactive settings screen for pdf_combine.

Opened by `pdf_combine.py` when it is run from a terminal with no folder.
Shows the settings from pdf_combine.yaml as a numbered table. One keypress
edits a setting (1-7), combines (C) or quits (Esc/Q). C saves the settings
and combines; quitting discards unsaved edits.
All user-facing text comes from pdf_combine_String_ID_Translations.yaml.
"""

import copy
import os

import questionary
from prompt_toolkit.key_binding import KeyBindings, merge_key_bindings
from prompt_toolkit.keys import Keys
from rich.console import Console
from rich.markup import escape
from rich.table import Table

import key_reader
import pdf_combine
from page_selection import PageCountMismatch, parse_page_ranges
from translations import load_translations, t

_STRINGS, _FALLBACKS = load_translations(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdf_combine_String_ID_Translations.yaml")
)
_LANG = "eng"
console = Console()

NUMBER_KEYS = {str(n) for n in range(1, 8)}
TABLE_KEYS = NUMBER_KEYS | {"c", "q", "escape"}
AFTER_RUN_KEYS = {"enter", "q", "escape"}


class _Aborted(Exception):
    """The user cancelled a prompt (Esc, Ctrl+C, or questionary returned None)."""


def tr(string_id: str, **fmt) -> str:
    """Look up a UI string in the current language; fill {placeholders} from fmt."""
    text = t(_STRINGS, _FALLBACKS, string_id, _LANG)
    return text.format(**fmt) if fmt else text


def _esc_cancels(question):
    """Make Esc exit a questionary question with None (= cancelled), and fast."""
    bindings = KeyBindings()

    @bindings.add(Keys.Escape, eager=True)
    def _escape(event):
        event.app.exit(result=None)

    app = question.application
    app.key_bindings = merge_key_bindings([app.key_bindings, bindings])
    app.ttimeoutlen = key_reader.ESC_TIMEOUT
    return question


def _ask(question):
    """Run a questionary question; None (Esc or Ctrl+C) means the user aborted."""
    answer = _esc_cancels(question).ask()
    if answer is None:
        raise _Aborted()
    return answer


# ----------------------------- pure helpers ------------------------------

def action_for_key(key: str) -> tuple[str, int | None]:
    """What a key does on the settings screen: (action, setting number or None)."""
    if key in NUMBER_KEYS:
        return ("edit", int(key))
    if key == "c":
        return ("combine", None)
    if key in ("q", "escape"):
        return ("quit", None)
    return ("ignore", None)


def _output_name(settings: dict) -> str:
    of = settings["output_filename"]
    return pdf_combine.output_filename(
        settings["paths"]["input_folder"], of["prefix"], of["middle"], of["suffix"])


def _output_exists(settings: dict) -> bool:
    return os.path.exists(os.path.join(settings["paths"]["input_folder"], _output_name(settings)))


def _size_name(size: str) -> str:
    """A paper size key as people write it: Letter, A4, Legal."""
    return size.upper() if size[0] == "a" and size[1:].isdigit() else size.capitalize()


def _if_exists_label(choice: str) -> str:
    return {
        "ask": tr("menu_if_exists_ask"),
        "overwrite": tr("menu_if_exists_overwrite"),
        "new-name": tr("menu_if_exists_new_name"),
    }[choice]


def _precheck_message(string_id: str) -> str:
    """The text for an ID returned by combine_precheck()."""
    if string_id == "error_folder_missing":
        return tr("error_folder_missing")
    return tr("error_output_name_empty")


def table_rows(settings: dict) -> list[tuple[str, str, str]]:
    """The seven (number, label, value) rows of the settings table (plain text, not markup)."""
    ps = settings["page_selection"]
    pn = settings["page_normalization"]
    if_exists = settings["output_filename"]["if_exists"]
    size = (tr("label_size_resized", size=pn["target_page_size"].upper())
            if pn["normalize"] else tr("label_not_resized"))
    exists_value = _if_exists_label(if_exists)
    # With no folder yet, "the folder's name" is unknown ("." would show as "..pdf").
    blank_folder = not settings["paths"]["input_folder"].strip()
    output_value = (tr("label_none") if blank_folder and settings["output_filename"]["middle"] is None
                    else _output_name(settings))
    if _output_exists(settings):
        exists_value += "   " + tr("label_exists_marker")
    return [
        ("1", tr("label_folder"), settings["paths"]["input_folder"]),
        ("2", tr("label_skip_pages"), ps["skip_pages"] or tr("label_none")),
        ("3", tr("label_expected_pages"),
         tr("label_none") if ps["expected_pages"] is None else str(ps["expected_pages"])),
        ("4", tr("label_page_size"), size),
        ("5", tr("label_output_name"), output_value),
        ("6", tr("label_if_exists"), exists_value),
        ("7", tr("label_sort_order"),
         tr("menu_sort_asc") if settings["sorting"]["sort_ascending"] else tr("menu_sort_desc")),
    ]


def apply_edit(settings: dict, number: int, answer) -> dict:
    """Return a copy of settings with one setting changed (settings is not changed).

    Answer shapes: 1 folder str; 2 skip str; 3 expected str ("" = none); 4 "none"
    or a size key; 5 dict(prefix, middle_choice, middle_text, suffix); 6 one of
    IF_EXISTS_CHOICES; 7 bool (sort ascending).
    """
    out = copy.deepcopy(settings)
    if number == 1:
        out["paths"]["input_folder"] = answer
    elif number == 2:
        out["page_selection"]["skip_pages"] = answer.strip()
    elif number == 3:
        text = str(answer).strip()
        out["page_selection"]["expected_pages"] = int(text) if text else None
    elif number == 4:
        if answer == "none":
            out["page_normalization"]["normalize"] = False
        else:
            out["page_normalization"]["normalize"] = True
            out["page_normalization"]["target_page_size"] = answer
    elif number == 5:
        choice = answer["middle_choice"]
        middle = None if choice == "folder" else (answer["middle_text"] if choice == "custom" else "")
        out["output_filename"].update(prefix=answer["prefix"], middle=middle, suffix=answer["suffix"])
    elif number == 6:
        out["output_filename"]["if_exists"] = answer
    elif number == 7:
        out["sorting"]["sort_ascending"] = bool(answer)
    else:
        raise ValueError(f"no setting number {number}")
    return out


def combine_precheck(settings: dict) -> str | None:
    """A string ID when combining can't start, else None."""
    folder = settings["paths"]["input_folder"].strip()
    if not folder or not os.path.isdir(folder):
        return "error_folder_missing"
    if not _output_name(settings)[:-len(".pdf")].strip():
        return "error_output_name_empty"
    return None


def resolve_if_exists(settings: dict) -> str:
    """"overwrite", "new-name", or "ask" (only when the setting is ask AND the output exists)."""
    choice = settings["output_filename"]["if_exists"]
    if choice == "ask":
        return "ask" if _output_exists(settings) else "overwrite"
    return choice


# ------------------------------ validators -------------------------------

def _validate_skip(text: str):
    try:
        parse_page_ranges(text)
    except ValueError as e:
        return str(e)
    return True


def _validate_expected(text: str):
    text = text.strip()
    if not text:
        return True
    if text.isascii() and text.isdigit() and int(text) >= 1:
        return True
    return tr("error_expected_pages")


def _middle_text(choice: str, text: str, folder: str) -> str:
    """The middle part of the output name for a menu choice (folder / none / custom)."""
    if choice == "folder":
        return os.path.basename(os.path.normpath(folder))
    return text if choice == "custom" else ""


def _validate_output_name(prefix: str, middle: str, suffix: str):
    """True, or an error message when prefix + middle + suffix would be empty (".pdf")."""
    return True if (prefix + middle + suffix).strip() else tr("error_output_name_empty")


def _validate_folder(text: str):
    return True if os.path.isdir(os.path.expanduser(text.strip().strip('"'))) else tr("error_folder_missing")


# ------------------------------- prompts ---------------------------------

def _select(prompt: str, choices: list, default):
    return _ask(questionary.select(prompt, choices=choices, default=default))


def _edit_output_name(settings: dict) -> dict:
    of = settings["output_filename"]
    folder = settings["paths"]["input_folder"]
    folder_name = os.path.basename(os.path.normpath(folder)) if folder.strip() else ""
    current = of["middle"]
    prefix = _ask(questionary.text(tr("prompt_prefix"), default=of["prefix"] or ""))
    choice = _select(tr("prompt_middle"), [
        questionary.Choice(tr("menu_middle_folder", name=folder_name or tr("label_none")), value="folder"),
        questionary.Choice(tr("menu_middle_none"), value="none"),
        questionary.Choice(tr("menu_middle_custom"), value="custom"),
    ], "folder" if current is None else ("none" if current == "" else "custom"))
    text = ""
    if choice == "custom":
        text = _ask(questionary.text(
            tr("prompt_middle_text"), default=current if isinstance(current, str) else ""))
    middle = _middle_text(choice, text, folder)
    suffix = _ask(questionary.text(
        tr("prompt_suffix"), default=of["suffix"] or "",
        validate=lambda s: _validate_output_name(prefix, middle, s)))
    return apply_edit(settings, 5, {"prefix": prefix, "middle_choice": choice,
                                    "middle_text": text, "suffix": suffix})


def _edit(settings: dict, number: int) -> dict:
    """Ask for one setting (current value as the default). Esc/Ctrl+C = unchanged."""
    ps, pn = settings["page_selection"], settings["page_normalization"]
    try:
        if number == 1:
            answer = _ask(questionary.path(
                tr("prompt_folder"), default=settings["paths"]["input_folder"],
                only_directories=True, validate=_validate_folder))
            return apply_edit(settings, 1, os.path.expanduser(answer.strip().strip('"')))
        if number == 2:
            return apply_edit(settings, 2, _ask(questionary.text(
                tr("prompt_skip_pages"), default=ps["skip_pages"] or "", validate=_validate_skip)))
        if number == 3:
            return apply_edit(settings, 3, _ask(questionary.text(
                tr("prompt_expected_pages"),
                default="" if ps["expected_pages"] is None else str(ps["expected_pages"]),
                validate=_validate_expected)))
        if number == 4:
            choices = [questionary.Choice(tr("menu_size_none"), value="none")]
            choices += [questionary.Choice(_size_name(size), value=size) for size in pdf_combine.PAGE_SIZES]
            default = pn["target_page_size"] if pn["normalize"] else "none"
            return apply_edit(settings, 4, _select(tr("prompt_page_size"), choices, default))
        if number == 5:
            return _edit_output_name(settings)
        if number == 6:
            choices = [questionary.Choice(_if_exists_label(c), value=c)
                       for c in pdf_combine.IF_EXISTS_CHOICES]
            return apply_edit(settings, 6, _select(
                tr("prompt_if_exists"), choices, settings["output_filename"]["if_exists"]))
        choices = [questionary.Choice(tr("menu_sort_asc"), value=True),
                   questionary.Choice(tr("menu_sort_desc"), value=False)]
        return apply_edit(settings, 7, _select(
            tr("prompt_sort_order"), choices, bool(settings["sorting"]["sort_ascending"])))
    except (_Aborted, KeyboardInterrupt):
        return settings


def _ask_existing(settings: dict, **kwargs) -> str | None:
    """The output exists: "overwrite", "new-name", or None (back to the table)."""
    folder = settings["paths"]["input_folder"]
    free_name = os.path.basename(pdf_combine.free_output_path(folder, _output_name(settings)))
    try:
        choices = [
            questionary.Choice(tr("menu_overwrite"), value="overwrite"),
            questionary.Choice(tr("menu_save_as", name=free_name), value="new-name"),
            # questionary turns value=None into the title, so Back needs a real sentinel.
            questionary.Choice(tr("menu_back"), value="back"),
        ]
        # Point at Back first, so a stray Enter never overwrites anything.
        answer = _ask(questionary.select(
            tr("prompt_existing", name=_output_name(settings)), choices=choices, default=choices[2], **kwargs))
        return None if answer == "back" else answer
    except (_Aborted, KeyboardInterrupt):
        return None


# ------------------------------- display ---------------------------------

def _settings_table(settings: dict) -> Table:
    """Every value goes through escape(): rich would otherwise treat "[draft]" in a
    filename or path as markup and swallow it."""
    table = Table(show_header=False, box=None, padding=(0, 2))
    for number, label, value in table_rows(settings):
        table.add_row(escape(number), escape(label), escape(value))
    return table


def _draw(settings: dict, error_id: str | None = None) -> None:
    console.clear()
    console.print(tr("label_screen_title"), style="bold", markup=False)
    console.print()
    console.print(_settings_table(settings))
    console.print()
    if error_id:
        console.print(_precheck_message(error_id), style="red", markup=False)
        console.print()
    console.print(tr("hint_table"), markup=False)


def _mismatch_table(mismatches: list[PageCountMismatch]) -> Table:
    table = Table(title=tr("label_mismatch_title"))
    table.add_column(tr("label_col_file"))
    table.add_column(tr("label_col_pages"), justify="right")
    table.add_column(tr("label_col_kept"), justify="right")
    for m in mismatches:
        table.add_row(escape(m.filename), str(m.page_count), str(m.kept_count))
    return table


def _mismatch_question(**kwargs):
    """Continue anyway / Cancel, pointing at Cancel first. kwargs go to questionary (tests)."""
    return questionary.select(
        tr("prompt_mismatch"),
        choices=[
            questionary.Choice(tr("menu_continue_anyway"), value=True),
            questionary.Choice(tr("menu_cancel"), value=False),
        ],
        default=False,
        **kwargs,
    )


def ask_on_mismatch(mismatches: list[PageCountMismatch]) -> bool:
    """Show the PDFs with an unexpected page count; True = continue anyway, False = cancel."""
    console.print(_mismatch_table(mismatches))
    return bool(_ask(_mismatch_question()))


def _page_count(path: str) -> int:
    from pypdf import PdfReader
    return len(PdfReader(path).pages)


# ------------------------------- main flow -------------------------------

def _combine(settings: dict, if_exists: str) -> None:
    """Save the settings, combine, and print the outcome."""
    of, pn, ps = settings["output_filename"], settings["page_normalization"], settings["page_selection"]
    console.print()
    try:
        pdf_combine.save_config(settings)
        output = pdf_combine.combine_pdfs(
            input_folder=settings["paths"]["input_folder"],
            output_prefix=of["prefix"],
            output_suffix=of["suffix"],
            output_middle=of["middle"],
            sort_ascending=settings["sorting"]["sort_ascending"],
            normalize_page_size=pn["normalize"],
            target_page_size=pn["target_page_size"],
            skip_pages=ps["skip_pages"],
            expected_pages=ps["expected_pages"],
            on_mismatch=ask_on_mismatch,
            if_exists=if_exists,
        )
        if output is None:
            console.print(tr("result_cancelled"), markup=False)
        else:
            try:
                done = tr("result_done", path=output, pages=_page_count(output))
            except Exception:  # the file is written; an unreadable page count is not a failure
                done = tr("result_done_no_count", path=output)
            console.print(done, style="green", markup=False)
    except _Aborted:
        console.print(tr("result_cancelled"), markup=False)  # Esc/Ctrl+C at the mismatch question
    except (ValueError, OSError) as e:
        console.print(tr("error_combine_failed", message=str(e)), style="red", markup=False)


def _loop(settings: dict) -> int:
    """The screen loop. Returns 0 when the user quits."""
    error_id = None
    while True:
        _draw(settings, error_id)
        error_id = None
        action, number = action_for_key(key_reader.read_key(TABLE_KEYS))
        if action == "quit":
            return 0
        if action == "edit":
            settings = _edit(settings, number)
        elif action == "combine":
            error_id = combine_precheck(settings)
            if error_id:
                continue
            if_exists = resolve_if_exists(settings)
            if if_exists == "ask":
                if_exists = _ask_existing(settings)
            if if_exists not in ("overwrite", "new-name"):
                continue  # Back (or anything unexpected): no save, no combine
            _combine(settings, if_exists)
            console.print()
            console.print(tr("hint_after_run"), markup=False)
            if key_reader.read_key(AFTER_RUN_KEYS) != "enter":
                return 0


def run_tui() -> int:
    """Run the settings screen. Returns the exit code (0 = quit normally, 1 = error)."""
    global _LANG
    code, pause = 1, True
    try:
        cfg = pdf_combine.load_config()
        _LANG = str(cfg.get("ui", {}).get("language") or "eng")
        code, pause = _loop(cfg), False
    except KeyboardInterrupt:
        code, pause = 0, False
    except pdf_combine.ConfigError as e:
        console.print(tr("error_config", message=str(e)), style="red", markup=False)
    except Exception as e:
        # Print before the Enter pause: from the desktop icon the window closes after it.
        console.print(tr("error_unexpected", message=f"{type(e).__name__}: {e}"),
                      style="red", markup=False)
    finally:
        if pause:
            try:
                input(tr("prompt_press_enter"))
            except (EOFError, KeyboardInterrupt):
                pass
    return code
