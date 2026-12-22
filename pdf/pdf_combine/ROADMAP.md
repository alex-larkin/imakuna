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

**Use case to support: add a page to a PDF and keep its name.** Put a cover
page (say `0 cover.pdf`) next to `Report.pdf`, set the output name to
`Report`, and combine. The result should be the cover followed by all of
`Report.pdf`, saved as `Report.pdf` (`if_exists: overwrite`) or
`Report (2).pdf` (`new-name`). Today `Report.pdf` is dropped and the output is
just the cover. With the mark, `Report.pdf` is unmarked, so it is kept. Points
to handle for this case:
- **Overwriting a file that is also an input.** `PdfReader` reads pages lazily
  from the open file, so writing over `Report.pdf` while it is still being read
  could fail (Windows file lock) or write damaged pages. Write to a temporary
  file in the same folder, close the readers, then replace the original
  (`os.replace`).
- **A second run** in the same folder: the new `Report.pdf` now carries the
  mark, so it is left out and only the cover is combined. To add another page
  later, the user has to keep the unmarked original, or the tool needs a way
  to say "include this marked file anyway". Decide which.
- **Order:** the added page comes first only if its name sorts first (or last,
  with Z-A). Say so in the README example.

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
