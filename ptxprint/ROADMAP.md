# Roadmap: PTXprint PDF helpers

_Written by Claude (Claude Opus 5.5) on 27 Nov, 2026, for Alex Larkin._
_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

## Loop over the projects in `.mdata` (any number of folders)

**Now:** `Config\PDFes_PTXprint.mdata` has exactly four fixed keys, `[SRC1]`–`[SRC4]`. Both `.bat` files repeat `"%SRC1%" "%SRC2%" "%SRC3%" "%SRC4%"`, and the language menu in `Borrar_PDFes_de_Origen.bat` is hard-coded (C/J/A/T, each mapped to one `SRC` number). Adding or removing a project means editing all three files.

**Goal:** the scripts read however many projects the `.mdata` lists and loop over them. Adding a project means editing only the `.mdata`.

### Proposed `.mdata` shape

One category per project, so each project keeps its folder, language name and menu letter together:

```
{Destino}
[DEST]
...

' One {Proyecto_...} block per project, in the order they should be listed
{Proyecto_QURB}
' Language name shown in the menu
[Idioma]
Chaupi
' Key to press in the delete script's language menu (one letter, not N)
[Letra]
C
' The project's ptxprint folder
[Carpeta]
C:\My Paratext 9 Projects\QURB\local\ptxprint
```

The order of the blocks in the file is the order the scripts use. This is the one place where `.mdata` order matters, so say so in the template.

### Changes

1. **`Leer_Config.bat`:** each `{Proyecto_...}` line starts a new numbered entry (`PROY_N`). Store `PROY_<n>_IDIOMA`, `PROY_<n>_LETRA` and `PROY_<n>_CARPETA`, and return the count. Check that every entry has a folder, and that the letters are unique and are not `N`.
2. **Both scripts:** replace the `"%SRC1%" ... "%SRC4%"` lists with `for /l %%i in (1,1,!PROY_N!) do` loops over `!PROY_%%i_CARPETA!`.
3. **Delete script's language menu:** build the menu lines and the `choice /c` letter string from the entries (plus `N` to exit). Map `errorlevel` back to the entry number.
4. **Template and README:** update `PDFes_PTXprint.mdata.template` and the "Data file setup" sections (English and Spanish). Migration note: an old `[SRC1]`–`[SRC4]` file must be rewritten in the new shape (or the reader can accept both for one release).

### Things to watch

- `choice` letters must be unique. The reader should stop with a clear error rather than show a menu where two languages share a key.
- Variable names built from a loop index need delayed expansion (`!PROY_%%i_CARPETA!`), but the reader must still run **before** `EnableDelayedExpansion` (see `workspace-data-file-conventions` > "Reading `.mdata` from a `.bat`").
- Batch has no arrays. Numbered variables are the usual workaround and are fine at this scale.
