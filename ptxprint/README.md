# PTXprint PDF helpers / Ayudantes para PDFes de PTXprint

_README, `Borrar_PDFes_de_Origen.bat` and `Copiar_PDFes_a_Dropbox.bat` written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026, for Alex Larkin. Code written by Claude (Claude Sonnet 5.5) on 27 Nov, 2026. `Config\Leer_Config.bat` and the switch to a `.mdata` data file written by Claude (Claude Opus 5.5) on 27 Nov, 2026._

_Copyright © 2026 SIL Global. SPDX-License-Identifier: MIT_

## TL;DR

- **`Copiar_PDFes_a_Dropbox.bat`** copies the finished PTXprint PDFs from the four Paratext projects into one print folder. Only new or newer files are copied.
- **`Borrar_PDFes_de_Origen.bat`** lists the PDFs in those project folders and deletes all of them, only the old ones, or one language at a time. **Deleting is permanent.**
- **First run:** run either file once. It creates `Config\PDFes_PTXprint.mdata`; put your print folder under `[DEST]`.

**Resumen:** `Copiar_PDFes_a_Dropbox.bat` copia los PDF finales a la carpeta de impresión; `Borrar_PDFes_de_Origen.bat` borra los PDF de las carpetas de los proyectos (todos, solo los antiguos o por idioma; el borrado es permanente). La primera vez, ejecute cualquiera de los dos y escriba su carpeta de impresión bajo `[DEST]` en `Config\PDFes_PTXprint.mdata`.

