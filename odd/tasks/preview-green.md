# preview-green: remote images and HTML in the Files panel

A self-made Herdr mod that opens an image or an HTML file from a Files row in its own
tab, reading it from the machine the space lives on. Nothing is replaced: `better-files`
gains a **Ver** entry that launches it. Sibling of `editor-green`, which already owns the
remote text path this mod reuses.

## Specs

S1 — Remote is the requirement, not an option: *"solo necesito poder ver HTML renderizado
y imagenes, pero SIEMPRE en maquinas remotas"*. Rule: every read of the file runs with
`exec(cmd, argv, { on })` / `readTextFile(path, { on })` on the space's machine, and the
bytes land in the app home; rendering is always local. Observable: opening a file with
`on` set draws it; there is no code path that requires the file to be on the app's own
computer.

S2 — The entry point is a **Ver** entry, not click interception: *"1- la entrada "Ver" me
parece bien."*. Rule: the entry lives in `better-files`' row right-click menu and in its
viewer bar, next to the existing Edit, and it launches `tab.new` with
`{ mod: "preview-green", props: { file, on } }`. Observable: the patched `better-files`
gains both entries and the click behaviour of the row is unchanged.

S3 — What opens is a tab, like a text file opens: *"que al seleccionarlos en files se
abran como los ficheros de texto"*. Rule: the mod is a tab mod (`mod.json` with
`place: none`, title `Preview`), named after the file. Observable: `herdr-app check` on
the folder passes and the tab is titled with the file's base name.

S4 — SVG is an image, with its source one click away: *"3- como lo propones"* (accepted
proposal: SVG drawn as an image plus a **Ver código** button). Rule: `.svg` opens in
image mode; the bar carries a **Ver código** button that switches to the source view.
Observable: an `.svg` file renders as a picture and the button shows its markup.

S5 — HTML has two modes and neither needs anything installed: *"vamos con T1+T2+T4"*
(the approved first delivery; page mode is T3 and stays last). Rule: **Estructura**
draws the document with Herdr's own `TextView.html` and **Fuente** shows the markup with
syntax colors. Observable: both modes render with no external program, and a file over
the read limit reports why instead of rendering.

S6 — Every mode reads from the right machine: *"SIEMPRE en maquinas remotas"*. Rule: the
machine comes from `props().on`, then the space this tab belongs to, then this computer
(`preferredOn()`, the same ladder `editor-green` uses). Observable: the bar names the
machine and the read carries it.

S7 — A picture is fetched once per change, not per paint: Rule: the cache key is
`FNV-1a(machine, path, mtime, size)` plus the size in hex — no hash module exists in the
runtime (S9), and a cache key needs no cryptography, the file lands in `data/preview-green/`, and an
unchanged file is drawn from cache without touching the network. Observable: a second
open of the same file issues no byte read; a changed mtime fetches again.

S8 — Big and broken files degrade with a reason, never with an empty panel: Rule: reads
are capped (2 MB per chunk, 50 MB per file) and every failure names its cause in the
body. Observable: an over-cap file, a missing file, a machine without `sh`, and a failed
chunk each show their own sentence.

S9 — The mod runtime is not Node, and the live app proved it: *"preview-green did not
load. cannot resolve module \"node:fs/promises\" from \\?\C:\Users\Ghost\.config\herdr-app\mods\preview-green\main.js?v=15"*.
Rule: the mod imports only `herdr`, `gpui-kit` and `gpui-base`, and uses JS globals
(`btoa`/`atob`) at most; every file operation on the app's computer goes through `exec`
with that platform's own shell (PowerShell on Windows, `sh` elsewhere), because Herdr's
API exposes text files only. No `node:*`, no `Buffer`, no `crypto`, no `fs`. Observable:
`herdr-app check` loads the mod and the tab renders; a text-file-only API surface is what
the code uses.

