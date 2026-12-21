# Written by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin
# Copyright © 2026 SIL Global
# SPDX-License-Identifier: MIT
# Updated by Claude (Claude Sonnet 5.5) on 21 Dec, 2026, for Alex Larkin: show errors before the pause, escape markup in tables, overwrite row, non-empty output name

"""pdf_combine_tui.py -- the interactive screen for pdf_combine.

Opened by `pdf_combine.py` when it is run from a terminal with no folder.
Asks for each setting (defaults = the values last saved in pdf_combine.yaml),
shows a summary, saves the answers as the new defaults, then combines.
All user-facing text comes from pdf_combine_String_ID_Translations.yaml.
"""

import copy
import os

import questionary
from rich.console import Console
from rich.markup import escape
from rich.table import Table

import pdf_combine
from page_selection import PageCountMismatch, parse_page_ranges
from translations import load_translations, t

_STRINGS, _FALLBACKS = load_translations(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdf_combine_String_ID_Translations.yaml")
)
_LANG = "eng"
console = Console()


class _Aborted(Exception):
    """The user cancelled a prompt (Ctrl+C, or questionary returned None)."""


def tr(string_id: str, **fmt) -> str:
    """Look up a UI string in the current language; fill {placeholders} from fmt."""
    text = t(_STRINGS, _FALLBACKS, string_id, _LANG)
    return text.format(**fmt) if fmt else text


def _ask(question):
    """Run a questionary question; a None answer means the user aborted."""
    answer = question.ask()
    if answer is None:
        raise _Aborted()
    return answer


# ----------------------------- pure helpers ------------------------------

def settings_from_answers(cfg: dict, answers: dict) -> dict:
    """Return a copy of cfg with the TUI answers merged in (cfg is not changed).

    answers keys: folder, skip_pages, expected_pages ("" or a number string),
    normalize, page_size (ignored when not normalizing), middle_choice
    ("folder" | "none" | "custom"), middle_text, prefix, suffix.
    """
    out = copy.deepcopy(cfg)
    out["paths"]["input_folder"] = answers["folder"]
    out["page_selection"]["skip_pages"] = answers["skip_pages"].strip()
    expected = str(answers["expected_pages"]).strip()
    out["page_selection"]["expected_pages"] = int(expected) if expected else None
    out["page_normalization"]["normalize"] = answers["normalize"]
    if answers["normalize"] and answers.get("page_size"):
        out["page_normalization"]["target_page_size"] = answers["page_size"]
    choice = answers["middle_choice"]
    if choice == "folder":
        middle = None
    elif choice == "custom":
        middle = answers["middle_text"]
    else:
        middle = ""
    out["output_filename"]["middle"] = middle
    out["output_filename"]["prefix"] = answers["prefix"]
    out["output_filename"]["suffix"] = answers["suffix"]
    return out


def _output_filename(settings: dict) -> str:
    of = settings["output_filename"]
    middle = of["middle"]
    if middle is None:
        middle = os.path.basename(os.path.normpath(settings["paths"]["input_folder"]))
    return f"{of['prefix']}{middle}{of['suffix']}.pdf"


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

def _prompt_folder(cfg: dict) -> str:
    default = cfg["paths"]["input_folder"]
    answer = _ask(questionary.path(
        tr("prompt_folder"), default=default, only_directories=True, validate=_validate_folder))
    return os.path.expanduser(answer.strip().strip('"'))


def _prompt_middle(cfg: dict, folder: str) -> tuple[str, str]:
    current = cfg["output_filename"]["middle"]
    folder_name = os.path.basename(os.path.normpath(folder))
    default = "folder" if current is None else ("none" if current == "" else "custom")
    choice = _ask(questionary.select(
        tr("prompt_middle"),
        choices=[
            questionary.Choice(tr("menu_middle_folder", name=folder_name), value="folder"),
            questionary.Choice(tr("menu_middle_none"), value="none"),
            questionary.Choice(tr("menu_middle_custom"), value="custom"),
        ],
        default=default,
    ))
    text = ""
    if choice == "custom":
        text = _ask(questionary.text(
            tr("prompt_middle_text"), default=current if isinstance(current, str) else ""))
    return choice, text


