---
name: update-files-without-pii
description: Use when creating or editing any file in the "imakuna" folder. imakuna is a public repo, so no personally identifiable information (PII) - people's names or file paths - may be committed.
---

# Editing files in this repo without PII

_Updated by Claude (Claude Sonnet 5.5) on 27 Nov, 2026._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

imakuna is a **public** repo. Keep all personally identifiable information ("PII") out of it. That includes:
* People's names
* File paths (absolute paths, user folders, drive letters)

**The one exception:** the name "Alex Larkin" is allowed, because it is the repo author's name and appears in the standard "Written by ... for Alex Larkin" file headers. No other person's name is allowed.

## Where PII goes instead
- Put machine- or person-specific values in a git-ignored `.yaml` file (Python/PowerShell) or `.mdata` file (VBA), and commit only a `.yaml.template` with placeholder values.
- Resolve config relative to the script (`$PSScriptRoot\Config\...` or `Path(__file__).parent / "Config" / ...`); never hard-code a path. The layout is in `CLAUDE.md` > *Config file layout*.
- For the full conventions, use the `workspace-python-and-powershell-files` skill. It lives in the workspace root's `.claude/skills/`, so it is only available when working from the workspace root; if it isn't loaded, `CLAUDE.md` has the essentials.
