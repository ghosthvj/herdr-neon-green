# Editor de archivos para `my-green`

Un editor propio, no un mod de terceros: abre un archivo en una pestaña de Herdr, lo edita con el editor nativo y lo guarda en la máquina donde vive el space.

## Specs

- **S1** — «investiga en github si hay algun proyecto que nos sirva como editor de ficheros en herdr que podamos considerar integrarlo en este proyecto».
- **S2** — elección sobre la investigación: «Hacer nuestro propio mod de editor».
- **S3** — montaje elegido: «Pestaña nueva» — «`tab.new` con el editor: convive con los terminales como una pestaña más, y se cierra como cualquier otra».
- **S4** — alcance de la primera versión: «Un archivo, guardado local y remoto» — abrir, editar, `Cmd/Ctrl+S` con guarda de concurrencia (relee y compara), aviso de error, indicador de cambios sin guardar. Sin pestañas internas.
- **S5** — restricciones del runtime, medidas sobre los stubs de la app instalada (0.9.x), no supuestas: `EditorState`/`Editor` existen y `files` los usa en **solo lectura**; `readTextFile(path, { on })` acepta otra máquina (1 MiB); **`writeTextFile(path, text, expected)` no tiene `on`**, es solo local y compara `expected` contra el texto actual; `exec` no tiene stdin; un mod no auto-registra atajos, se declaran en el `keys.json` de la app y llegan por `nextCommand()`.

## Tasks

- **T1** — S2–S5. El mod `editor-green`: abrir por `props` (`file`, `on`) o por un campo de ruta cuando no viene ninguno, montar `EditorState` (sintaxis del tema), marcar sucio, guardar con `Cmd/Ctrl+S` —`writeTextFile` cuando es local, `exec` con base64 a temporal + `mv` cuando es remoto, releyendo y comparando antes de escribir— y avisar éxito o error con `notify`. Abrir en pestaña con `run("tab.new", { mod, props })`. Route: mod + `node --test` al lado del mod; pendiente de commit.
- **T2** — S3–S4. Instalación: el mod viaja en el repo y `refresh-mod-clones.py` lo instala en un home limpio (grupo de assets propio), y el `keys.json` de la app documenta la sección `mod:editor` con `editor.save`. Route: instalador + docs; pendiente de commit.
- **T3** — S4–S5. Verificación en la app: `herdr-app check` sobre el mod, apertura de pestaña, edición, guardado local y guardado en `dev-machine`, y qué pasa con el archivo cambiado por fuera. Requiere la máquina del usuario. Cerrado (L7–L9).
- **T4** — S2–S5. Accesos **Edit** en los dos lugares donde se encuentra un archivo en `better-files` —el tercer mod de terceros, descargado de `munza/herdr-mods` (Apache-2.0, nunca vendorizado)— sin cambiar el clic que abre la vista previa de sólo lectura: «su click opens a read-only preview inside the centre pane and that must stay exactly as it is». El botón en la barra de acciones del visor (`mods/better-files/views/viewer.js`): entra `run` al import de `herdr`, y antes del `.when(editors.length > 0, …)` de `viewerActions()` entra el `TextButton` con `id: "viewer-edit"` — ambas
  anclas verificadas únicas en upstream 1.7.0. Y la entrada **Edit** (`id: "edit"`) del menú contextual de la fila de archivo (`mods/better-files/views/context-menu.js`), insertada justo después de la entrada `open-tab` con `run("tab.new")` hacia `editor-green` (`name` inline de `file.path.split("/").pop()`, `on: file.on ?? null`), misma regla de import y ancla única; mismo marcador-primero. El instalador generaliza el parche de github en una tabla de mods externos opcionales con varios archivos por mod (`EXTERNAL_MODS`, `plan_external` + `plan_external_file`): ausente → opcional y corrida con código 0; un archivo que la versión instalada no trae es un aviso para ese archivo, sin fallar la corrida, y los demás se parchean igual; parcheado → «up to date»; regla que no matchea → aviso con la regla y archivo sin tocar; escribir nunca falla la corrida, con copia en `mod-backups/` y `node --check`. `--only better-files` (todos sus archivos) y la corrida normal los aplican; la corrida en seco sigue honesta («would patch»). Route: instalador + docs; entregado, pendiente de commit.