[English](#english) · [Español](#español)

---

# English

Two Windows batch files for the PDFs that PTXprint generates for four Paratext projects. They are a pair and share the same list of source folders, in this order:

| Order | Project | Language |
|---|---|---|
| 1 | QURB | Chaupi |
| 2 | QXTB | Tusi |
| 3 | QVAB | Ambo Pasco |
| 4 | QVNB | Norte de Junín |

Each project's PDFs are expected in its `local\ptxprint` folder.

**All screen text is in Spanish.** Below, each message is shown exactly as it appears, with its English translation in parentheses.

## Setup

Double-click a file to run it; no installation is needed. Both read their folders from one shared data file (see below).

## Data file setup

Both scripts read their folders from `Config\PDFes_PTXprint.mdata`, through the shared helper `Config\Leer_Config.bat`.

1. Run either script once. If `PDFes_PTXprint.mdata` doesn't exist, it is created from `PDFes_PTXprint.mdata.template`, with this message: `Se creo el archivo de configuracion:` (The configuration file was created:) and `Revise las carpetas que contiene antes de continuar.` (Check the folders it contains before continuing.)
2. Open `Config\PDFes_PTXprint.mdata` in a text editor (Notepad is fine). Edit **this** file, not the `.template`. It is ignored by git, so your folders stay on your machine.
3. Replace `ESCRIBA_AQUI_LA_CARPETA_DE_DESTINO` (WRITE_THE_DESTINATION_FOLDER_HERE) under `[DEST]` with your print folder. Only the copy script uses `DEST`.
4. Check `[SRC1]`–`[SRC4]`. The defaults point to the standard `My Paratext 9 Projects` folder, so most users won't need to change them. Keep the order: the delete script's language menu depends on it (SRC1 = Chaupi, SRC2 = Tusi, SRC3 = Ambo Pasco, SRC4 = Norte de Junín).

**Format:** `[KEY]` on one line, its value on the next line. Lines starting with `'` are comments and must be on their own line. `{Category}` lines only group keys. Only `DEST` and `SRC1`–`SRC4` are read; anything else is ignored.

**Limits:** don't put spaces at the end of a value, and avoid folder names containing `!`, `%`, `^`, or accented letters (á, ñ…). The batch files can't read those reliably.

**Errors:**
- `ERROR: Faltan valores en el archivo de configuracion:` (ERROR: Values are missing in the configuration file:), followed by the missing keys, such as `[SRC2]`.
- `Escriba la carpeta correcta en [DEST] en:` (Write the correct folder in [DEST] in:), shown with the destination-folder error.

## `Copiar_PDFes_a_Dropbox.bat` — copy finished PDFs to the print folder

Copies the final PDFs from the four source folders into one destination ("print") folder.

**What it skips** (by file name):
- Files ending in `_<1 or 2 digits>.pdf` (split parts)
- Files ending in `.prepress.pdf`
- Files such as `Genesis_2024.pdf` **are** copied.

**Only newer files are copied.** An existing file in the destination is replaced only if the source is newer (`xcopy /D` logic).

### What you will see

1. **Safety checks.** If something is missing, the script stops:
   - `ERROR: No se encontro la carpeta destino:` (ERROR: The destination folder was not found:)
   - `Faltan las carpetas siguientes. No puedo proceder.` (The following folders are missing. I cannot proceed.)
   - `Asegurese de haber generado los PDF con PTXPrint primero.` (Make sure you have generated the PDFs with PTXPrint first.)
   - `Presionar cualquier tecla para salir.` (Press any key to exit.)

2. **If the destination already has files**, it lists them with their dates:
   - `C4 Impresos contiene estos archivos:` (C4 Impresos contains these files:)
   - `Desea borrar todos los archivos antes de copiar los PDF actualizados? Escriba S para si o N para no:` (Do you want to delete all files before copying the updated PDFs? Type S for yes or N for no:)
     - **S** → `Se borraron todos los archivos de C4 Impresos.` (All files in C4 Impresos were deleted.)
     - **N** → `No se borro nada. Los archivos con el mismo nombre y mas nuevos seran sobrescritos.` (Nothing was deleted. Files with the same name and newer will be overwritten.)

   If it is empty: `C4 Impresos esta vacia. Se copiaran los PDF directamente.` (C4 Impresos is empty. The PDFs will be copied directly.)

3. **The copy**, with one line per PDF:
   - `Copiando PDF (solo los que son mas nuevos)...` (Copying PDFs (only the newer ones)...)
   - Column headings: `Archivo` (File) and `Estado` (Status)
   - Status values:
     - `nuevo` (new) — not in the destination yet
     - `sobrescribio archivo existente` (overwrote existing file) — source was newer
     - `sin cambios` (no changes) — destination is already up to date
     - `ERROR al copiar` (ERROR while copying)
   - `(Aviso: no se encontro la carpeta de origen "...")` (Warning: the source folder "..." was not found)

4. **The end:**
   - `No se encontraron PDF para procesar.` (No PDFs were found to process.)
   - `Proceso completado.` (Process completed.)

## `Borrar_PDFes_de_Origen.bat` — delete PDFs from the source folders

The "clean-up" partner. It **lists every PDF** in the four source folders, grouped by project, then asks what to delete. Unlike the copy script, it lists **all** PDFs, including `_<1 or 2 digits>.pdf` and `.prepress.pdf`, and can delete them.

A PDF is marked **old** by its *last-modified* date (it is old if modified before today). A PDF that PTXprint regenerated today counts as today's, even if the name already existed.

### What you will see

1. **The list**, e.g. under each project code:
   - `PDFes encontrados en las carpetas de origen:` (PDFs found in the source folders:)
   - `[antiguo]` (old) — appended to PDFs modified before today
   - `[sin PDF]` (no PDFs) — the folder has none
   - `[carpeta no encontrada]` (folder not found)
   - If there is nothing at all: `No hay PDF para borrar.` (There are no PDFs to delete.)

2. **The question:**
   - `Deseas borrar estos archivos?` (Do you want to delete these files?)
   - `Total: N PDF, de los cuales N son antiguos [modificados antes de hoy].` (Total: N PDFs, of which N are old [modified before today].)

   | Key | Spanish text | Meaning |
   |---|---|---|
   | **S** | `Si, borrar todos` | Yes, delete all |
   | **N** | `No, no borrar nada` | No, delete nothing |
   | **A** | `Solo los antiguos - creados antes de hoy` | Only the old ones — created before today |
   | **E** | `Escoger un idioma [borra antiguos y nuevos]` | Choose a language [deletes old and new] |

   Prompt: `Su eleccion (S/N/A/E):` (Your choice (S/N/A/E):). After **N**: `No se borro nada.` (Nothing was deleted.)

3. **Option E — one language at a time.** `Escoja un idioma:` (Choose a language:)

   | Key | Spanish text | Folder |
   |---|---|---|
   | **C** | `Chaupi` | QURB |
   | **J** | `Norte de Junin` | QVNB |
   | **A** | `Ambo Pasco` | QVAB |
   | **T** | `Tusi` | QXTB |
   | **N** | `No, salir` (No, exit) | — |

   Prompt: `Su eleccion (C/J/A/T/N):` (Your choice (C/J/A/T/N):). It deletes that language's old **and** new PDFs, then asks: `Te gustaria borrar los PDFes de otro idioma tambien? De ser asi, escriba su letra, o la letra N para salir.` (Would you like to delete the PDFs of another language too? If so, type its letter, or the letter N to exit.)

4. **While deleting**, one line per file:
   - `Borrado: ...` (Deleted: ...)
   - `ERROR: no se pudo borrar ...` (ERROR: could not delete ...)
   - `No habia nada que borrar.` (There was nothing to delete.)

5. **If some files could not be deleted** (usually open in PTXprint or a PDF viewer):
   - `No se pudieron borrar N PDF.` (N PDFs could not be deleted.)
   - `Desea cerrar el archivo e intentarlo de nuevo? [Puede que tenga que cerrar PTXprint.]` (Do you want to close the file and try again? [You may need to close PTXprint.])
   - **S** = `Si` (Yes) retries; **N** = `No, salir` (No, exit). Prompt: `Su eleccion (S/N):` (Your choice (S/N):)
   - `Quedaron N PDF sin borrar.` (N PDFs were left undeleted.)

6. **The end:** `Se borraron N PDF.` (N PDFs were deleted.)

> **Deleting is permanent.** The files bypass the Recycle Bin. Run the copy script first if you want the PDFs saved in the print folder.

## Typical workflow

1. Generate the PDFs in PTXprint.
2. Run `Copiar_PDFes_a_Dropbox.bat` to update the print folder.
3. When finished, run `Borrar_PDFes_de_Origen.bat` to clean out the source folders (usually **A**, or **E** for one language).

---

# Español

Dos archivos por lotes (.bat) de Windows para los PDF que PTXprint genera para cuatro proyectos de Paratext. Forman una pareja y comparten la misma lista de carpetas de origen, en este orden:

| Orden | Proyecto | Idioma |
|---|---|---|
| 1 | QURB | Chaupi |
| 2 | QXTB | Tusi |
| 3 | QVAB | Ambo Pasco |
| 4 | QVNB | Norte de Junín |

Los PDF de cada proyecto se esperan en su carpeta `local\ptxprint`.

## Configuración

Haga doble clic en el archivo para ejecutarlo; no requiere instalación. Ambos leen sus carpetas de un mismo archivo de datos (ver abajo).

## Configuración del archivo de datos

Ambos scripts leen sus carpetas de `Config\PDFes_PTXprint.mdata`, mediante el ayudante compartido `Config\Leer_Config.bat`.

1. Ejecute cualquiera de los dos scripts una vez. Si `PDFes_PTXprint.mdata` no existe, se crea a partir de `PDFes_PTXprint.mdata.template` y aparece: `Se creo el archivo de configuracion:` y `Revise las carpetas que contiene antes de continuar.`
2. Abra `Config\PDFes_PTXprint.mdata` en un editor de texto (el Bloc de notas sirve). Edite **este** archivo, no el `.template`. Git lo ignora, así que sus carpetas se quedan en su computadora.
3. Reemplace `ESCRIBA_AQUI_LA_CARPETA_DE_DESTINO` bajo `[DEST]` con su carpeta de impresión. Solo el script de copia usa `DEST`.
4. Revise `[SRC1]`–`[SRC4]`. Los valores por defecto apuntan a la carpeta estándar `My Paratext 9 Projects`, así que la mayoría no tendrá que cambiarlos. Mantenga el orden: el menú de idiomas del script de borrado depende de él (SRC1 = Chaupi, SRC2 = Tusi, SRC3 = Ambo Pasco, SRC4 = Norte de Junín).

**Formato:** `[CLAVE]` en una línea y su valor en la línea siguiente. Las líneas que empiezan con `'` son comentarios y deben ir en su propia línea. Las líneas `{Categoría}` solo agrupan claves. Solo se leen `DEST` y `SRC1`–`SRC4`; lo demás se ignora.

**Límites:** no deje espacios al final de un valor, y evite nombres de carpeta con `!`, `%`, `^` o letras con tilde (á, ñ…). Los archivos .bat no los leen de forma fiable.

**Errores:**
- `ERROR: Faltan valores en el archivo de configuracion:`, seguido de las claves que faltan, por ejemplo `[SRC2]`.
- `Escriba la carpeta correcta en [DEST] en:`, junto con el error de la carpeta de destino.

## `Copiar_PDFes_a_Dropbox.bat` — copiar los PDF finales a la carpeta de impresión

Copia los PDF finales de las cuatro carpetas de origen a una sola carpeta de destino («impresos»).

**Qué se omite** (por nombre):
- Los que terminan en `_<1 o 2 dígitos>.pdf` (partes divididas)
- Los que terminan en `.prepress.pdf`
- Los archivos como `Genesis_2024.pdf` **sí** se copian.

**Solo se copia lo más nuevo.** Un archivo que ya existe en el destino se reemplaza únicamente si el origen es más nuevo (lógica `xcopy /D`).

### Qué verá

1. **Verificaciones.** Si falta algo, el programa se detiene: `ERROR: No se encontro la carpeta destino:`, `Faltan las carpetas siguientes. No puedo proceder.`, `Asegurese de haber generado los PDF con PTXPrint primero.`, `Presionar cualquier tecla para salir.`

2. **Si el destino ya tiene archivos**, los lista con sus fechas (`C4 Impresos contiene estos archivos:`) y pregunta: `Desea borrar todos los archivos antes de copiar los PDF actualizados? Escriba S para si o N para no:`
   - **S** → `Se borraron todos los archivos de C4 Impresos.`
   - **N** → `No se borro nada. Los archivos con el mismo nombre y mas nuevos seran sobrescritos.`

   Si está vacío: `C4 Impresos esta vacia. Se copiaran los PDF directamente.`

3. **La copia**, con una línea por PDF (`Copiando PDF (solo los que son mas nuevos)...`, columnas `Archivo` y `Estado`):
   - `nuevo` — aún no estaba en el destino
   - `sobrescribio archivo existente` — el origen era más nuevo
   - `sin cambios` — el destino ya estaba al día
   - `ERROR al copiar`
   - `(Aviso: no se encontro la carpeta de origen "...")`

4. **El final:** `No se encontraron PDF para procesar.` o `Proceso completado.`

## `Borrar_PDFes_de_Origen.bat` — borrar los PDF de las carpetas de origen

La pareja de limpieza. **Lista todos los PDF** de las cuatro carpetas de origen, agrupados por proyecto, y luego pregunta qué borrar. A diferencia del script de copia, lista **todos** los PDF, incluidos los `_<1 o 2 dígitos>.pdf` y `.prepress.pdf`, y también puede borrarlos.

Un PDF se marca como **antiguo** según su fecha de *última modificación* (es antiguo si se modificó antes de hoy). Un PDF que PTXprint regeneró hoy cuenta como de hoy, aunque el nombre ya existiera.

### Qué verá

1. **La lista** (`PDFes encontrados en las carpetas de origen:`), con las marcas `[antiguo]`, `[sin PDF]` y `[carpeta no encontrada]`. Si no hay nada: `No hay PDF para borrar.`

2. **La pregunta** (`Deseas borrar estos archivos?`) y el total (`Total: N PDF, de los cuales N son antiguos [modificados antes de hoy].`):

   | Tecla | Significado |
   |---|---|
   | **S** | Sí, borrar todos |
   | **N** | No, no borrar nada |
   | **A** | Solo los antiguos (creados antes de hoy) |
   | **E** | Escoger un idioma (borra antiguos y nuevos) |

3. **Opción E — un idioma a la vez** (`Escoja un idioma:`):

   | Tecla | Idioma | Carpeta |
   |---|---|---|
   | **C** | Chaupi | QURB |
   | **J** | Norte de Junín | QVNB |
   | **A** | Ambo Pasco | QVAB |
   | **T** | Tusi | QXTB |
   | **N** | No, salir | — |

   Borra los PDF antiguos **y** nuevos de ese idioma y luego pregunta si desea borrar los de otro idioma (escriba su letra, o la letra N para salir).

4. **Al borrar**, una línea por archivo: `Borrado: ...`, `ERROR: no se pudo borrar ...` o `No habia nada que borrar.`

5. **Si algún archivo no se pudo borrar** (normalmente está abierto en PTXprint o en un visor de PDF): `No se pudieron borrar N PDF.` y `Desea cerrar el archivo e intentarlo de nuevo? [Puede que tenga que cerrar PTXprint.]` — **S** reintenta, **N** sale. Al final: `Quedaron N PDF sin borrar.`

6. **El final:** `Se borraron N PDF.`

> **El borrado es permanente.** Los archivos no pasan por la Papelera de reciclaje. Si quiere conservar los PDF, ejecute primero el script de copia.

## Flujo de trabajo habitual

1. Genere los PDF en PTXprint.
2. Ejecute `Copiar_PDFes_a_Dropbox.bat` para actualizar la carpeta de impresión.
3. Al terminar, ejecute `Borrar_PDFes_de_Origen.bat` para limpiar las carpetas de origen (normalmente **A**, o **E** para un solo idioma).