S10 — A CSS-faithful page for HTML, on the remote machine: *"antes de PR, vamos con T3"*. Rule:
the **Página** mode renders the document with a headless browser **on the machine the file lives
on** (never on the app's computer, which cannot see its assets), writes a PNG beside it, and the
PNG comes back through the same chunked transport as an image. It is offered only when such a
browser exists on that machine, and it never replaces the zero-dependency modes: when there is no
browser the document still opens in Estructura. Observable: an `.html` file on a machine with
`chromium` opens as a picture with its CSS applied, and on a machine without one it opens in
Estructura saying why Página is not offered.

S11 — "Se ve como una captura fija" is the complaint, and a live page inside the tab is not
available: *"creo que hay que darle una vuelta al tema de como mostramos los HTML, se ve como
una captura fija"*. Rule: the picture must not be a dead frame — a **Refrescar** button plus a
follow of the file's mtime re-renders it without reopening the tab, and the bar says when what
is on screen is older than the file. Observable: touching the HTML on its machine changes the
picture within a few seconds, and Refrescar re-renders on demand.

S12 — The render is sized for the document, not for one fixed guess: *"creo que hay que darle
una vuelta"*. Rule: the page viewport is chosen from presets (1200 / 900 / 420 wide, 2000 or
4000 tall), the choice is remembered for the next open, and every picture can be zoomed
(ajustar / 1:1 / steps) instead of being shrunk to the tab's box forever — a 1200-wide capture
was being drawn at 900 wide, and a 380-wide artboard floated in a 1200 viewport. Observable: an
artboard drawn at 420 fills the tab, a wide page keeps readable text at 1:1, and the zoom buttons
change the drawn size without a new capture.

## Tasks

| ID | Specs | Route | Commit |
|---|---|---|---|
| T1 Image mode: remote fetch, cache, fit-to-tab picture | S1 S3 S6 S7 S8 | inline | 5264b6d |
| T2 HTML Estructura + Fuente, SVG source toggle | S4 S5 | inline | 90f7ddf |
| T4 `better-files` **Ver** entry (row menu + viewer bar) | S2 | inline | dff0fbb |
| T3 HTML Página (headless browser on the remote) | S1 S5 S10 | inline | 24a5244 |
| T5 Docs (README, guía técnica) and verification | all | inline | bb77354 |
| T6 Transport without Node builtins: local shell writes, JS hash and base64 | S1 S7 S8 S9 | inline | |
| T7 Docs correction for the T6 transport | all | inline | |
| T8 Docs for the Página mode | S10 | inline | 024b566 |
| T9 Página usable: refrescar y seguir el archivo, ancho, alto y zoom | S11 S12 | inline | dd3a980 |
| T10 Docs for T9 | S11 S12 | inline | 6fe7b0d |

Slice record, one commit per work unit: T1 5264b6d (961 lines — the mod, its tests and
this document together, because a mod is not reviewable apart from the tests that pin it);
T2 90f7ddf (269 — HTML modes and the SVG toggle); T4 dff0fbb (375 — installer group, the
regenerated bundle and the two Ver patches with their tests); T5 bb77354 (206 — README,
guide and the task table); T3 24a5244 (872 — the Página render, its tests, this document's
T3 hash and the regenerated installer bundle). T8 024b566 — the Página docs in README, the guide and
this table. T9 dd3a980 — Refrescar plus the 5 s follow, the viewport presets and the zoom ladder,
with their 67 mod tests. T10 — this same set of documents, updated for T9 — is the current working
change; its hash is filled by the parent. Feature total after T6: the transport rewrite (T6) lands as its own commit — it replaces
the Node-only helpers the live app rejected, and T7 corrects the two documents that still
describe `sha256` and `Buffer`.

T4 record: shipped from the installer — asset group `preview` (the mod's three files in
the embedded bundle, `--only preview`), the better-files **Ver** entries (patch ids
`viewer-preview` in `views/viewer.js` and `preview` in `views/context-menu.js`), and
VERSION 1.23 → 1.24.

## Log

L1 — "puedes investigar en github si hay algun proyecto que nos permita visualizar imagenes (*.jpg, *.png, *.svg, etc) y archivos html, que al seleccionarlos en files se abran como los ficheros de texto!!"

L2 — "investiga bien shiro-el/herdr-workbench y mira como podemos integrarlo y cuanto nos costaría en lo que ya tenemos implementado"

L3 — "creo que lo mejor será la opcion C, pero es lo que dices, solo necesito poder ver HTML renderizado y imagenes, pero SIEMPRE en maquinas remotas, que propones?"

L4 — "1- la entrada \"Ver\" me parece bien. 2- ok, vamos con T1+T2+T4 y dejamso T3 para el final 3- como lo propones Adelante"

Evidence — `better-files` (munza) already draws images for **local** files only:
`files/model.js:41` `IMAGES`, `views/viewer.js:498` `image()`, and
`imageView()` refuses remote with "Images on another machine can't be shown here."
HTML there is highlighted code only (`syntax.js:70,102`). Its picture cache is
`mods/better-files/.cache` (`views/viewer.js:38`) and copies are made by a
platform shell (`pickCopyImage(…, window()?.platform, …)`).

