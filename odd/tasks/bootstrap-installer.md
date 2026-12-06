# Bootstrap installer for a new Herdr App home

One command that takes a freshly opened Herdr App home to a working neon-green setup:
the four third-party mods, the Matrix background, the editor shortcuts, and then the
bundled assets and clones the existing installer already knows how to write.

## Specs

S1. "descargue los mods desde los upstreams" — `git clone --depth 1` de
    `https://github.com/munza/herdr-mods` y `https://github.com/alarboulletmarin/herdr-github`,
    y copiar a `<home>/mods/` estas cuatro carpetas con estos nombres:
    `herdr-mods/better-files/mods/better-files/` → `better-files/`,
    `herdr-mods/better-changes/mods/better-changes/` → `better-changes/`,
    `herdr-github/mods/github/` → `github/`,
    `herdr-github/mods/git/` → `git/`.

S2. "copie los themes el background y el layout" — el bootstrap copia
    `backgrounds/matrix-rain.png` a `<home>/backgrounds/matrix-rain.png`. Los temas, el
    layout, el `settings.json` y `editor-green` NO los copia el bootstrap: los instala
    `refresh-mod-clones.py` como grupos de assets (una sola fuente de verdad).

S3. "ejecute el refresh-mod-clones.py" con el mismo `--home`, mostrando su salida tal cual
    y propagando su código de salida como propio.

S4. Clonado sin pins: `--depth 1` de la rama por defecto de cada upstream, en un directorio
    temporal que se borra siempre. Decisión del usuario: "Clonar main siempre".

S5. `keys.json`: si `<home>/keys.json` no existe, crearlo entero con
    `{"mod:editor-green": {"ctrl-s": "editor-green.save", "ctrl-r": "editor-green.reload",
    "cmd-s": "editor-green.save", "cmd-r": "editor-green.reload"}}`. Si existe, fusionar
    únicamente la clave `mod:editor-green` conservando todas las demás, con copia previa en
    `<home>/mod-backups/keys.json.bak-<timestamp>`. Si el archivo no parsea como JSON, no
    escribirlo: reportar el snippet a mano y salir con error.

S6. Precondición: el home tiene que tener los mods base que crea Herdr
    (`<home>/mods/agents/main.js`). Si falta, un error que lo nombre y exit 2, sin escribir nada.

S7. Idempotente: una segunda corrida reporta `already matches` en todo y no escribe nada.

S8. Los cuatro mods de terceros se crean **sólo si faltan**. Si la carpeta existe, se deja
    como está (`already there (left alone)`), porque `refresh-mod-clones.py` la parchea y su
    contenido ya no coincide con upstream. `--force` la reemplaza desde upstream, con copia
    previa en `mod-backups/`.

S9. `--dry-run` reporta lo que haría sin escribir nada, y sin llamar al instalador.

S10. `--no-color` y el respeto de `NO_COLOR`/pipes, como el instalador.

S11. Cuando un clon se rechaza, `refresh-mod-clones.py` no escribe los parches externos
    (comportamiento deliberado y testeado: el home queda como estaba). Lo que no puede
    hacer es reportarlos como aplicados: el plan y el resumen tienen que decir
    `blocked (nothing written; a clone refused, re-run when it applies)`.

## Tasks

| ID | Specs | Qué | Route | Commit |
|---|---|---|---|---|
| T1 | S6,S9,S10 | CLI (`--home`, `--dry-run`, `--force`, `--no-color`), resolución del home (`$HERDR_APP_HOME`), precondición, reporte del plan | inline | n/a |
| T2 | S1,S8 | Descarga de los dos upstreams en un temp con `git clone --depth 1` y copia de las cuatro carpetas | inline | n/a |
| T3 | S2,S7 | Fondo Matrix con reglas de asset: crear / already matches / refusal sin `--force` | inline | n/a |
| T4 | S5,S7 | `keys.json`: crear, fusionar con backup, o rechazar si no parsea | inline | n/a |
| T5 | S3 | Llamada al instalador con el mismo `--home` y propagación del exit code | inline | n/a |
| T6 | todas | Tests con red y subprocess stubbeados | inline | n/a |
| T7 | — | README y `docs/guia-tecnica.md`: instalación en un comando, y el modo manual como fallback | inline | n/a |
| T8 | — | Commits por unidad y push | inline | sí |
| T9 | S11 | Reporte honesto del parche externo que se saltea un clon rechazado | inline | sí |

## Log

L1 (pedido original, literal):

> muy bien, ahora mismo para el equipo nuevo he tenido que descargar los mods externos desde https://github.com/munza/herdr-mods y https://github.com/alarboulletmarin/herdr-github despues copiarlos al directorio de herdr-app en windows, tambien copiar los temas, el background y el layout para finalmente desde WSL ejecutar el script de python para dejarlo todo funcionando. Podemos crear un script que haga todo esto de forma automatica? que descargue los mods desde los upstreams, copie los themes el background y el layout y tambien ejecute el refresh-mod-clones.py todo de forma automatica???

L2 (decisiones del usuario, elegidas en el cuestionario):

- Entrypoint: "Nuevo setup-herdr-app.py".
- Versiones: "Clonar main siempre" (`git clone --depth 1 <url>`), sin pins.
- keys.json: "Crear / fusionar con backup".

L3 (evidencia de exploración, read-only):

- Ya automatizado por el instalador: `themes`, `layouts/my-green.json`, `settings.json`,
  `editor-green` (ASSET_GROUPS) y los cinco clones. El README lo dice: "el refresco no
  instala el fondo Matrix ni los mods de terceros" (README.md:96).
- El layout referencia el fondo en `layouts/my-green.json:180-183` (`background.image`), y
  el `backgrounds/` no viaja en el bundle embebido.
- El repo no tenía nada de red: cero `urllib`, `requests`, `curl`, `git` en código.
- Los parches de `github` y `better-files` son por anclas de texto verificadas contra
  upstream 1.7.0; un cambio de upstream da `shape changed` + warning, exit 0.

L4 (hallazgo durante la verificación real del bootstrap):

- La corrida completa con un clon rechazado imprime `patch follow (PR #6) applied` y
  `github patched · 5 patches · 0 warning(s)` pero **no escribe nada**: el guard
  `if not failures and not args.dry_run` saltea la escritura y el plan se reporta igual
  con su estado de planificación. Reproducido en un home temporal: el archivo quedaba
  idéntico a upstream y sin `mod-backups/`; `--only github` sobre el mismo home sí lo
  parcheaba.
- Esto invalida la explicación anterior en la conversación ("herdr reescribió los mods"):
  la corrida que reportó `patched` había terminado en `transaction -> refused`.
- Decisión: el salteo NO se toca. Dos tests lo fijan a propósito
  (`test_a_refused_clone_leaves_the_external_patches_alone`,
  `test_a_plain_run_defers_the_patch_when_a_clone_refused`) y su razón es sana: una
  negativa deja el home como estaba en vez de a medias. Se arregla el reporte, no el
  comportamiento. Un comentario del bloque decía lo contrario del código y quedó
  corregido.
- Tests nuevos: `RefreshExternalBlocked` (bloqueado y sin escribir; el dry-run sigue
  diciendo `would patch`; `--only github` escribe porque ningún clon puede fallar).
- Suite: 119 tests OK, 6 skips de Pillow.
