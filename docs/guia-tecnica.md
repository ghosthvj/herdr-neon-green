# Guía técnica de herdr-neon-green

Para instalar Herdr con estas personalizaciones o aplicar el tema de Gentle Shell, seguí el
[README](../README.md). Acá están el inventario, las decisiones de diseño, los detalles de los
mods y cómo diagnosticar problemas o volver atrás. La paleta está documentada en el
[sistema de diseño](../design-system/myDESIGN.md).

## Archivos del repo

| Ruta | Qué es | ¿Se copia al home de Herdr? |
|---|---|---|
| `themes/` | `verde-neon-cyber` y `verde-neon-elegant`: fondo, texto, cursor, selección, 16 ANSI y los 18 slots de chrome | Sí |
| [`gentle-shell/themes/verde-neon-cyber.json`](../gentle-shell/themes/verde-neon-cyber.json) | `Neon-Green`: tema para Gentle Shell con la paleta Cyber de Herdr | No |
| `layouts/my-green.json` | Layout propio, clonado de `main`: marco de foco de 2 px, radio 2 y el panel de Issues conectado | Sí |
| `backgrounds/matrix-rain.png` | Lluvia de katakana que se ve detrás de los terminales gracias a `terminal_opacity` | Sí |
| `settings.json` | Activa el tema, fija las fuentes y el tamaño | Sí |
| `mods/*-green/` | Cuatro clones de mods de Herdr con el sidebar en `--surface`, la rosa de gentle-shell, el modo de orden `Zones` y el botón de Issues | Sí |
| `mods/issues/` | [herdr-issues](https://github.com/jankeesvw/herdr-issues) (MIT), **sin modificar** | Sí |
| — (no viven acá) | [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): el árbol de archivos y el panel Git que usa el layout | Sí, se bajan de su repo |
| `refresh-mod-clones.py` | Re-clona y re-parchea los cuatro mods desde el Herdr instalado | No (es una herramienta) |
| [`tools/make-matrix-rain.py`](../tools/make-matrix-rain.py) | Genera `backgrounds/matrix-rain.png` desde una semilla | No (es una herramienta) |
| `design/agents-panel/` | Tres tableros de gentle-design para el panel de agentes: estado al borde, tabla monoespaciada y prioridad por atención | No |
| `design-system/myDESIGN.md` | El sistema de diseño del que salen todos los colores | No |

## Archivos y estado de Herdr

Si Herdr no aplica algún cambio, revisá `settings.error` o `layout.error` dentro de su directorio
de configuración.

### Temas, layouts y mods

| Archivo | Qué es | ¿Obligatorio? |
|---|---|---|
| `themes/verde-neon-cyber.json` | Tema Cyber completo: fondo, texto, cursor, selección, 16 ANSI y 18 colores de chrome | Sí, es nuevo |
| `themes/verde-neon-elegant.json` | Tema Elegant, misma estructura | Sí, es nuevo |
| `settings.json` | Activa Cyber, fija `font: JetBrains Mono` y `ui_font: Segoe UI` | Sí |
| `layouts/.state/main.json` | Elige el tema del layout `main` (dark→Cyber, light→Elegant) y ajusta el marco de pane a `radius: 2.0`, `border`/`focus` 1.5 | Opcional — ver abajo |
| `layouts/my-green.json` | Layout propio clonado de `main`: marco de pane con foco de 2 px y el panel de agents apuntando al mod clonado | Opcional — ver abajo |
| `mods/agents-green/` | Clon del mod `agents`: fondo en `surface`, fila enfocada en `raised`, la rosa de gentle-shell y un tercer modo de orden, `Zones` | Opcional — requiere el layout |
| `mods/spaces-green/` | Clon del mod `spaces`: fondo en `surface` y cada space como **tarjeta** de tres líneas — chip de color, rama con `↑/↓` y el agente que lo trabaja—, con borde de estado a la izquierda y separadores de máquina en versalitas. Activo en `raised` | Opcional — requiere el layout |
| `mods/workspace-chrome-green/` | Clon del mod `workspace-chrome`: brand (logo) y footer (Settings / Add machine) en `surface` | Opcional — requiere el layout |
| `mods/issues/` | Mod de terceros [herdr-issues](https://github.com/jankeesvw/herdr-issues) (MIT): panel de GitHub issues. **Sin modificar** | Opcional — ver abajo |
| — (no incluidos) | Mods de terceros [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): árbol de archivos y panel Git. No se copian acá, se instalan desde su repo | Opcional — requiere el layout, ver abajo |
| `mods/tabs-green/` | Clon del mod `tabs`: agrega el botón **Issues** después de `Changes` y antes de los controles de ventana, más su ícono | Opcional — requiere el layout |

### Ajustes de la segunda pasada

#### Resaltado de fila: `colors.raised` `#160D2B` → `#14241E`

El violeta de `--panel` para la fila seleccionada se leía como magenta. Se reemplazó por un verde
derivado que reproduce el mismo salto perceptivo que el resaltado de Elegant:

```
Elegant: #182A23 sobre #111E19  = 1.140:1  (el que gustaba)
Cyber:   #160D2B sobre #0A1410  = 1.005:1  (el violeta, muy plano)
Cyber:   #14241E sobre #0A1410  = 1.161:1  (elegido, dist 0.021)
```

Blanco encima: 16.14:1. `hover` (`#1E4D35`) sigue más brillante que el resaltado, igual que en Elegant
(hover `#27443B` > raised `#182A23`), así que se distinguen hover y selección.

`colors.popover` sigue en `#160D2B`: tu §2.1 asigna el violeta a *paneles flotantes*, y ese es el
color del panel de Settings. Si el violeta molesta también ahí, es una línea.

#### Texto del sidebar: +2 px en los mods clonados

Booleano en `agents-green` (14 valores), `spaces-green` (10) y `workspace-chrome-green` (2).
Todos los `text_size()` del sidebar subieron:

| Antes | Ahora |
|---|---|
| 10 | 11.5 |
| 10.5 | 12 |
| 11 | 13 |
| 11.5 | 13.5 |
| 12 | 14 |
| 12.5 | 14.5 |
| 12.8 | 14.8 |
| 13 | 15 |
| 13.5 | 15.5 |

Los altos del **riel** no se tocaron (28 px de fila, 41 de header, 26 de cabecera de máquina): hay margen
suficiente. La lista expandida ya no usa `rowHeight`: cada space es una tarjeta de tres líneas con alto por
contenido (ver `design/spaces-panel/02-tarjetas-de-proyecto.html`). Los CRLF se conservaron. Si el texto
sigue chico, subí el mapa un escalón más (13 → 16); si algo se recorta en el riel, es el momento de subir
también `rowHeight` en `spaces-green/main.js`.

Las tallas de la tarjeta se escriben en la regla con los valores **pre-bump**: la tarjeta pide 11.5/12/14/9
en el clon, así que la regla dice 10/10.5/14/9. `text_size(14)` y `text_size(9)` no están en `SIZE_MAP` y
quedan como se escriben; `10` → 11.5 y `10.5` → 12 sí se mueven.

### El fondo Matrix detrás de la terminal

`layouts/my-green.json` pinta `backgrounds/matrix-rain.png` en el nodo raíz y baja `terminal_opacity` a
`0.62`: Herdr pinta el fondo del terminal con esa opacidad, así que la lluvia se ve a través del texto. El
marco de pane del layout usa `"background": "#04080a00"` — un `#rrggbbaa` con alfa 0 — porque el fondo del
marco es opaco por defecto y taparía la imagen.

| Ajuste | Valor | Qué hace |
|---|---|---|
| `background` (raíz) | `{ "image": "backgrounds/matrix-rain.png", "fit": "cover" }` | La imagen, resuelta contra el home de Herdr |
| `terminal_opacity` (raíz) | `0.62` | Cuánto se ve: `0.55` fuerte, `0.7` apenas |
| `background` del pane (`content.pane`) | `#04080a00` | Deja pasar la imagen detrás de cada terminal |

**No puede animarse hoy.** Herdr pinta el fondo de un nodo con `paint()`
(`src/window.rs`): un `img()` sin `id`, y GPUI sólo hace correr una animación cuando la imagen tiene
`id` —`background_images_stay_warm_and_release_animations` lo fija con el mensaje "a still background
must not keep animation pixels"—. Un GIF o WebP animado usado como fondo muestra sólo el primer cuadro.
La animación sí existe en los mods (`frames()`, `loop()`), pero vive dentro de un bloque del layout o en un
overlay encima de todo, nunca detrás de los terminales. Si Herdr alguna vez le da `id` al fondo, el PNG se
reemplaza por el WebP y no hay nada más que tocar.

Para regenerarlo con la misma semilla (misma imagen byte a byte):

```sh
uv run --with pillow python tools/make-matrix-rain.py
```

Los kana necesitan una fuente con katakana; sin una, el script dibuja latinos, dígitos y símbolos
(`--glyphs`). El asset publicado se generó con IPAexGothic (`--font ruta/ipaexg.ttf`,
<https://moji.or.jp/ipafont/>). `--density`, `--min-drops`/`--max-drops`, `--min-length`/`--max-length`,
`--intensity`, `--glow` y `--cell-width`/`--cell-height` ajustan densidad, largo del rastro y brillo.
Dos reglas, no detalles, y `tests/test_make_matrix_rain.py` las sostiene:

- **Densidad:** entre 1,8 % y 3 % de los píxeles muestran glifo, con al menos 0,3 % de cabezas brillantes.
  Los dos extremos son veredictos del usuario: 0,5 % se leía como negro ("casi no se ve") y 3,2 % como
  "muy poblado". Hoy da 2,14 % de glifo y 0,45 % de cabezas.
- **Contraste:** el glifo más brillante compuesto con `terminal_opacity` deja el texto blanco en 4,5:1 o más
  (WCAG AA). Hoy da 6,46:1, con glifos de 26 px y cabezas casi blancas. Si subís `--intensity` o bajás la
  opacidad, el test avisa antes que el ojo.

La cuenta se hace con el histograma de la imagen original. Medirla sobre una copia reducida infla el número
(el remuestreo emborrona los glifos): la primera vez dio 3,5 % en vez de 2,1 %.

### Los mods `better-files` y `better-changes` (terceros, no incluidos)

- **Proyecto:** https://github.com/munza/herdr-mods
- **Autor:** munza · **Licencia:** Apache-2.0 (ver el `NOTICE` del repo: sus mods derivan de los que trae Herdr, e `better-icons` de Material Icon Theme, MIT)
- **Estado local:** no se copian a este repo. El layout `my-green` los espera instalados en el home de Herdr.
- **Clonar:** `git clone https://github.com/munza/herdr-mods`

Son dos mods independientes, cada uno en su carpeta:

| Mod | Qué es | Carpeta a copiar |
|---|---|---|
| `better-files` | Árbol de archivos con marcas de Git y visor en el panel central | `better-files/mods/better-files` |
| `better-changes` | Panel Git: staged/unstaged, stage, commit y amend, historial y diff inline o al costado | `better-changes/mods/better-changes` |

**Instalación:** clonar el repo y copiar esas dos carpetas dentro de `mods/` en el home de Herdr, o
pedirle al agente de Herdr que agregue cada una por su URL, que es el método que documenta el propio
repo:

```text
Read ~/.config/herdr-app/AGENTS.md, then add this mod: https://github.com/munza/herdr-mods/tree/main/better-files
Read ~/.config/herdr-app/AGENTS.md, then add this mod: https://github.com/munza/herdr-mods/tree/main/better-changes
```

**Cómo los usa el layout:** son dos bloques del `stack` de `panel-body`, con ids `files` y `changes`.
Los ids se dejan como estaban y se cambia sólo el `content.mod`, porque los botones **Files** y
**Changes** de `mods/tabs-green` abren el panel por el **id del nodo del stack** (`layout.select` con
`child: id`), no por el nombre del mod.

**Precondición:** `git` en la máquina del space (`better-changes` corre `git`; `better-files` además usa
`hc` para pasarle un archivo a un agente). No necesitan `gh`.

**`better-icons` es opcional y no se usa acá.** Los dos mods traen una copia de `file-icons.js` que
sondea `mods/better-icons`; si la carpeta no está, caen solos a sus iconos planos. No hay que
configurar nada para eso.

**Límite de filas:** `better-changes` dibuja hasta `settings.limits.files` archivos (default **1000**).
Con miles de archivos sin trackear el render se interrumpe y Herdr muestra *This view could not be
re-rendered*. Si pasa, se baja ese número en el `mod.json` **instalado** (no en este repo):

```json
{ "settings": { "limits": { "files": 300 } } }
```

**Versión:** probados contra Herdr 0.1.16 en este setup; el repo de munza declara layouts clonados de
0.1.13, así que conviene revisar `herdr.d.ts` si algo deja de andar tras una actualización.

### El mod `issues` (tercero, sin modificar)

- **Proyecto:** https://github.com/jankeesvw/herdr-issues
- **Autor:** jankeesvw · **Licencia:** MIT
- **Estado local:** copia sin ningún cambio, así que se actualiza re-copiando la carpeta desde el repo.
- **Clonar:** `git clone https://github.com/jankeesvw/herdr-issues`

Se copia la carpeta `mods/issues` del repo al home de Herdr. **No usar symlink**: en Windows requiere
Developer Mode o admin, y además Herdr no carga imágenes desde una carpeta de mod symlinkeada (por eso el
mod guarda íconos y avatares en `data/issues/`).

**Precondición:** el CLI de GitHub instalado y logueado (`gh auth status`) en la máquina de cada space. Para
spaces remotos, el mod ejecuta `gh` **en esa máquina**, así que también tiene que estar logueado allá.

**Y tiene que ser un `gh` reciente.** El mod pide `stateReason` y `closedByPullRequestsReferences`; un `gh`
viejo responde `Unknown JSON field: "stateReason"` en el panel. Medido: **2.46.0 no los tiene, 2.97.0 y
2.104.0 sí**. Debian trixie trae 2.46.0 en su repo estable y `apt upgrade` **nunca** lo va a subir a 2.10x
(Debian congela versiones por release), así que hay que instalarlo desde el `.deb` oficial de
[cli.github.com/packages](https://cli.github.com/packages) o agregando ese repo a apt.

Comprobación rápida antes de culpar al mod:

```
gh __complete issue list --json "" | grep stateReason   # vacío = gh viejo
```

**Probar sin tocar el layout:**

```
herdr-app do pane.split --direction right --mod issues
```

`mod.json` es `{ "place": "none" }`: el mod no aparece en ningún menú, sólo se ve cuando lo abrís así o
cuando un layout lo referencia.

**Ya está integrado.** El botón no es un bloque suelto en el layout: vive **dentro** del mod `tabs`, porque
los controles de ventana (minimizar, maximizar, cerrar) los dibuja ese mod en su extremo derecho. Un bloque
puesto después de `tabs` en la fila siempre cae a la derecha de ✕.

Se resolvió con un clon del mod, `mods/tabs-green/`, y cuatro líneas agregadas:

```js
const enabled = shared("workspace.panels") ?? ["files", "changes"];
  // The Issues panel lives in our layout; toggling it needs it in this list, and gating on
  // the layout keeps shared.json untouched.
  if (find(root, "issues") && !enabled.includes("issues")) enabled.push("issues");
```

```js
      .when(Boolean(find(root, "issues")), el => el.child(panelButton("issues", "Issues", "mods/tabs-green/issues.svg")))
```

El botón reusa el `panelButton()` que el mod ya tenía para Files y Changes, así que hereda el mismo estilo,
el mismo resaltado cuando el panel está abierto, y el mismo comportamiento (abre, cambia de panel, cierra).

**Dos decisiones que vale registrar:**

- La condición es `find(root, "issues")`, o sea **que el layout tenga el bloque** — no una preferencia guardada.
  Así no hace falta editar `shared.json` ni reiniciar Herdr para que el botón aparezca.
- El `enabled.push("issues")` es necesario porque `syncPanel()` restaura el panel por space sólo si el id está
  en esa lista; sin eso, el panel de Issues se cerraría solo en el siguiente render.

El layout quedó con **un solo bloque `tabs`** (apuntando a `tabs-green`) y el stack `panel-body` con el tercer
hijo `issues`. `mods/tabs-green/issues.svg` lo escribe `refresh-mod-clones.py` en cada refresco, porque el
upstream no lo trae.

**Para volver atrás:** cambiar el `content.mod` del bloque `tabs` de `tabs-green` a `tabs`, o `Ctrl+Shift+L`
al layout `Herdr` (`main`), que queda intacto.

**Detalles que conviene saber:**

- Usa `t.chrome` (2) y `t.selected` (3): el panel sale con el chrome derivado `#030507` y las filas
  seleccionadas con el gris `#1A1C1D`. Se corrige con la misma receta de los clones
  (`chrome` → `surface`, `selected` → `raised`), pero eso lo forkea del upstream.
- El rastreo de `#123` en pantalla cubre **sólo terminales locales**: leer uno remoto cada pocos segundos
  hacía que escribir ahí se sintiera lento (limitación del autor, documentada).
- La cache vive en `data/issues/` y ronda 1 MB por 400 issues.
- Revisión de seguridad hecha: sólo ejecuta `gh` y `hc read`; las mutaciones sólo con un clic; el token va
  por stdin y sólo a github.com; y el URL de las imágenes se pasa como argumento posicional dentro del
  `sh -c`, no interpolado (no hay inyección desde el contenido de un issue).

### Mantenimiento: `refresh-mod-clones.py`

`mods/agents`, `mods/spaces` y `mods/workspace-chrome` son de Herdr y **se reemplazan enteros en cada
arranque y en cada actualización de la app**. Los clones `-green/` son tuyos y no se tocan, lo cual
tiene una contrapartida: **tampoco reciben las mejoras de Herdr**. Con el tiempo el sidebar puede
quedar con comportamiento viejo respecto del resto de la interfaz.

Puedes ejecutar `refresh-mod-clones.py` como archivo único, sin clonar el repositorio. El script vuelve a generar cada clon a partir del mod de Herdr instalado. Para Agents y Tabs, usa las referencias versionadas de Herdr App v0.1.16 y las personalizaciones incluidas en el script. Si un bloque no coincide de forma inequívoca en tu instalación, se detiene sin sustituir el clon.

Si mantienes este repositorio y cambias un mod personalizado o sus referencias, ejecuta `python3 tools/sync-refresh-bundle.py` antes de publicar el script para actualizar los recursos incluidos. `python3 tools/sync-refresh-bundle.py --check` comprueba que estén sincronizados sin escribir.

```
python refresh-mod-clones.py --dry-run      # qué haría, sin escribir
python refresh-mod-clones.py                # aplicar
python refresh-mod-clones.py --home C:\Users\tu-usuario\.config\herdr-app
python refresh-mod-clones.py --only spaces  # uno solo (repetible)
python refresh-mod-clones.py --only agents --only tabs --only activity --dry-run
```

La ejecución completa incluye **Activity** si `layouts/my-green.json` ya referencia `activity-green`. Con `--only`, selecciona `activity` explícitamente cuando haga falta: el script no lo instala como efecto de `--only tabs`. Activity requiere un `agents-green` con el lector de este checkout, instalado o seleccionado en la misma ejecución. Si el paquete instalado no coincide con esta versión, incluye su destino en `--only` para actualizarlo de forma explícita. El script no agrega la pestaña a un layout que no la tenga ni modifica las preferencias o el enlace a **Better Files**.

`--dry-run` valida las reglas, la sintaxis y los archivos que se perderían sin escribir en el home de Herdr. Al aplicar, un fallo de reemplazo restaura los clones de la misma ejecución; si la restauración también falla, el script informa dónde quedó la copia recuperable. Un clon que coincide en todos sus archivos no se vuelve a escribir. Los archivos que Herdr genera dentro de cada mod (`gpui-kit.d.ts`, `herdr.d.ts`, `jsconfig.json`) se conservan y no cuentan como diferencias. Tampoco cuentan los permisos POSIX: en una unidad de Windows montada desde WSL no se conservan, y comparar solo el contenido mantiene la segunda ejecución en `already matches`. `--no-backup` no guarda copias después de una actualización exitosa, pero conserva los originales mientras se pueda necesitar restaurarlos.

Con colores cuando la salida es un terminal (y texto plano si se redirige, o con `--no-color` / `NO_COLOR=1`).
Cada mod es un bloque: sus reglas una por línea, los tamaños, el tamaño del parche y el estado.

```
herdr mod refresh v1.13
  home    /mnt/c/Users/Ghost/.config/herdr-app
  script  19 rules · agents, spaces, tabs, workspace-chrome

  agents -> agents-green
    rule .bg(t.selected)                    -> .bg(t.raised)              1
    rule export default class Agents ext…   -> +11 lines                  1
    size 19 bumped, not in map: 15
    patch 127 lines vs upstream · node --check ok
    state already matches (nothing written)

  summary
    refreshed       0  -
    already matches 4  agents, spaces, workspace-chrome, tabs
    new             0  -
    refused         0  -
```

Colores: el nombre del mod en cian, las etiquetas en gris tenue, `refreshed`/`would refresh` en amarillo,
`already matches` en gris, `refused` en rojo. Los rechazos se agrupan al final del bloque del mod, con el
motivo en rojo y el nombre del archivo cuando corresponde.

Sin `--home` usa `$HERDR_APP_HOME` o `~/.config/herdr-app`. Necesita Python 3; si no lo tenés en
Windows, corrélo desde WSL con `--home /mnt/c/Users/tu-usuario/.config/herdr-app`.

Qué garantiza:

- **Se niega en vez de mentir.** Si una actualización de Herdr cambió el código y una regla ya no
  matchea, ese clon **no se escribe** y el script sale con código 1 diciendo qué esperaba y qué
  encontró. Nunca deja un clon a medio parchear.
- **Backup.** El clon anterior se mueve a `<home>/mod-backups/<nombre>.bak-<fecha>/` — **nunca dentro
  de `mods/`**, porque una carpeta con `main.js` y `mod.json` ahí es un mod que Herdr lista. Se
  conservan los 3 más recientes por clon y los más viejos se podan.

  El backup es además **la señal de deriva**: sólo aparece para los mods cuyo upstream cambió. Si
  corrés el script y ves `previous clone kept as` en dos mods pero no en el tercero, Herdr actualizó
  esos dos y el tercero estaba al día.
- **Migra residuos.** Si encuentra backups de versiones anteriores del script dentro de `mods/`, los
  mueve a `mod-backups/` (con `--dry-run` sólo avisa, sin tocar nada).
- **Sólo si parsea.** Verifica con `node --check` (o balance de llaves si no hay node) y recién ahí
  reemplaza la carpeta.
- **No toca nada más.** Ni los mods de Herdr, ni `installed.json`, ni el layout, ni el tema.
- **Idempotente.** Correrlo dos veces da el mismo resultado, sin backups duplicados.
- **CRLF preservado.** Lee y escribe texto crudo, sin renombrar saltos de línea.
- Avisa si `layouts/my-green.json` no apunta los cuatro bloques del sidebar a los clones.

Si preferís hacerlo a mano, el camino equivalente es:

```
herdr-app do mod.clone '{"name":"agents","as":"agents-green"}'
herdr-app do mod.clone '{"name":"spaces","as":"spaces-green"}'
herdr-app do mod.clone '{"name":"workspace-chrome","as":"workspace-chrome-green"}'
```

y después reaplicar la tabla de ocho líneas y el mapa de `text_size()` de la sección anterior.
Señal de que hace falta refrescar: algún panel del sidebar se comporta distinto que su equivalente
en el layout `main`.

Los temas y el layout **no** tienen este problema: `themes/*.json` y `layouts/my-green.json` son
archivos de usuario que Herdr no reemplaza, así que sobreviven a cualquier actualización.

### Cómo activar el layout `my-green`

Después de copiarlo a `layouts/`, Herdr lo detecta al instante. Elegilo con:

```
Ctrl+Shift+L          cicla entre layouts
Ctrl+Shift+P          paleta de comandos -> "layout"
herdr-app do layout.switch '{"name":"my-green"}'
```

`main` (el de Herdr) queda intacto como vuelta atrás. La elección se recuerda por pantalla en
`shared.json`. Al primer clic o arrastre, Herdr crea `layouts/.state/my-green.json` con tu ajuste
fino (anchos, tema, look del marco) sin tocar el archivo del layout.

#### Los mods clonados (`agents-green`, `spaces-green`, `workspace-chrome-green`)

Catorce líneas cambiadas en total. Todos parten del mismo patrón: `theme().chrome` es un color que
Herdr deriva y que el tema no puede escribir, así que el fondo se pide con `theme().surface`,
que sí sale de `colors.surface` del tema.

| Mod | Línea | Antes | Ahora |
|---|---|---|---|
| `agents` | 343 | `.bg(t.selected)` | `.bg(t.raised)` |
| `agents` | 412 | `.bg(t.chrome)` | `.bg(t.surface)` |
| `spaces` | 319 | `border_color(t.chrome)` | `border_color(t.surface)` |
| `spaces` | 401 | `.bg(t.selected)` | `.bg(t.raised)` |
| `spaces` | 453 | `.bg(t.selected)` | `.bg(t.raised)` |
| `spaces` | 475 | `.bg(t.chrome)` | `.bg(t.surface)` |
| `workspace-chrome` | 42 | `.bg(t.chrome)` | `.bg(t.surface)` |
| `workspace-chrome` | 48 | `.bg(t.chrome)` | `.bg(t.surface)` |

Con los tres, el sidebar entero queda en `--surface` (`#0A1410`) y desaparece la costura.
`theme().selected` era la fuente del gris neutro `#1A1C1D` que no está en tu paleta; cambiado por
`theme().raised` (`#160D2B`, tu `--panel`).

Los `svg("mods/workspace-chrome/*.svg")` de `spaces` y `agents` apuntan a la carpeta **original**,
que sigue en su lugar: el clon no rompe iconos. Los archivos conservan los saltos de línea CRLF del
original, para que un `diff` contra el mod de Herdr muestre sólo estas líneas.

`mods/` originales son de Herdr y se reemplazan en cada arranque; las copias `-green/` son tuyas y no
se tocan. Volver atrás es cambiar los cuatro nombres en `layouts/my-green.json`.

**Necesitan el layout `my-green`**: es el único archivo que apunta esos bloques a los clones. Si volvés
a `main`, Herdr usa los mods originales y no ves el cambio.

Verificación en la app (una línea por mod):

```
herdr-app check %USERPROFILE%\.config\herdr-app\mods\spaces-green
herdr-app check %USERPROFILE%\.config\herdr-app\mods\agents-green
herdr-app check %USERPROFILE%\.config\herdr-app\mods\workspace-chrome-green
```

#### La rosa de gentle-shell y el modo `Zones`

Dos cosas que el clon agrega al mod `agents`:

1. **Reconocimiento de gentle-shell.** Abajo corre `pi`, pero el core lo reporta con
   `program.name = "gentle-shell"` (se ve en la columna AGENT de `hc ls`). Por eso el título del terminal
   **no** sirve como señal: la condición mira `title`, `name`, `template`, `program.name` y `argv`.
   El ícono `mods/agents-green/gentle-shell.svg` (una rosa) marca esas filas; el magenta `#FF00E5` sólo
   aparece en la fila enfocada, y el resto va en `t.muted`.
2. **Un tercer modo de orden, `Zones`** (opt-in, junto a `Priority` y `Grouped by space`): zonas
   `NEEDS YOU` / `NOW` / `IDLE` colapsable (la copia en ingles del panel: `Agents`, `Sort agents`…), con tarjetas donde el tiempo es el número más grande.
   La franja izquierda de 2 px usa el color del estado y el fondo un lavado del mismo color
   (`t[status] + "0D"`, la técnica que el mod ya usaba).

**Dos trampas que costaron diagnóstico:**

- El menú de orden se abre con `openOverlay({ mod: ... })` **por nombre**. Si dice `agents`, lo dibuja el mod
  de Herdr y no ofrece los modos nuevos: falla en silencio, sin error. Tiene que decir `agents-green`.
  Es la misma familia de error que `t.chrome` en el sidebar: un nombre que apunta al mod original.
- El bump de `text_size` del script se aplica **también al código nuevo**. Los valores escritos en la regla
  (11, 12) salen 13 y 14 en el archivo final, así que el clon tiene que contener los post-bump o la prueba
  de byte a byte falla. Por lo mismo, las reglas que insertan el bloque de zonas usan los valores
  **pre-bump**: el generador los devuelve a 11/12.

#### Subagentes de Gentle Shell en `Zones`

Con la barra lateral expandida, `agents-green` consulta cada dos segundos los feeds de Gentle Shell de la máquina Linux del espacio activo. No hace falta pulsar **Probe**. Cada subagente activo aparece debajo de su sesión principal, siempre que el feed se pueda vincular sin ambigüedad a un terminal de Herdr por su PID o la cadena de procesos que lo inició. Si el turno de la sesión principal terminó pero quedan subagentes activos, la tarjeta sigue en **NOW** con **Waiting**. Cuando termina el último, vuelve a **IDLE**. **NEEDS YOU** tiene prioridad si Herdr marca la sesión como bloqueada o si Gentle Shell informa una pregunta o aprobación pendiente. La tarjeta muestra **Question pending** o **Approval pending**, sin el texto de la solicitud; responde desde la sesión de Gentle Shell.

Cada tarjeta muestra el estado de la sesión, sin rama de Git ni contador total. Debajo aparecen hasta dos subagentes en cascada, una línea por subagente. **+N subagents** abre el resto de las filas disponibles y **Show fewer** vuelve a plegarlas. El total de subagentes activos se consulta en **Activity**.

- **Perfiles habituales:** `~/.gentle-shell/agent` y `~/.pi/agent`, en la máquina remota. También funciona el perfil aislado de la prueba.
- **Perfiles personalizados:** agrega sus rutas bajo el directorio personal a `~/.config/herdr-app/gentle-shell-roots.json` **en la máquina remota**. Por ejemplo: `["~/perfiles/gentle-trabajo"]`. Un perfil definido mediante `GENTLE_PI_AGENT_HOME` o `PI_CODING_AGENT_DIR` también se reconoce si el proceso remoto de Herdr hereda la variable.
- **Qué se muestra:** nombre, estado y pasos reconocidos. Si un subagente ya está en `running` pero el feed sigue indicando `starting`, **Agents** y **Activity** muestran solo `running` hasta que se publique un paso concreto. No se envían preguntas, errores de herramientas ni el snapshot completo a la aplicación. Para otros mods, el lector comparte una proyección reducida: recuentos de tareas y jobs, tipo de atención y estados. El almacenamiento compartido de Herdr es persistente, así que no guarda títulos, comandos ni nombres personalizados de subagentes.

Se requiere Python 3 en `/usr/bin/python3` y una sesión interactiva que publique el feed de escritorio de Gentle Shell. La detección no consulta otras máquinas en paralelo ni muestra filas para asociaciones ambiguas. Si hay más de 32 terminales candidatos o más de 64 entradas en la carpeta de snapshots de un perfil, el panel muestra **Subagent scan limit reached** en lugar de presentar resultados incompletos.

#### Inspeccionar la sesión enfocada en `Activity`

Abre **Activity** junto a **Files / Changes / Issues** y enfoca un terminal remoto de Gentle Shell. La pestaña muestra sus subagentes activos, el avance de tareas y los recuentos de jobs en ejecución y recientes. No ejecuta comandos ni permite responder preguntas: reutiliza el lector de **Agents**, que también se activa cuando **Activity** está visible fuera de `Zones`. Si cambias el foco, no muestra el resultado del terminal anterior.

#### Instalar y verificar `Activity` en Windows

Desde `feat/gentle-activity-inspector`, copia estos archivos a `%USERPROFILE%\.config\herdr-app`, conservando sus rutas. Antes, guarda una copia de los archivos instalados que vas a reemplazar.

| Ruta | Archivos |
|---|---|
| `layouts/` | `my-green.json` |
| `mods/agents-green/` | `main.js`, `activity-probe.js` |
| `mods/tabs-green/` | `main.js` |
| `mods/activity-green/` | `main.js`, `model.js`, `mod.json`, `activity.svg` |

Vuelve a cargar `my-green` y selecciona el espacio de la máquina Debian en **Add machine**:

1. Abre **Activity** y cambia el foco entre dos sesiones de Gentle Shell: el panel debe seguir la sesión enfocada. Comprueba que **Files**, **Changes** e **Issues** siguen abriendo y cerrando normalmente.
2. En `Zones`, deja que el turno principal termine mientras sigue activo un subagente. Comprueba que la tarjeta permanece en **NOW**, muestra **Waiting** y vuelve a **IDLE** cuando termina el subagente.
3. Haz que una sesión muestre una pregunta controlada. La tarjeta debe pasar a **NEEDS YOU** sin mostrar el texto de la pregunta y salir de esa zona al responder, salvo que siga bloqueada por otro motivo.
4. Fuera de `Zones`, abre y cierra **Activity**. Debe actualizarse mientras está abierto y volver a mostrar solo la sesión enfocada al reabrirlo.

Si ya instalaste el layout con **Activity**, también puedes actualizar estos mods con `refresh-mod-clones.py --only agents --only tabs --only activity`. Ejecuta primero ese comando con `--dry-run` y el `--home` correspondiente; el script no instala ni reemplaza el layout.

#### El reloj mientras trabaja

Dos mecánicas, sin las cuales el contador se queda en `1s`:

1. `cx.timer.every(1000, ...)` que **sólo** redibuja si `this.loud` (algo trabajando o bloqueado). El tick
   base del mod es de 30 s: un contador en segundos con ese refresco está congelado por diseño.
2. El sello de tiempo es **pegajoso entre estados loud**: `track()` conserva `at` cuando el agente alterna
   `working ↔ blocked`, y sólo lo reinicia al pasar a inactivo. Antes se reestampaba con cada cambio.

El costo es un redibujo por segundo **sólo mientras algo trabaja**; con todo quieto no se redibuja nada.

#### El formato del reloj

`duration(ms, fine)` decide qué se ve, y el segundo argumento es el que hace la diferencia. La forma es de
cronómetro — `01:05`, `01:05:10` — y no `1m 05s`: los mismos datos en menos glifos, que es lo que importa en
una tarjeta angosta.

| Tramo | Agente loud (`01:05`) | Agente quieto (`34m`) |
|---|---|---|
| menos de 1 min | `00:00` … `00:59` | `00:00` … `00:59` |
| menos de 1 h | `01:00` … `59:59` | `1m` … `59m` |
| menos de 1 día | `01:00:00` … `23:59:59` | `1h` … `23h` |
| 1 día o más | `1d`, `2d`, … | `1d`, `2d`, … |

Tres bordes del rango, para que la tabla se pueda reproducir sin leer el código:

- **Todos los campos van rellenos a dos dígitos**, no `M:SS` ni `H:MM:SS`. Es a propósito: `1:05` a secas
  se puede leer como una hora y cinco minutos, y `01:05` ya no; la misma lógica pide `01:05:10` en vez de
  `1:05:10`. El campo de horas aparece recién cuando pasa la hora, así que `01:05` nunca es ambiguo por
  tener dos campos y `01:05:10` por tener tres.
- Todo va con `Math.floor`. El mod original usaba `Math.round` y por eso imprimía `60s` en el último medio
  segundo del primer minuto; con esta forma eso habría sido `00:60`. Los dígitos de relleno también evitan
  que el ancho baile mientras corre.
- Arriba de la hora el segundo aparece sólo en la tarjeta loud; el quieto queda en `1h`. Arriba del día el
  minuto también desaparece, en las dos: `3d`.

Los segundos existen sólo en las tarjetas loud porque son las únicas que se redibujan cada segundo: en una
quieta, el tick de 30 s mostraría `34:12` y medio minuto después `34:42`. Por eso el formato fino no llega
a `IDLE` — ahí queda `35m`, `1h`, `2d` — y por eso la tarjeta loud lo pone a **14 px** (el nombre está en
15) y la quieta en 13, en `t.dim`.

Si algún día querés segundos también en `IDLE`, el cambio no es el formato: es aflojar el tick de 1 s para
que corra aunque no haya nada loud. Mientras el tick siga condicionado a `this.loud`, mostrar segundos ahí
sería mostrar números congelados.

El reloj mide desde el último cambio de estado — el mismo `since()` que desempata el orden por prioridad —,
así que la tarjeta no lleva rúbrica de cuándo arrancó el agente, sino de cuánto lleva en lo que está haciendo.

Si un fondo no cambia, cambiá `.bg(t.surface)` por el hex literal `.bg("#0A1410")`:
`theme().surface` podría devolver un derivado en vez de tu override.

### Aviso sobre `layouts/.state/main.json`

Ese archivo guarda **dos cosas mezcladas**: la elección de tema y marco de pane, y el
estado vivo de la ventana (anchos de sidebar, alto de paneles, pestaña activa).

- Si lo copiás: recuperás además los tamaños de panel que tenía tu app cuando hiciste la copia.
  Si desde entonces redimensionaste algo, eso se pierde. No se rompe nada: Herdr lo reescribe al primer ajuste.
- Si **no** lo copiás: elegí `verde-neon-cyber` desde el selector de temas de la app
  (eso lo escribe solo) y poné a mano `radius: 2.0`, `border.width: 1.5` y `focus.width: 1.5`
  en el bloque `pane` del layout.

### Cómo volver atrás

- Elegir otro tema desde el selector de la app.
- `ctrl-alt-shift-escape` restaura layout y teclas por defecto (no se puede rebindear).
- Borrar los dos `themes/verde-neon-*.json` y quitar `"theme"` de `settings.json`.

### Qué NO está personalizado

Glow, `text-shadow`, esquinas en diagonal, scanlines y `letter-spacing` no existen en el
renderer nativo de Herdr. `shadow: sm|md|lg` existe pero es una sombra neutra, no verde.

Para fuentes decorativas (Inter, Orbitron, Playfair Display) poné los `.ttf`/`.otf` en
`herdr-app/fonts/` (o en `mods/<mod>/fonts/`) y usá el nombre de familia en `settings.json`.
`JetBrains Mono` y `Geist` ya vienen incluidos; `Segoe UI` está en Windows 11.

## Créditos

- **Herdr** y sus mods base: [herdrdev/herdr-app](https://github.com/herdrdev/herdr-app).
- **Panel de Issues**: [jankeesvw/herdr-issues](https://github.com/jankeesvw/herdr-issues), MIT, incluido sin cambios.
- **Panel Git y árbol de archivos**: [munza/herdr-mods](https://github.com/munza/herdr-mods), Apache-2.0, **no incluidos** en este repo: se instalan desde su repo.
- **Sistema de diseño**: mío (`design-system/myDESIGN.md`).