Evidence — the transport exists and is proven in the ecosystem:
`files-preview/fetch.js:1-16` (Node `crypto` + `fs/promises` in a mod, `hc exec`
stdout capped at 8 MiB, ~2 MB chunks, `image()` takes an app-home-relative path,
cache under `data/` because a write under `mods/` reloads the mod).

Decision (L4) — no webview: Herdr issue #1082 is open; T2 uses `TextView.html`
(structure, no CSS), T3 defers CSS fidelity to a headless browser on the remote.

L5 — Run on the user's Windows box, `python3 refresh-mod-clones.py --home "/mnt/c/Users/Ghost/.config/herdr-app" --force`, "assets 10 created 3 · replaced 1 · up to date 6 · not replaced 0 / better-files patched ... 3 patches / 0 warning(s)". Clicking Ver on an image and on an HTML file both showed: "preview-green did not load. cannot resolve module \"node:fs/promises\" from \\?\C:\Users\Ghost\.config\herdr-app\mods\preview-green\main.js?v=15". Fix the files; Herdr retries on save.

Evidence — `api/herdr.d.ts` (0.1.21, 578 lines) declares `readTextFile(path, {on})`,
`writeTextFile(path, text, expected)`, `home()`, `appHome()`, `pickFiles`, `watchFolder`
and no byte-file API at all; the changelog (0.1.19-0.1.21) never mentions Node builtins
for mods. `btoa` is used by `mods/editor-green/main.js` and works in the live app, so the
JS sandbox provides the base64 globals even though the typings do not declare them.

Evidence — the pattern that works today: `files-preview/fetch.js:43-47` calls
`exec("sh", …)` with no `on` to stat a LOCAL absolute path, and `better-files` copies
local pictures with a per-platform shell (`pickCopyImage(…, window()?.platform, …)`,
`files/shell/windows.js` builds the PowerShell side).

L6 — Verified live on the user's Windows box against a Debian remote `dev_machine`
(2026-12-12), after `--only preview --force` installed the fixed mod:
- a JPEG at `/my-proyects/cnc-times/design-id/HUTCHINSON_sign_CMN.jpg` drawn in the tab, bar
  reading `dev_machine · read-only · Imagen`, footer `38.7 KB` and `read from dev_machine`;
- `/my-proyects/cnc-times/design-cnc-times/05-supervisor-historial.html` in **Estructura**:
  headings, links and the full 10-row table rendered, the "Structure only" strip shown, and
  the `Estructura | Fuente` switch beside it.

T1, T2, T6 and T7 are therefore verified in the app. Still unverified: the PowerShell half of
the local transport (it only runs for a file on the app's own computer; this environment cannot
execute it), a picture past the 50 MB cap, and the SVG **Ver código** toggle. T3 remains the
only unimplemented task.

L7 — "antes de PR, vamos con T3"

Evidence — the renderer exists on a Debian dev machine: `chromium` at `/usr/bin/chromium`. The
headless CLI draws with CSS/JS/fonts from `file://` and `--allow-file-access-from-files` (no
server, no port, no tunnel); a page that `fetch()`es at runtime can still come up empty, which is
why the mode is additive and the strip names the viewport it drew.

Opening — Published as PR #1 (https://github.com/ghosthvj/herdr-neon-green/pull/1), base `main`,
branch `feat/preview-green`, single PR by the user's choice (A) with all twelve commits kept as the
review slices. The repository has no `.github/` (no PR template, no CI workflows), so nothing but
the suites above gates it.

L8 — "no vale la pena este navegador en la terminal"

Experiment (no commit): carbonyl 0.0.3 (Chromium from 2023, linux-amd64) installed on
`dev_machine` and run inside a Herdr app pane. The panes DO draw it with graphics — the CNC page
came up with real fonts, colours and layout, not block art, so Herdr answers the graphics probe —
but the interaction was judged not worth it: a browser chrome row inside the pane, its own
scrolling and focus model, and no way to make it part of the viewer. Deleted from `/tmp` after the
verdict. What this settles: a live page inside Herdr is not reachable through a terminal browser
either, so the viewer improves the capture instead (T9). Evidence for the "no webview" claim:
`api/gpui-kit.d.ts` (22,388 lines) has no webview/webkit/cef/wry and `api/herdr.d.ts` has only
`open_url`; issue #1082 is open, and its last comment prototypes an overlay of an external window
over a placeholder block.

Slice record, second round: T9 dd3a980 (1244 — the follow, the viewport presets, the zoom and
their tests in one unit, because the three share the bar and the same drawn-size rule), T10 6fe7b0d
(47 — the two documents).

