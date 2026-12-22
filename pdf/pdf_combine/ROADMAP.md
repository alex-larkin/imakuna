# Roadmap: pdf_combine

_Written by Claude (Claude Opus 5.5) on 21 Dec, 2026, for Alex Larkin._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

## Recognize earlier outputs by a mark, not by name

**Now:** `combine_pdfs()` leaves out every PDF named like the output
(`<name>.pdf` or `<name> (n).pdf`; see `is_previous_output()` in
`pdf_combine.py`), so an output is never merged into itself. But a real input
that happens to have that name is dropped too. Example: the output name is
`Report` and the folder holds a 12-page `Report.pdf` plus a 1-page PDF. The
result has only the 1-page PDF. The only sign is one console line,
"Leaving out Report.pdf: same name as the output", which is easy to miss.

**Goal:** a real input is never dropped because of its name, and an earlier
output is still left out, even if it was renamed.

**Proposed:** when writing the output, add a custom metadata entry (e.g.
`/PdfCombineOutput`, through pypdf's `PdfWriter.add_metadata`). While
collecting inputs, leave out only PDFs that carry that entry, and say so for
each one ("Leaving out X: made by pdf_combine"). The name check no longer
decides anything; the output path logic (`free_output_path`, `if_exists`)
stays as it is.

**Trade-offs and open questions:**
- Outputs written before this change have no mark, so the first rerun in an
  old folder would merge one in. Options: keep the name check as a fallback
  only for unmarked files and ask about them on the screen, or accept the
  one-time cost and say so in the README.
- Reading metadata means opening every PDF before the file list is final; the
  tool already reads every PDF up front, so it can be done in the same pass.
- An output edited and re-saved by another program may lose the mark. That's
  acceptable: it then counts as a normal input.
- Tests: a same-name real input is kept; a marked file with any name is left
  out; an unreadable PDF is still reported as an error, not as an output.