def _collect_answers(cfg: dict) -> dict:
    """Ask every question in order and return the raw answers."""
    answers = {"folder": _prompt_folder(cfg)}
    ps = cfg["page_selection"]
    answers["skip_pages"] = _ask(questionary.text(
        tr("prompt_skip_pages"), default=ps["skip_pages"] or "", validate=_validate_skip))
    answers["expected_pages"] = _ask(questionary.text(
        tr("prompt_expected_pages"),
        default="" if ps["expected_pages"] is None else str(ps["expected_pages"]),
        validate=_validate_expected))
    pn = cfg["page_normalization"]
    answers["normalize"] = _ask(questionary.confirm(tr("confirm_normalize"), default=bool(pn["normalize"])))
    answers["page_size"] = None
    if answers["normalize"]:
        answers["page_size"] = _ask(questionary.select(
            tr("prompt_page_size"), choices=sorted(pdf_combine.PAGE_SIZES),
            default=str(pn["target_page_size"]).lower()))
    answers["middle_choice"], answers["middle_text"] = _prompt_middle(cfg, answers["folder"])
    of = cfg["output_filename"]
    answers["prefix"] = _ask(questionary.text(tr("prompt_prefix"), default=of["prefix"] or ""))
    middle = _middle_text(answers["middle_choice"], answers["middle_text"], answers["folder"])
    answers["suffix"] = _ask(questionary.text(
        tr("prompt_suffix"), default=of["suffix"] or "",
        validate=lambda text: _validate_output_name(answers["prefix"], middle, text)))
    return answers


# ------------------------------- display ---------------------------------

def _summary_table(settings: dict) -> Table:
    """The settings summary. Every value goes through escape(): rich would
    otherwise treat "[draft]" in a filename or path as markup and swallow it."""
    pn = settings["page_normalization"]
    ps = settings["page_selection"]
    folder = settings["paths"]["input_folder"]
    output_name = _output_filename(settings)
    table = Table(show_header=False, title=tr("label_summary_title"))
    table.add_row(escape(tr("label_folder")), escape(folder))
    table.add_row(escape(tr("label_skip_pages")), escape(ps["skip_pages"] or tr("label_none")))
    table.add_row(escape(tr("label_expected_pages")),
                  escape(tr("label_none") if ps["expected_pages"] is None else str(ps["expected_pages"])))
    table.add_row(escape(tr("label_page_size")),
                  escape(pn["target_page_size"].upper() if pn["normalize"] else tr("label_not_resized")))
    table.add_row(escape(tr("label_output_file")), escape(output_name))
    if os.path.exists(os.path.join(folder, output_name)):
        table.add_row(escape(tr("label_replaces_existing")), escape(tr("label_replaces_value")))
    return table


def _show_summary(settings: dict) -> None:
    console.print(_summary_table(settings))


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

def _run(cfg: dict) -> int:
    answers = _collect_answers(cfg)
    settings = settings_from_answers(cfg, answers)
    _show_summary(settings)
    if not _ask(questionary.confirm(tr("confirm_run"), default=True)):
        return 0

    pdf_combine.save_config(settings)
    of, pn, ps = settings["output_filename"], settings["page_normalization"], settings["page_selection"]
    try:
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
        )
    except (ValueError, OSError) as e:
        console.print(tr("error_combine_failed", message=str(e)), style="red", markup=False)
        return 1
    if output is None:
        console.print(tr("result_cancelled"), markup=False)
        return 0
    console.print(tr("result_done", path=output, pages=_page_count(output)), style="green", markup=False)
    return 0


def run_tui() -> int:
    """Run the interactive screen. Returns the exit code (0 done/cancelled, 1 error/aborted)."""
    global _LANG
    code = 1
    try:
        cfg = pdf_combine.load_config()
        _LANG = str(cfg.get("ui", {}).get("language") or "eng")
        code = _run(cfg)
    except (_Aborted, KeyboardInterrupt):
        code = 1
    except pdf_combine.ConfigError as e:
        console.print(tr("error_config", message=str(e)), style="red", markup=False)
    except Exception as e:
        # Print before the Enter pause: from the desktop icon the window closes after it.
        console.print(tr("error_unexpected", message=f"{type(e).__name__}: {e}"),
                      style="red", markup=False)
    finally:
        try:
            input(tr("prompt_press_enter"))
        except (EOFError, KeyboardInterrupt):
            pass
    return code