## Log

- **L1** — «investiga en github si hay algun proyecto que nos sirva como editor de ficheros en herdr que podamos considerar integrarlo en este proyecto»
- **L2** — Investigación: existen `stefanoginella/herdr-powertools` (Apache-2.0, 132★, el único que documenta trabajo de archivos en spaces remotos), `ReidenXerx/herdr-editor` (Apache-2.0, el más chico), `werlang/herdr-file-editor` (MIT, 178 archivos) y wrappers de editores TUI (`herdr-nvim`, `herdr-micro`, `herdr-fresh`). Descartado `Tiago-Monteirox/herdr-ide` por no tener licencia.
- **L3** — Elección del usuario: mod propio, montado como pestaña nueva, un archivo por vez con guardado local y remoto.
- **L4** — Superficie medida en `gpui-kit.d.ts` y `herdr.d.ts` del home de referencia (copiados al workspace para el explorador, borrados después): `Editor`/`EditorState` sin cursor ni foco propios (el foco va por un contenedor con `track_focus`); `writeTextFile` sin `on`; `exec` sin stdin, 8 MiB de stdout; `keys.json` por `mod:<nombre>`; `openOverlay`, `pane.split` y `tab.new` disponibles. Ningún mod de Herdr escribe un archivo hoy: el guardado es terreno nuevo y solo se valida en la app real.
- **L5** — T1 escrito y verificado. El verificador independiente pasó tests, inyección (16 nombres hostiles, directorios hostiles, texto hostil: bytes exactos y nada más creados), atomicidad (fallo de decodificación deja el destino y su modo intactos, sin `.tmp.*`), concurrencia por el camino real de `save()` y los límites exactos. Encontró cuatro cosas, todas cerradas: `mktemp` creaba el temporal en 0600 y el `mv` borraba el modo del destino (ahora se repone, y `0755` sigue siendo `0755`); el techo de argv no estaba contemplado (rechazo explícito por encima de 360 KiB); `READ_LIMIT` contaba caracteres y no bytes (un archivo de 1.2 MB se guardaba y no se podía releer); y el nombre que llega a `nextCommand()` no está acordado entre los dos documentos (sección `mod:editor-green` con `save`/`reload`, y el mod normaliza `save`, `editor.save`, `editor-green.save` y `editor-green:save` con `commandName`). Además el guardado remoto ahora sigue symlinks en vez de reemplazarlos. Tests del mod: 15 pass / 0 fail; suite Python: 77 OK. Sigue sin verificarse en la app: entrega de atajos, `nextCommand`, rechazo real de `writeTextFile` y el render del `Editor`.
- **L6** — T2 escrito y verificado. El instalador lleva el mod como grupo de assets `editor` (aceptado por `--only editor` e incluido en la corrida normal): los tres archivos (`main.js`, `mod.json`, `index.js`) viajan en el bundle de `refresh-mod-clones.py` (v1.21, 7 assets, regenerado con `tools/sync-refresh-bundle.py`, `--check` 0) y se instalan a las mismas rutas relativas. El grupo funciona en un home limpio: el chequeo de `mods/` ahora sólo aplica cuando la corrida pide clones o github. Reglas de asset intactas: creado / up to date / refusal sin `--force` con copia previa en `mod-backups/`. `main.test.mjs` no se instala. El `keys.json` no se fusiona: es del usuario; el fragmento `"mod:editor-green"` con `save`/`reload` y la normalización (`editor.save`, `editor-green.save`) quedó documentado a mano en README y `docs/guia-tecnica.md`, junto con cómo abrir la pestaña y los límites del guardado. RED observado frente al script previo (`--only editor`: `invalid choice`, exit 2, con los 6 tests nuevos del editor fallando ahí), luego GREEN: suite Python 83 OK (77 + 6), `node --test` 15 pass. Corrida real en home arrojado (`mktemp -d`) verificada: creación de los tres archivos byte-iguales al bundle, segunda corrida sin escrituras, hand-edit de `main.js` reportado sin reemplazo y `--force` con copia en `mod-backups/main.js.bak-*`. Sigue lo de T3: verificación en la app real.
- **L6** — T2: `--only editor` instala los tres archivos en un home limpio y respeta las reglas de assets (no pisa ediciones sin `--force`, guarda la copia previa); `main.test.mjs` nunca se instala; `keys.json` queda manual y documentado. La guarda de `mods/` solo aplica a corridas con clones o GitHub. 83 tests Python, 17 del mod.
- **L7** — T3 en la app del usuario, por partes. La pestaña abre y renderiza: `tab.new` acepta `{"mod":"editor-green","props":{"file":"…"}}` posicional y el nombre del tab sale del archivo. Dos correcciones nacidas del uso real: las props **no** llegan por el argumento de `init` sino por `props()` de `herdr` (los mods de Herdr declaran `init(_props, cx)` por eso), así que `editorProps` ahora busca en el grafo del objeto y hay un segundo intento en el primer `render()`; y un `tab.new` sin `on` leía en la máquina de la app, así que la máquina por defecto pasa a ser la del space del propio tab (`preferredOn`). Con eso el README se editó en pantalla: números de línea, resaltado, encabezado `dev-machine · /my-proyects/…` y pie `saves on dev-machine`. El primer intento falló por una ruta inexistente (`/my-projects` en vez de `/my-proyects`), no por el mod. Falta probar el guardado real con `Ctrl+S` y la recarga.
- **L8** — El `keys.json` real rechazó `"save"`: `unknown action "save"`. La forma que la app acepta es `<mod>.<command>`, así que la sección queda `"mod:editor-green": { "ctrl-s": "editor-green.save", … }`; el mod ya normaliza el sufijo con `commandName`, así que no hubo cambio de comportamiento. Actualizados el encabezado del mod, README y guía. 17 tests del mod, 83 de la suite, bundle en sync.
- **L9** — T3 cerrado con la app real: abre y renderiza, `Ctrl+S` guarda en `dev-machine` (toast `Saved /my-proyects/test.md`) y `Ctrl+R` recarga. Lo único no observado en vivo es el rechazo por archivo cambiado desde afuera: está cubierto por los tests y por la verificación independiente sobre el camino real de `save()` con `exec` y `sh`, pero no lo vi en pantalla.
- **L10** — T4 escrito y verificado. El instalador lleva una tabla de mods externos opcionales `EXTERNAL_MODS` —la fila github con sus parches históricos, la nueva de `better-files` (`views/viewer.js`) con las dos reglas— y `plan_external()` los dispara con los mismos tres estados que tenía el planeador de github para un solo archivo, más el chequeo de «cada regla matchea exactamente una vez» (la regla sólo aplica si la búsqueda aparece el número esperado de veces; «already there» se mira primero por marcador, así que el reemplazo del botón, que contiene a su propia ancla, no puede duplicarse). RED observado contra el script previo (copia de `git show HEAD` en un temporal: los 8 tests de la clase nueva fallan, 7 con error y 1 con fallo, `--only better-files` sale por `invalid choice`), luego GREEN. Dos decisiones que no venían del encargo y conviene revisar: (1) la instalación de los parches externos dejó de depender de los fallos de los clones (ese `if not failures` venía de github): son instalaciones de un solo archivo como las de los assets, y dejar diferidas por un clon rechazado convertía «la corrida normal aplica el parche» en algo que no ocurre en un home real con bases desalineadas; el delta deliberado sobre github tiene su propio test, y el resto del camino (`--no-backup`, `--dry-run`, copia en `mod-backups/`, `node --check`) queda igual; (2) el estado «not installed» generaliza el sustantivo por mod: «the panel is optional» (github) / «the file tree is optional» (better-files), en vez del literal de github repetido para los dos. La verificación del encargo: suite Python 93 OK (83 + 10 nuevos; el cheque del `--help` que fija la lista de `--only` se actualizó con `better-files`), `python3 tools/sync-refresh-bundle.py --check` exit 0 (el bundle no cambia: `viewer.js` no viaja dentro), `node --test mods/editor-green/` 17 pass / 0 fail. Corrida real en home tirado con `mktemp -d` (`mods/better-files/views/viewer.js` copiado del fixture y un `main.js` para que el mod parezca instalado): la corrida normal parchea —import con `run`, `viewer-edit` presente, la ancla original sigue apareciendo una vez, copia previa en `mod-backups/viewer.js.bak-*`—; segunda pasada con `--only better-files` → «up to date», exit 0, archivo byte a byte igual; y con la ancla alterada (sin `.when(editors.length > 0, (el) =>`) → aviso «patch 'Edit button' no longer matches», exit 0, el sha del archivo no cambia. En ese home mínimo los cinco clones se niegan porque no están los mods base de Herdr (como `mods/agents`): es refusal preexistente del script, ajeno a T4. Verificado con `git status`: el repo no quedó con temporales del transcript; los homes siguen en `/tmp` (los borra el sistema).
- **L11** — Bug del usuario: su instalación de `better-files` (versión del mod **1.5.1**) importaba
  `appHome, exec, focused, layout, panes, readTextFile, setShared, shared, theme` de `herdr`, y el
  parche del import —pinado a la lista exacta de upstream 1.7.0
  (`readTextFile, setShared, shared, theme, window`)— no matcheaba: «patch 'run import' no longer
  matches», el archivo entero quedaba sin tocar y sin botón (el regla del Edit button sí matcheaba;
  al ser todo-o-nada, nada se escribió). Toda lista exacta de nombres es una trampa de versión.
  Lo arregla el instalador: el parche del import ahora es un tipo propio (`HerdrImportPatch`) en vez de una pareja
  `(search, replace)` en la tabla de 5-tuplas: encuentra la línea que sea
  `import { … } from "herdr";` (CRLF tolerado, el fin de línea del propio archivo se conserva), mete
  el nombre —`run` para better-files— en la lista que ya tenga y la reordena sin distinguir
  mayúsculas (re-ejecutar es un no-op y la diferencia es una palabra); sin esa línea —o con más de
  una— es «shape changed»: aviso con la regla, archivo byte a byte igual, exit 0. El resto intacto:
  guard transaccional, marcador-primero (el botón por `id: "viewer-edit"`), backups, `node --check`,
  y los cinco parches de `github` no cambian. Sin RED directo en la app del usuario (no hay acceso
  a `~/herdr-files/herdr-app`), RED observado en tests: el fixture nuevo de la forma 1.5.1 ingresaba
  por «shape changed» contra el script de antes (4 fallos + 1 error en la clase), GREEN después.
  Tests nuevos: `RefreshBetterFilesPatches` pasa de 10 a 14 pruebas (forma 1.5.1 parchea con `run`
  ordenado entre los nombres existentes, segunda ejecución «already there» byte a byte igual,
  import que ya tiene `run` reporta «already there» y la línea queda intacta, CRLF conserva sus
  finales, separar el import por completo → aviso con exit 0; más el cheque ASCII/ú que ahora
  recorre los dos fixtures). Suite Python 98 OK (93 antes), `tools/sync-refresh-bundle.py --check` 0,
  `node --test mods/editor-green/` 17 pass. Corrida real en home arrojado (`mktemp -d`) con un
  `viewer.js` de la forma 1.5.1: primer pase parchea ambos reglas, segundo pase es «up to date» sin
  escrituras y el resultado valida como módulo ES (`node --input-type=module --check`). Cambio de
  docs: `docs/guia-tecnica.md` reescribe el argumento del import —version independent, la ancla del
  botón conserva su argumento de unicidad y marcador-primero—, `README.md` sin cambio (no repetía la
  lista de nombres). Pendiente de commit.
