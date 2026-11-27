---
name: workspace-data-file-conventions
description: Where documentation about a .mdata or YAML data file belongs - short adjoining-line comments, a separate project-history file, or a README setup section. Use when adding or reviewing comments in a data file, or documenting why it changed or how to set it up.
---

# Workspace data-file documentation conventions

_Written by Claude Sonnet 5 on 15 Jul, 2026, for Alex Larkin._
_Adapted copy for the public imakuna repo, with the `.mdata` format section added, by Claude (Claude Opus 5.5) on 27 Nov, 2026, for Alex Larkin. The original lives in the author's local-only workspace `.claude/`; change it there first, then re-copy._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

A data file's documentation splits into three homes. Never mix them - each answers a different question, for a different reader, at a different time.

## Use when
- adding or editing a comment attached to a variable in a `.mdata` or YAML data file
- recording why a data file's schema/values changed, or what was tried and abandoned
- writing setup instructions for a data file a user needs to fill in

## The three homes

1. **Adjoining-line comment** - same line as the variable if the format supports a trailing comment (e.g. YAML's `#`); otherwise the line directly above or below it (e.g. `.mdata`, which only allows comments on their own line). Short, and answers one of:
   - What is this variable for?
   - What should I put here?
   - What does the script want to find here?
   Nothing else. Not rationale, not history, not setup steps - those crowd out the one thing the reader actually needs at the moment they're staring at the variable.

2. **`{ScriptName}-project_history.md`** - significant changes to the file's schema or values and *why*, plus things tried before that didn't work. Co-located with the script, same naming logic as a co-located data file (named after the script; see *The `.mdata` format* below and `CLAUDE.md` > *Config file layout*).

3. **`README.md`, in its own "Data file setup" section** - user-facing instructions for how to fill the data file in. Follow the workspace's existing README-naming split:
   - Script has its own dedicated folder -> plain `README.md`.
   - Script shares a folder with other scripts/modules -> prefix it, matching existing files like `DebugUtils_README.md` and `MacroUserDataManager_README.md`: `{ScriptName}_README.md`.

## The data file's own header

Keep the header at the top of the data file itself short: the attribution line, a
one-line statement of purpose, a gitignore note if applicable, and a **pointer to the
README setup section** (e.g. `See {ScriptName}_README.md > "Data file setup"`).
Everything else - format rules, setup steps, editing conventions - lives in that README
section, not the header. The pointer is what connects a reader staring at the file to
home #3.

## Examples

#### Good adjoining-line comment (.mdata - own line above, since .mdata has no trailing-comment syntax)
```
{Paths}
' Folder the script reads source .docx files from
[InputDirectory]
./input
```

#### Bad adjoining-line comment (.mdata) - history/setup leaking into the file
```
{Paths}
' Changed from absolute to relative path on 2026-03-01 after the
' GitHub clone broke on a teammate's machine; see also issue with
' Word locking the file on first run, which took a while to track down
[InputDirectory]
./input
```
That note belongs in `InputDirectory-project_history.md`, not here.

#### Good adjoining-line comment (YAML - same line, since YAML supports trailing `#` comments)
```yaml
settings:
  language_code: qva  # ISO 639-3 code this script's output is tagged with
```

## The `.mdata` format

Which format: **Python and PowerShell -> YAML. VBA and `.bat` -> `.mdata`.** A `.bat` file has no YAML parser, but it can read `.mdata` with `for /f`.

```
' Comments start with an apostrophe and must be on their own line

{CategoryName}
' Adjoining-line comment describing the variable below
[VariableName]
Value

{AnotherCategory}
[ListVariable]
Value1
Value2
```

- **`{CategoryName}`** groups related variables. Name categories for their purpose, not after a script or macro, so the data survives a rename.
- **`[VariableName]`** names one variable. Its value goes on the line(s) directly below it: one line = a single value, several lines = a list.
- **Comments** start with `'` as the first non-whitespace character, on their own line. There is no trailing-comment syntax. Put a variable's comment **above** its `[VariableName]`, never between the variable and its value.
- **Escaped apostrophe:** a value that itself starts with `'` is written `\'` (e.g. `\'twas` stores `'twas`).
- **Blank lines** separate sections and are ignored.
- **Order:** keep categories and variables alphabetical by hand where practical; readers must not depend on order. (Exception: when the variable *names* encode an order, like `SRC1`..`SRC4`, keep that order.)
- **Files:** the live `.mdata` is per-user and git-ignored (`*.mdata`); commit a `{Name}.mdata.template` with placeholder values (it is not matched by `*.mdata`). The script creates the live file from the template, or from built-in defaults, on first run.

### Reading `.mdata` from a `.bat`

Reference implementation: `ptxprint/Config/Leer_Config.bat`. Points that are easy to get wrong:
- Read with `for /f "usebackq eol=' delims=" %%L in ("file") do call :LINE "%%L"`. `eol='` skips comments; `for /f` skips blank lines. Track the pending `[KEY]` in a variable inside the `:LINE` subroutine.
- **Whitelist the keys** a script accepts instead of `set "%KEY%=value"`, so a data file can't overwrite arbitrary environment variables.
- Read the file **before** `setlocal EnableDelayedExpansion`; with it on, `!` in a value is silently lost.
- Validate required keys after reading; an empty path variable turns `"%SRC%\"` into `"\"`, which always exists.
- Save `.bat` and `.mdata` files with **CRLF** line endings and ASCII-only content. LF-only batch files can fail to find `goto`/`call` labels, and `for /f` reads in the console code page, so accented letters in paths are unreliable.

## Relation to other skills
- The workspace-root skills `workspace-vba-and-data-files` and `workspace-python-and-powershell-files` cover the VBA helper functions (`MacroUserDataManager`) and Python/PowerShell YAML code patterns. They are not copied into this repo; `CLAUDE.md` > *Data files* has the PowerShell + YAML essentials, and the section above covers `.mdata`. This skill covers what gets *written* in and around a data file.
- The workspace-root skill `string-id-translations` is a special case of a data file (translatable strings) and already has its own schema conventions; this skill's adjoining-line-comment rule still applies to its `context:` field.