- **L12** — T4 extendido: la misma acción **Edit** entra también al menú contextual de la fila de
  archivo (`mods/better-files/views/context-menu.js`), al lado de «Open in new tab». Los tres cambios:
  (1) `EXTERNAL_MODS` pasa de un `rel` por mod a `files`, una tupla (archivo, reglas): `github` queda
  como fila de un solo archivo (y su camino es byte a byte el mismo — verificado diferencial contra el
  script de HEAD en un temporal: mismos archivos resultantes y salida letra a letra igual, salvo el
  resumen, que ahora nombra el archivo junto al recuento de parches y avisos, imprescindible para
  que siga siendo verdad con dos archivos); (2) el planeador se parte en `plan_external` (elegir el
  modo del mod: todos sus archivos ausentes → «not installed»; si el mod está pero un archivo no —
  una versión vieja puede traer archivos de menos— es un aviso amarillo para ese archivo, cambio de
  estado «absent file», y los demás se parchean igual) + `plan_external_file` (el cuerpo que ya
  conocía: import → aplicado/ya está/cambio de forma; entrada → marcador `id: "edit"` primero, ancla
  `open-tab` única en upstream 1.7.0, replace que abre con la propia línea ancla; escribir con
  `node --check` y copia en `mod-backups/`); (3) los dos parches del menú —regla de import tipada
  sin lista de nombres (no se añade `baseName`: el nombre va inline en la entrada,
  `file.path.split("/").pop()`, así que sólo la regla de import hace falta) y la entrada `Edit`
  literal, tal como venía en el encargo, con 8 espacios y sin cambiar la línea `open-tab`. Fixture
  nuevo `tests/fixtures/better-files/context-menu.excerpt.js` (misma cabecera de atribución; trampa
  encontrada al escribirlo: la primera redacción del header contenía el literal `id: "edit",` y el
  parche marcado-primero reportaba «already there» sin escribir nada — reescrito para no contener su
  propio marcador). RED observado contra el script previo: 4 fallos + 1 error en los 5 tests nuevos
  contra el módulo viejo; luego GREEN. Sin RED directo en la app del usuario (no hay acceso a
  `~/herdr-files/herdr-app`). Verificación del encargo: suite Python 103 OK (98 antes: 5 test nuevos,
  y el cheque ASCII/unicidad ahora recorre los dos extractos), `tools/sync-refresh-bundle.py --check`
  exit 0 (el bundle no cambia: los extractos no viajan dentro), `node --test mods/editor-green/`
  17 pass / 0 fail. Corrida real en home arrojado (`mktemp -d`, ambos extractos como
  `mods/better-files/views/{viewer,context-menu}.js`): `--only better-files` parchea los dos
  (`applied` ×4, backups en `mod-backups/{viewer,context-menu}.js.bak-*`), la segunda corrida es
  «already there» ×4 / «up to date» sin escrituras, y los dos archivos parcheados validan con
  `node --input-type=module --check`. Extra observado fuera de los tests: la misma corrida sobre un
  `context-menu.js` en CRLF conserva sus CRLF y el resultado queda bien. Cambio de docs: README
  (el árbol de archivos ya no «un solo parche», los dos lugares y la entrada del menú), guía
  (`El botón Edit` cubre los dos archivos, las tres reglas con sus argumentos de unicidad y el
  aviso de forma desconocida), T4 extendido. Pendiente de commit.
