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
| `layouts/my-green.json` | Layout propio, clonado de `main`: marco de foco de 2 px, radio 2 y los paneles de Files, Changes y GitHub conectados | Sí |
| `backgrounds/matrix-rain.png` | Lluvia de katakana que se ve detrás de los terminales gracias a `terminal_opacity` | Sí |
| `settings.json` | Activa el tema, fija las fuentes y el tamaño | Sí |
| `mods/*-green/` | Cinco clones de mods de Herdr con el sidebar en `--surface`, la rosa de gentle-shell, el modo de orden `Zones`, el botón de GitHub y la barra de estado con el sondeo de CPU, memoria y disco | Sí |
| `mods/preview-green/` | Mod propio (no es clon): el visor de imagen y HTML que abre la entrada **Ver** de `better-files`, leído siempre de la máquina del space y con caché en `data/preview-green/` | Sí |
| `mods/github/` y `mods/git/` | [herdr-github](https://github.com/alarboulletmarin/herdr-github) (MIT): panel de GitHub y diálogo de cambios. **No se incluyen acá**, se bajan de su repo; `refresh-mod-clones.py` le aplica los dos parches a `mods/github/main.js` | Sí, se bajan de su repo |
| `mods/issues/` | Retirado: el panel de [herdr-issues](https://github.com/jankeesvw/herdr-issues) que usaba este layout ya no se incluye | No |
| — (no viven acá) | [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): el árbol de archivos y el panel Git que usa el layout | Sí, se bajan de su repo |
| `refresh-mod-clones.py` | Re-clona y re-parchea los cinco mods desde el Herdr instalado, e instala el layout, los temas, `settings.json` y los mods propios `editor-green` y `preview-green` en una máquina limpia | No (es una herramienta) |
| `setup-herdr-app.py` | Instalación en un comando: clona los upstreams y copia los cuatro mods de terceros, copia el fondo Matrix, crea o fusiona la sección `mod:editor-green` de `keys.json` (con copia previa en `mod-backups/`) y termina llamando a `refresh-mod-clones.py` | No (es una herramienta) |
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
| `mods/agents-green/` | Clon del mod `agents`: fondo en `surface`, fila enfocada en `raised`, la rosa de gentle-shell, un tercer modo de orden, `Zones`, y el sondeo de subagentes de Gentle Shell (`activity-probe.js`) | Opcional — requiere el layout |
| `mods/spaces-green/` | Clon del mod `spaces`: fondo en `surface` y cada space como **tarjeta** de tres líneas — chip de color, rama con `↑/↓` y el agente que lo trabaja—, con borde de estado a la izquierda y separadores de máquina en versalitas. Activo en `raised` | Opcional — requiere el layout |
| `mods/workspace-chrome-green/` | Clon del mod `workspace-chrome`: brand (el logo de **ghosthvj**) y footer (Settings / Add machine) en `surface` | Opcional — requiere el layout |
| `mods/workspace-status-green/` | Clon del mod `workspace-status`: la barra inferior suma `CPU · Memory · Disk` del equipo del space justo después del nombre de la máquina y cierra el grupo de la izquierda con la carpeta —máquina │ carga │ rama + agentes │ carpeta, con un filete de 1 px entre grupos—, refrescado cada 5 s. Solo el hint de la paleta queda a la derecha | Opcional — requiere el layout |
| — (no incluidos) | Mods de terceros [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): árbol de archivos y panel Git. No se copian acá, se instalan desde su repo | Opcional — requiere el layout, ver abajo |
| `mods/tabs-green/` | Clon del mod `tabs`: agrega el botón **GitHub** después de `Changes` y antes de los controles de ventana, reusando el ícono del mod upstream | Opcional — requiere el layout |
| `mods/preview-green/` | Mod propio: el visor de imagen y HTML que abre la entrada **Ver** de `better-files`; los tres archivos del mod viajan en el grupo `preview` del bundle del instalador | Opcional — ver «El mod preview-green» |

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

### El brand del sidebar: el logo de ghosthvj

El header del sidebar traía el ícono cuadrado de Herdr y la palabra `Herdr`. Ahora trae el wordmark de
**ghosthvj** —`ghost` en menta `#D7FFE8`, el fantasma y `hvj` en verde neón `#39FF14`— que ya incluye el
nombre, así que el texto se fue: una sola pieza en lugar de ícono + palabra.

```js
// mods/workspace-chrome-green/main.js:50
.child(image("mods/workspace-chrome-green/ghosthvj.svg").w(177).h(41))
```

Tres decisiones que no son obvias:

- **`image()`, no `svg()`.** En gpui-kit, `svg()` es una máscara que se tiñe con `text_color`: un solo
  color. `image()` conserva los colores del archivo, y además acepta SVG. Por eso el wordmark va con
  `image()` y sin `text_color` (si le ponés uno, lo tiñe entero).
- **SVG, no el PNG `logo-800.png`.** El mismo arte en vector: se ve igual a cualquier DPI y, sobre todo,
  el archivo del clon puede ser **texto**, que es lo único que `EXTRA_FILES` sabe escribir en cada
  refresh. Un PNG en `mods/workspace-chrome-green/` haría que `refresh-mod-clones.py` se **niegue** a
  reescribir el clon: `the existing clone has files this run would drop`.
- **177×41.** El arte es 4.31:1 (10200.52 × 2367.12 de `viewBox`), y `w`/`h` se escriben explícitos
  porque el renderer **no** respeta la proporción: estira al rectángulo que le des. Por eso el ancho es
  `alto × 4.31`; cualquier otro par deforma el wordmark (160×50, por ejemplo, lo comprime 26% a lo ancho y
  las letras quedan altas y angostas).

  De dónde sale el techo, con la fila de `brand` a **46 px** (`layouts/my-green.json`) y un sidebar de 268:

  | Límite | Cuenta | Techo |
  |---|---|---|
  | alto | fila de 46 px menos aire | ~42 |
  | ancho (Windows/Linux) | 268 − 14 `pl` − 10 `pr` − 26 − 26 botones − 2 gaps de 4 | 184 → alto 42 |
  | ancho (macOS) | ídem pero `pl(76)` por los semáforos | 122 → alto 28 |

  177×41 (ratio 4.32, 0.2% del original) deja 7 px de aire horizontal y 2.5 px arriba y abajo. Más grande
  que eso no es cuestión de px: pide sacar los botones de búsqueda y de riel de la fila, o ensanchar el
  sidebar. En el riel (sidebar < 160 px) la fila no se dibuja: la maneja `narrow()`.

Las dos piezas viven en dos lugares y tienen que coincidir:

| Qué | Dónde |
|---|---|
| El arte | `mods/workspace-chrome-green/ghosthvj.svg` y el bloque `EXTRA_FILES["workspace-chrome"]` |
| La sustitución | la regla `h_flex().flex_1().gap(8)…child("Herdr")` en `RULES["workspace-chrome"]` |

El refresh reescribe `main.js` desde upstream + reglas, así que editar el clon a mano **no alcanza**: la
regla es lo que hace que el logo sobreviva. Para volver al brand original, borrá la regla y el `EXTRA_FILES`
y dejá que el refresh repinte la línea de upstream.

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

**Instalación:** `setup-herdr-app.py` clona el repo y copia las dos carpetas dentro de
`mods/` en el home de Herdr — una carpeta ya presente se deja tal cual, porque el
instalador la parchea —. A mano: clonar el repo y copiar esas dos carpetas, o pedirle al
agente de Herdr que agregue cada una por su URL, que es el método que documenta el propio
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

**Los accesos Edit y Ver (`editor-green` / `preview-green`).** El árbol monta un visor de sólo lectura en el panel central: un
clic en un archivo abre la vista previa, y eso queda **byte a byte como lo trae el upstream**. El
complemento es que ese visor se pueda editar —eso lo presta el mod del editor— y se pueda ver como
imagen o HTML —eso lo presta el visor—. Además de los botones en la
barra, el menú contextual del archivo gana sus propias entradas con las mismas acciones, así que se
edita y se ve desde cualquiera de los dos lugares: `refresh-mod-clones` —en la corrida normal, o con
`--only better-files`, que parchea todos los archivos del mod— añade **cuatro accesos**: los botones
**Edit** y **Ver** a la barra de acciones del visor, dentro de `viewerActions()`, y las entradas
**Edit** y **Ver** en el menú contextual del archivo (`menuItems(target)`), después de «Open in new
tab». Los Edit abren el archivo en una pestaña nueva con `tab.new` apuntando a `editor-green`, con
`on` con la máquina del space (o del visor si no hay), y los Ver abren lo mismo apuntando a
`preview-green`:

```js
run("tab.new", {
  space: this.viewerEntry()?.space ?? this.viewerSpace,
  name: baseName(file.path),
  mod: "editor-green",
  props: { file: file.path, on: file.on ?? null },
})
```

El parche va sobre dos archivos de `better-files`, con tres reglas cada uno:

1. la línea de import de `herdr`, que gana `run` (ambos accesos emiten `run`), en cada archivo (`views/
   viewer.js` y `views/context-menu.js`). Es **independiente de la versión** del mod: no busca una lista
   exacta de nombres —upstream 1.7.0 importa `readTextFile, setShared, shared, theme, window` y una
   instalación 1.5.1 importa `appHome, exec, focused, …`—, sino que encuentra la línea que sea
   `import { … } from "herdr";`, mete `run` en la lista que ya tenga y la reordena alfabéticamente sin
   distinguir mayúsculas, así que re-aplicar es un no-op y la diferencia es una palabra. Si el archivo
   no tiene ninguna línea así —o tiene más de una—, es una forma que no se adivina: se avisa con la
   regla y el archivo queda sin tocar (con la corrida en código 0).
2. En `views/viewer.js`, la última cadena de la barra de acciones, `      .when(editors.length > 0, (el) =>`,
   verificada única en el upstream 1.7.0 (y ASCII), que recibe antes de sí misma los **dos `TextButton`**:
   el de **Edit** (`id: "viewer-edit"`, `label: "Edit"`), con el `run("tab.new")` de arriba, y el de
   **Ver** (`id: "viewer-preview"`, `label: "Ver"`), el mismo bloque con `mod: "preview-green"`. Los
   dos comparten esa misma ancla y cada regla lleva su propio reemplazo, Edit primero; la propia
   cadena va al final de cada reemplazo, así que la estructura del archivo queda como estaba y los
   botones se meten entre los controles de la vista y la lista de editores externos.
3. En `views/context-menu.js`, el menú es una lista de literales en `menuItems(target)`, con el
   archivo en alcance dos líneas arriba
   (`const file = { path: target.path, root: target.root, on: target.on };`). El primero es
   `        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },`,
   una línea única verificada en upstream 1.7.0 (y ASCII), y después de ella entran las dos
   entradas nuevas: la de **Edit** (`id: "edit"`, `label: "Edit"`), que emite
   `tab.new` hacia `editor-green` —el nombre
   del tab se calcula inline sobre la ruta (`file.path.split("/").pop()` —el menú no trae helper de
   `baseName`, y la entrada no depende de uno— y `on` lleva la máquina del archivo o null)—, y la de
   **Ver** (`id: "preview"`, `label: "Ver"`), el mismo bloque apuntando a `preview-green`, que queda
   entre «Open in new tab» y Edit. Las dos comparten la ancla con la entrada de Edit y la línea ancla
   va al principio de cada reemplazo, así que la lista queda como la escribió upstream, y los
   marcadores `id: "edit"` y `id: "preview"` no aparecen en ninguna versión conocida del upstream,
   así que mirar el marcador primero mantiene en no-op una re-corrida.

La detección de «ya está» son dos miradas distintas, por archivo: la del import mira si `run` ya está
en la lista de nombres (re-aplicar no toca el archivo), y las de los inserts miran el marcador
(`id: "viewer-edit"`, `id: "viewer-preview"`, `id: "edit"`, `id: "preview"`) primero, así que el
reemplazo —que contiene a su propia ancla— no puede duplicarse. Los accesos **Ver** comparten ancla
con los de **Edit** y ninguno de sus marcadores existe en el upstream: mirar el marcador primero es
lo que los hace idempotentes — el ancla sola no alcanzaría, porque los cuatro reemplazos parten de la
misma línea —; al escribir se guarda la copia previa en `mod-backups/viewer.js.bak-*` y
`mod-backups/context-menu.js.bak-*` y se verifica con `node --check`. Cada archivo del mod es una
pieza independiente: los dos se parchean en cualquier corrida que pida `better-files` —la normal o
`--only better-files`—, y si uno falta pero el mod está instalado (una versión de `better-files`
más vieja puede traer archivos de menos), ese archivo es un aviso (amarillo) sin fallar la corrida,
y el otro se parchea igual. Si `better-files` no está instalado, es opcional: se reporta y
la corrida sigue con código 0. Si el upstream mueve o reescribe una ancla —o deja de traer una línea de
import de `herdr` reconocible— **avisa con la regla que dejó de matchear y deja el archivo sin tocar**
(no adivina dónde insertar): el árbol y la vista previa siguen funcionando de upstream, sólo falta el
acceso, y se revisa el archivo nuevo de upstream para actualizar la regla. El mod sigue sin vendorarse
acá: los tests llevan tres extractos (`tests/fixtures/better-files/viewer.excerpt.js` y
`context-menu.excerpt.js` para la forma de upstream 1.7.0 y `viewer-1.5.1.excerpt.js` para la forma
1.5.1 que motivó el parche version-independent, con la cabecera de licencia Apache-2.0 / munza).

### Los mods `github` y `git` (terceros, con un parche de claves)

Son dos mods de [`alarboulletmarin/herdr-github`](https://github.com/alarboulletmarin/herdr-github) (MIT) que
**este repo no incluye**: se descargan de su upstream, y sobre esa copia van **dos parches locales**
descritos abajo. No hay que aplicarlos a mano: `refresh-mod-clones.py` —en la corrida normal, o con
`--only github`— los re-aplica sobre `mods/github/main.js`. Viven en `.gitignore`, igual que los de
`munza/herdr-mods`.

`mods/github` es el panel: issues, pull requests con draft/review/checks, CI con re-ejecución, milestones,
projects, repos y briefs para agentes. `mods/git` es el diálogo de cambios: stage por archivo, carpeta o hunk,
commit, amend, fetch/pull/push, stash e historial.

Del tercer mod del upstream, `tabs-github`, **no se copió nada**: su bloque `tabs` reemplazaría `tabs-green` y con él el paso `chrome → surface`. El botón de GitHub vive en `tabs-green`.

**El parche.** El upstream guarda en `localStorage` la clave `spaces` con un slug por space, y `repos` con un slug por repo. El mod `issues` hoy retirado ya usaba `spaces`, pero guardando `{repo, on}`, y esas dos formas no se leen entre sí: con las dos instaladas, la última en escribir dejaba a la otra con un panel vacío. Por eso `mods/github/main.js` lee y escribe `github.spaces` y `github.repos` en lugar de `spaces` y `repos`. Son las cuatro apariciones de `remembered("spaces")`, `remembered("repos")`, `keep("spaces"` y `keep("repos"`.

**El segundo parche, en `follow()`.** El upstream devolvía antes de leer el remoto cuando el space tenía máquina
(`if (!cwd || on) return`), así que un terminal en WSL o en otra máquina quedaba siempre en "No repository".
`repoOf(cwd, on)` ya pasaba `on` a `exec`, así que la condición ahora es `if (!cwd) return`. Está reportado
upstream en [alarboulletmarin/herdr-github#6](https://github.com/alarboulletmarin/herdr-github/pull/6), que
incluye su propio test, y el refresco lo aplica.

Si volvés a copiar el upstream, no hace falta re-aplicar nada a mano: corran `refresh-mod-clones.py`
(o `--only github`) y los dos parches vuelven a su lugar. Es idempotente:

- si el parche ya está —por una pasada anterior, o porque el upstream fusiona #6— lo reporta como ya
  presente (`already there`) y no escribe nada;
- si `mods/github/main.js` no está instalado, lo reporta como opcional y la corrida sigue con código 0;
- si el upstream reestructuró el código y el parche ya no matchea, avisa con el nombre del parche y deja
  el archivo como está (no adivina dónde insertarlo), sin fallar la corrida;
- al escribir guarda la copia previa en `mod-backups/` con la misma convención que los assets
  (y respeta `--no-backup` y `--dry-run` igual que ellos), y verifica el resultado con `node --check`.

**Cómo queda conectado.**

- El stack `panel-body` de `layouts/my-green.json` tiene tres hijos: `files`, `changes` y `github`.
- `mods/tabs-green/main.js` guarda `"github"` en la lista `enabled` (sin eso, `syncPanel()` cerraría el panel
  solo en el siguiente render) y un `.when(Boolean(find(root, "github")), …)` con el botón: **que el layout
  tenga el bloque**, no una preferencia guardada.
- El ícono se lee de `mods/github/icons/github.svg`, el mismo criterio con el que la barra ya lee
  `mods/files/file.svg` y `mods/changes/changes.svg`. Por eso `tabs-green` no gana ningún archivo nuevo y
  `refresh-mod-clones.py` no cambia de reglas: su bundle sigue igual, sólo con el `main.js` regenerado.
- `mods/git` **no tiene bloque en el layout**: `mods/github/actions.js` lo abre como overlay
  (`openOverlay({ mod: "git", … })`). La pestaña Changes sigue siendo `better-changes`.

**Lo que sí y no hace `refresh-mod-clones.py`.** El script re-aplica los dos parches sobre
`mods/github/main.js` (ver arriba), pero no descarga ni actualiza esta carpeta ni `mods/git`: sigue la
copia del upstream que bajaste, y si el panel cambia de forma, el parche queda reportado como aviso y
toca mirar el upstream a mano. La conducta descrita en Mantenimiento rige sólo para el set `-green`:
si ese upstream cambia, toca recopiarlo a mano.

**Para volver atrás:** sacar el hijo `github` de `panel-body`, el `"github"` del bucle `for (const id of
["github"])` y el `.when(…)` del botón en `mods/tabs-green/main.js`, y ajustar en consecuencia la prueba
que cubre el panel lateral (`mods/tabs-green/layout.test.mjs`); después, correr
`python3 tools/sync-refresh-bundle.py` para regenerar el bundle y `python3 -m unittest discover -s tests`.
Los mods `github` y `git` no se tocan al volver atrás: se borran o se dejan, porque un mod sin bloque en
el layout es inerte.

### El mod `editor-green`: un archivo en una pestaña

Mod propio (`mods/editor-green/`), no un clon de Herdr: abre **un archivo por pestaña** en el
editor nativo de la app, marca los cambios sin guardar y los guarda —en la máquina de esta
ventana o en la del space— con `Ctrl/Cmd+S`, releyendo y comparando antes de escribir, con
aviso de éxito y de error por `notify`. No tiene pestañas internas; la pestaña se cierra como
cualquier otra.

Se abre desde la shell, o desde cualquier mod, con `tab.new`:

```
herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path"}}'
herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path","on":"dev-machine"}}'
```

`on` es una máquina de `hc machine ls`; sin él (o con `on: null`) el archivo es de esta
computadora. La pestaña se llama como el archivo. **Sin props** el mod muestra un campo de
ruta: se escribe una y con Enter abre otra pestaña con ese archivo (de nuevo `tab.new`, con
`on` de la pestaña actual si no se escribió otro). Las rutas recientes quedan en
`shared("editor.recent")` para reabrirlas con un clic.

Las teclas **sólo llegan de `keys.json`**: un mod no auto-registra atajos, los declara la app
en su `keys.json` por sección `mod:<nombre>` y el mod los recibe por `nextCommand()`.
`refresh-mod-clones.py` sigue sin tocar ese archivo — no lo crea, ni lo edita, ni lo
fusiona —; el que lo deja listo es `setup-herdr-app.py`: crea el archivo con la sección si
no existe, o fusiona sólo esa sección conservando todas las demás, con copia previa en
`mod-backups/keys.json.bak-<stamp>` (si el archivo no parsea como JSON, no escribe nada).
La sección a mano es:

```json
"mod:editor-green": { "ctrl-s": "editor-green.save", "ctrl-r": "editor-green.reload", "cmd-s": "editor-green.save", "cmd-r": "editor-green.reload" }
```

(`cmd-s`/`cmd-r` van al lado de `ctrl-s`/`ctrl-r` en macOS.) `save` y `reload` los normaliza
el mod antes de decidir —toma lo que sigue al último `.` o `:`—, así que si la app deletrea
la acción `editor.save` o `editor-green.save` también llega como guardar; `reload` descarta
a propósito los cambios sin guardar y relee el archivo, la salida de una guarda rechazada.

El guardado tiene tres caminos y límites medidos, no supuestos:

- **Local**: `writeTextFile(path, text, expected)` compara `expected` contra el texto actual
  del archivo antes de escribir; si otra herramienta lo cambió por fuera, la guarda se niega
  con aviso y el archivo queda intacto — se relee con `Ctrl/Cmd+R` y se decide.
- **Remoto**: ninguna API de archivo escribe con `on`, así que el guardado re-lee y compara en
  la máquina remota, y después escribe el texto en base64 dentro de un `mktemp` junto al
  destino que `mv -f` reemplaza en un rename atómico, reponiendo el modo del archivo (un
  `0755` sigue siendo `0755`), siguiendo symlinks en vez de reemplazarlos.
- **Techos**: el límite de lectura es **1 MiB contado en bytes** (no caracteres: un archivo
  con acentos puede pasar el límite con menos de 1 M de letras); lo que exceda abre **sólo
  lectura**, con aviso. Una guarda de texto que creció más de eso también se niega. La guarda
  remota lleva el texto en `argv`, y su techo es **360 KiB de UTF-8** por guardado — más
  grande se reporta como `too-large-remote` y no se escribe nada. Un archivo binario
  (no se decodifica a texto por completo) queda **sólo lectura**.

El instalador lo lleva como grupo de assets `editor` (ver abajo): los tres archivos —
`main.js`, `mod.json` e `index.js`— se copian tal cual escrito al home en las mismas rutas
relativas, y `main.test.mjs` **nunca** sale del checkout: es del repo, no de Herdr.

### El mod `preview-green`: la imagen o el HTML de un archivo, en su pestaña

Mod propio (`mods/preview-green/`), hermano del editor: abre **un archivo por pestaña** como imagen o
como HTML, siempre leído de la máquina del space. No tiene entrada propia en la interfaz: la pestaña
nace de la entrada **Ver** que el parche de `better-files` añade a la fila y a la barra del visor, o
de un `tab.new` con `props { file, on }`. La máquina la elige la misma escalera del editor: la `on` de
los props gana, después la del space de la pestaña, y si no hay, esta computadora — en ese último caso
la lectura corre con el shell de ese equipo —`sh`, o `powershell.exe` en Windows— porque el runtime
de mods no tiene `fs`. `mod.json` es
`{ "place": "none", "title": "Preview" }`: el mod no aparece en ningún panel, sólo en pestañas.

El tipo de archivo lo decide la extensión, y cada uno abre en su modo:

| Archivo | Modos | Qué muestra |
|---|---|---|
| `png`, `jpg`, `jpeg`, `gif`, `webp` | Imagen | La imagen a su tamaño natural, escalada a la caja de la pestaña |
| `svg` | Imagen / Ver código | La imagen, y el botón **Ver código** pasa a su markup con colores de sintaxis |
| `html`, `htm`, `xhtml` | Estructura / Página / Fuente | **Estructura** dibuja el documento con `TextView.html`; **Página** lo dibuja con el navegador de la máquina del archivo y lo muestra como imagen; **Fuente** muestra el markup con colores |
| cualquier otra | ninguno | Una frase que nombra el archivo y manda a **Edit** en la misma fila |

**Transporte remoto.** Remoto, los bytes viajan por `exec("sh", …, { on })` y el texto por
`readTextFile(path, { on })`; nada busca el archivo en el equipo donde corre la app — ahí sólo se
dibuja. Los pedazos existen porque `hc exec` acota su stdout a 8 MiB y base64 infla 4/3: una foto de
6 MB no entra en una sola llamada. Cada `exec` lee **2.000.000 de bytes** con este script, que viaja
como constante dentro del mod:

```sh
p=$1; start=$2; count=$3
[ -e "$p" ] || exit 44
tail -c +$((start+1)) "$p" | head -c "$count" | base64 | tr -d '\n'
```

Sin `base64 -w0`, que BSD/macOS no tienen: `tr -d '\n'` aplana la salida. Los pedazos se decodifican
con `atob` —o con el decodificador propio del mod cuando el sandbox no lo trae—, se concatenan y se
escriben una vez: `writeTextFile` deja el base64 en pedazos de 1.000.000 de caracteres y un solo
comando del shell los une, decodifica a un `.tmp` y renombra, para que nunca quede medio archivo
donde va la imagen. El tamaño y el `mtime` se
consultan en la misma llamada de `sh` — `stat -c "%s %Y"`, con la forma BSD `stat -f "%z %m"` como
segunda —, porque la clave de caché necesita ambos y el tope necesita el tamaño antes de bajar un
byte. La salida 44 es la de un archivo que no está, y el cuerpo lo dice. El SVG es texto: va entero por
`readTextFile`, sin pedazos, y se cachea tal cual.

**La caché.** Vive en `<appHome>/data/preview-green/` y su clave es
`FNV-1a(máquina, ruta, mtime, tamaño)` y el tamaño en hex, con los campos separados por NUL para que
ninguno se mezcle con el siguiente; un render de **Página** pliega además el **modo y el viewport**
en el mismo hash, porque una página no es la imagen del mismo path y dos viewports son dos imágenes
distintas — así una página no se pisa con la imagen de la misma ruta, y una página cacheada se
dibuja sin llamar al navegador. El hash es propio y no `sha256` porque el runtime no expone
`crypto`: para una clave de caché alcanza, y la prueba fija que cada campo la cambie. Un archivo sin cambios se dibuja desde la caché sin bajar un byte;
un `mtime` nuevo vuelve a bajarlo. Se poda a **200 archivos / 500 MB**, primero los más viejos. Vive
en `data/` y no en `mods/` a propósito: una escritura bajo `mods/` recarga el mod.

**El tamaño natural.** `image()` estira el rectángulo que recibe y la API de mods no tiene
`object_fit`, así que el tamaño se lee del header — PNG IHDR, GIF, el primer marcador SOFn del JPEG,
WebP en sus tres codecs (VP8/VP8L/VP8X), y para el SVG su `width`/`height` o su `viewBox` — y la
imagen se escala a una caja nominal de 900×640 con **una sola escala para los dos ejes**, sin pasar de
1:1: eso es lo que evita deformar una foto de 3000×2000. Un tamaño que no se puede leer no se dibuja:
mejor la frase de `unknown-format` que una imagen estirada. Una página de **Página** se ajusta
distinto: por ancho, contra el **alto del viewport elegido** — el de 1200×2000 entra a **900×1500** — y no
contra la caja de foto de 900×640, que la habría dejado a escala 0,32, ilegible; lo que sobra del
dibujo se ve scrolleando.

**Los modos del HTML.** **Estructura** usa el `TextView.html` de Herdr — el render de texto
enriquecido: títulos, listas, tablas, links — dentro de una zona de scroll, con una línea que avisa
que el CSS no se dibuja y adónde está la página fiel — un clic a **Página** cuando esa máquina tiene
navegador, y la razón por la que no se ofrece cuando no; **Fuente** muestra el mismo texto con colores de sintaxis en un `EditorState`
con `readonly: true` — rechaza ediciones; selección y copia siguen — y sin ningún camino de guardado
en el mod. El editor read-only es deliberado y es la respuesta a "por qué un editor para ver": es la
única API del kit que pinta código con los colores del tema — `TextView` pinta a mano sólo rangos de
Markdown —, y `readonly` es lo que lo vuelve visor. El SVG comparte esa misma vista de código con su
botón **Ver código**.

**El modo Página.** Un HTML puede abrir directo en **Página**: un navegador sin cabeza, **en la
máquina donde vive el archivo** — nunca en el equipo donde corre la app, que no ve sus assets y no
debe lanzar navegadores —, dibuja el documento con su CSS, su JS y sus fuentes a un viewport elegido —ancho **1200 · 900 · 420**, alto
**2000 · 4000**— y deja un PNG que vuelve por el mismo transporte en pedazos que una imagen. El
navegador se busca **una vez por apertura**, con una llamada de `sh` y esta escalera: `$CHROME_PATH`
—nombre o ruta completa— primero, y después el primero que `command -v` encuentre de `chromium`,
`chromium-browser`, `google-chrome`, `google-chrome-stable`, `microsoft-edge` y `brave-browser`; si
no hay ninguno, la salida es **45**. Esa respuesta decide el modo por defecto: **Página** cuando la
máquina tiene navegador, **Estructura** cuando no — y siempre Estructura para un archivo en el
propio equipo de la app, al que nunca se le pregunta por navegadores.

El render corre en esa misma máquina con este script, que viaja como constante dentro del mod:

```sh
d=$1; out=$2; page=$3; w=$4; h=$5; url=$6
[ -e "$page" ] || exit 44
b=
for c in "$CHROME_PATH" chromium chromium-browser google-chrome google-chrome-stable microsoft-edge brave-browser; do
  [ -n "$c" ] || continue
  b=$(command -v "$c" 2>/dev/null) || continue
  [ -n "$b" ] && break
done
[ -n "$b" ] || exit 45
prof=$(mktemp -d "$d/pgprof.XXXXXX") || exit 73
rm -f "$out"
set -- "$b" --headless=new --disable-gpu --hide-scrollbars --no-first-run \
  --no-default-browser-check --allow-file-access-from-files \
  --user-data-dir="$prof" --virtual-time-budget=5000 \
  --window-size="$w,$h" --screenshot="$out" "$url"
if command -v timeout >/dev/null 2>&1; then
  timeout 60 "$@"
else
  "$@"
fi
status=$?
rm -rf "$prof"
[ -s "$out" ] && exit 0
rm -f "$out"
[ "$status" = 124 ] && exit 72
exit 71
```

La escalera se re-chequea acá en vez de confiar en la respuesta de hace un momento. El perfil es
fresco — `mktemp -d` bajo `/tmp`, nunca el del usuario — y se borra **en la misma llamada** en todos
los caminos. La URL `file://` llega ya percent-encodeada desde el mod — `encodeURI` en JS, con `#` y
`?` escapados a mano —, porque el shell nunca arma la URL: un camino con espacios, acentos, `#` o
`?` sobrevive. Y `--allow-file-access-from-files` es lo que deja leer los assets locales sin
servidor ni puerto — no hay ningún `python3 -m http.server` de por medio.

Cada salida tiene su frase en el cuerpo, y la frase ofrece **Estructura** como lectura alternativa:
**44** archivo ausente, **45** sin navegador — el caso en que Página ni se ofrece —, **71** el
navegador corrió y no produjo imagen, **72** el render pasó el `timeout` de 60 s, **73** no se pudo
crear el perfil temporal. Un render fallido no deja PNG atrás.

#### Refrescar, ancho y zoom

**El seguimiento del archivo (S11).** Mientras la pestaña de un HTML está abierta —en cualquiera de
sus modos—, un temporizador da **un `stat` cada 5 segundos** (`FOLLOW_TICK = 5000`) a la máquina donde
vive el archivo, por el mismo transporte de shell que la lectura (`sh`, o PowerShell en el propio
equipo de la app). Si cambió el **tamaño o el `mtime`** desde el último `stat` conocido, la pestaña
recarga **en el lugar** (`inPlace`): relee el texto en **Estructura**/**Fuente** o vuelve a llamar al
navegador en **Página**, conservando el modo y dejando en pantalla lo viejo hasta que lo nuevo llega —
nada se resetea al estado de la apertura. El botón **Refrescar** fuerza esa misma recarga sin esperar
el tick, y la barra lo dice con sus chips: `siguiendo` mientras la pestaña mira el archivo,
`desactualizado` cuando lo que se ve es más viejo que el archivo — un `stat` que falla se dice con el
chip, no con una notificación por tick. Un archivo que ya pasó el tope de texto no entra acá: el
seguimiento no tiene un último `stat` contra el cual comparar, así que la pantalla queda como está
hasta que **Refrescar** repite el intento. Cerrar la pestaña para el temporizador, y el tick no corre
tampoco sobre una lectura en curso.

**El viewport elegido (S12).** El 1200×2000 fijo se volvió una elección: **ancho 1200 · 900 · 420,
alto 2000 · 4000**. La elección va en los presets (`PAGE_WIDTHS`/`PAGE_HEIGHTS`), pliega en la
**clave de caché** — dos viewports son dos capturas distintas, así que cambiarla re-dibuja sola — y se
recuerda en `shared("preview-green.viewport")` para la próxima apertura, leída a la defensiva: un
host sin `shared()` (o un valor que no pudo venir de acá) vuelve al 1200×2000 por defecto, y un valor
recordado que ya no calce se ajusta al **preset más cercano** al leerlo. Es lo que evita que un
artboard de 380 px flote en un viewport de 1200 — con **420**, la captura lo toma entero.

**El zoom (S12).** Toda imagen —Imagen, SVG y también **Página**— tiene **Ajustar** (lo de antes),
**1:1** y los pasos **− / +** de la escalera **0,5 · 0,75 · 1 · 1,25 · 1,5 · 2** (`ZOOM_STEPS`), con el
porcentaje en la barra. La regla de dibujo es `drawnSize`: en **Ajustar** la imagen entra entera en su
dibujo (la caja de foto de 900×640, o para una página el ancho de la caja contra el alto del viewport)
sin agrandar — nunca pasa de 1:1 —; en un paso de zoom el dibujo es el **tamaño natural × una sola
escala**, así que nunca se deforma y no hay segunda captura: el zoom re-dibuja el PNG que ya está.
Un artboard de **420** se ve a 420 en **Ajustar**; para llenar la pestaña hay que subir el zoom — el
paso **2×** lo deja en **840**.

**Límites y fallos.** 2 MB por pedazo, **50 MB por archivo** de imagen — rechazado antes de bajar un
byte, con su tamaño nombrado — y **1 MiB de texto** para un HTML (el tope propio de `readTextFile`).
Cada fallo nombra su causa en el cuerpo, nunca un panel vacío: el archivo no está (exit 44), la
máquina no pudo correr el script — sin `sh` o inalcanzable —, un pedazo falló, el header no se
entendió, el archivo pasó el tope, o el texto trae bytes NUL y es binario. Página suma los suyos: la imagen es
**la primera franja de la página** — del alto elegido, 2000 o 4000 px; una más larga sigue debajo de
la imagen, y la franja bajo la barra lo dice —, una página que pide datos con `fetch()` en runtime puede dibujarse vacía
porque no hay servidor, y en una máquina sin `timeout` el render corre sin tope de tiempo.

**Qué no hace.** `bmp`, `ico`, `tiff` y PDF quedan fuera, cubiertos por la frase de «no es imagen ni
HTML» que manda a Edit. La máquina remota necesita `sh`. Página tampoco levanta servidor: por eso
una página que pide datos en runtime puede dibujarse vacía — para leerla está Estructura. Como con
el editor, acá no hay host de Herdr: la conducta la sostienen los tests de node del mod (`node
--test mods/preview-green/`), que incluyen un caso con navegador real, y queda por verificar en la
máquina del usuario.

**Instalación.** Grupo de assets `preview` del bundle del instalador: los tres archivos del mod —
`main.js`, `mod.json` e `index.js`— se copian tal cual al home, `--only preview` funciona en un home
limpio, y el repo conserva `main.test.mjs`, que nunca se instala.

### Mantenimiento: `refresh-mod-clones.py`

`mods/agents`, `mods/spaces` y `mods/workspace-chrome` son de Herdr y **se reemplazan enteros en cada
arranque y en cada actualización de la app**. Los clones `-green/` son tuyos y no se tocan, lo cual
tiene una contrapartida: **tampoco reciben las mejoras de Herdr**. Con el tiempo el sidebar puede
quedar con comportamiento viejo respecto del resto de la interfaz.

Puedes ejecutar `refresh-mod-clones.py` como archivo único, sin clonar el repositorio. El script vuelve a generar cada clon a partir del mod de Herdr instalado. Para Agents y Tabs, usa las referencias versionadas de Herdr App v0.1.16 y las personalizaciones incluidas en el script. Si un bloque no coincide de forma inequívoca en tu instalación, se detiene sin sustituir el clon.
Si mantienes este repositorio y cambias un mod personalizado —un clon o los propios `editor-green` y
`preview-green`— o sus referencias, ejecuta `python3 tools/sync-refresh-bundle.py` antes de publicar el script para actualizar los recursos incluidos. Después de tocar cualquiera de los dos mods, el `--check` es obligatorio: `python3 tools/sync-refresh-bundle.py --check` comprueba que el bundle los lleve sincronizados sin escribir.

```
python refresh-mod-clones.py --dry-run      # qué haría, sin escribir
python refresh-mod-clones.py                # aplicar
python refresh-mod-clones.py --home C:\Users\tu-usuario\.config\herdr-app
python refresh-mod-clones.py --only spaces  # un mod solo (repetible)
python refresh-mod-clones.py --only agents --only tabs --dry-run
python refresh-mod-clones.py --only layout  # sólo el layout my-green (o themes, settings, editor o preview)
python refresh-mod-clones.py --only editor  # sólo el mod del editor; funciona en un home limpio
python refresh-mod-clones.py --only preview # sólo el visor; funciona en un home limpio
python refresh-mod-clones.py --force        # reemplaza los archivos propios que difieren
```

Además de los clones, el script instala los archivos propios incluidos en su bundle:
`layouts/my-green.json`, los dos temas `themes/verde-neon-*.json`, `settings.json` y —como
grupos a parte— los tres del mod del editor (`mods/editor-green/main.js`, `mod.json` e
`index.js`) y los tres del visor (`mods/preview-green/main.js`, `mod.json` e `index.js`; el repo
conserva el `main.test.mjs` de cada uno; nunca se instala). Los grupos `editor` y `preview` funcionan
en un home limpio: `--only editor` crea `mods/editor-green/` —y `--only preview`, `mods/preview-green/`— sin que exista un directorio `mods/`. Cuando
el archivo no existe, lo escribe y lo reporta como **creado**; cuando ya
coincide byte a byte con el que trae el script, no escribe nada (**up to date**); cuando difiere,
lo reporta y no lo reemplaza: esos son archivos que se editan a mano, y por defecto nunca se
sobreescriben. `--force` es la única forma de reemplazar un archivo que difiere, y antes
mueve el anterior a `mod-backups/` (igual que con los clones: la convención de backups y la poda
de los 3 más recientes por archivo son las mismas). `--dry-run` reporta todas estas decisiones sin
escribir nada, tampoco los backups. Con `--only layout`, `--only themes`, `--only settings`,
`--only editor` o `--only preview` se instala sólo el grupo nombrado (un `--only` con nombres de mods
no instala archivos propios; la corrida normal —como `--only editor` o `--only preview`— sí instala
los dos mods propios).
Por fuera de ese bundle, `--only github` —o la corrida normal— re-aplica los dos parches de
[`alarboulletmarin/herdr-github`](https://github.com/alarboulletmarin/herdr-github) sobre
`mods/github/main.js` cuando el mod está instalado: cada parche se aplica, se reporta como ya
presente o —si el upstream cambió la forma del código— queda avisado sin escribir nada. La copia
previa va a `mod-backups/main.js.bak-*` y el detalle está en la sección de los mods
github y git de más arriba. Lo mismo, en su propia sección, vale para `--only better-files` y los accesos
**Edit** y **Ver** que se le añaden al código de archivos (`better-files`, de `munza/herdr-mods`: dos archivos,
`views/viewer.js` y `views/context-menu.js`, tres reglas cada uno: la del import y las de los dos
accesos). Los dos son instalaciones de archivo
único como las de los assets, con una diferencia: si algún clon de la corrida rechaza sus
reglas, los parches externos quedan **deliberadamente sin escribir** — el home no queda a
medias — y se reportan como `blocked (nothing written; a clone refused, re-run when it
applies)` en lugar de `patched`. Se vuelve a correr el instalador cuando el clon aplique, o
se escriben por su cuenta con `--only github` o `--only better-files`, que no dependen de
ningún clon.

Lo que el script **no** instala, ni con `--force` ni con `--only`: el fondo Matrix
(`backgrounds/matrix-rain.png`) y los cuatro mods de terceros — `mods/github`, `mods/git`,
`better-files` y `better-changes` —, una decisión a propósito: el instalador es un solo
archivo sin red. Todo eso lo trae `setup-herdr-app.py`, que clona los upstreams, escribe
las carpetas que falten, copia el fondo y termina llamando a este script (ver
[README](../README.md)); sin él, siguen copiados o descargados a mano.

`--dry-run` valida las reglas, la sintaxis y los archivos que se perderían sin escribir en el home de Herdr. Al aplicar, un fallo de reemplazo restaura los clones de la misma ejecución; si la restauración también falla, el script informa dónde quedó la copia recuperable. Un clon que coincide en todos sus archivos no se vuelve a escribir. Los archivos que Herdr genera dentro de cada mod (`gpui-kit.d.ts`, `herdr.d.ts`, `jsconfig.json`) se conservan y no cuentan como diferencias. Tampoco cuentan los permisos POSIX: en una unidad de Windows montada desde WSL no se conservan, y comparar solo el contenido mantiene la segunda ejecución en `already matches`. `--no-backup` no guarda copias después de una actualización exitosa, pero conserva los originales mientras se pueda necesitar restaurarlos.

Con colores cuando la salida es un terminal (y texto plano si se redirige, o con `--no-color` / `NO_COLOR=1`).
Cada mod es un bloque: sus reglas una por línea, los tamaños, el tamaño del parche y el estado.

```
herdr mod refresh v1.24
  home    /mnt/c/Users/Ghost/.config/herdr-app
  script  34 rules · 10 bundled assets · agents, spaces, tabs, workspace-chrome, workspace-status

  agents -> agents-green
    rule .bg(t.selected)                    -> .bg(t.raised)              1
    rule export default class Agents ext…   -> +11 lines                  1
    size 19 bumped, not in map: 15
    patch 127 lines vs upstream · node --check ok
    state already matches (nothing written)

  summary
    refreshed       0  -
    already matches 5  agents, spaces, tabs, workspace-chrome, workspace-status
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
- **No toca nada más de Herdr.** Ni los mods de Herdr, ni `installed.json`, ni el `keys.json`
  de la app, que no lo crea, ni lo edita, ni lo fusiona nunca — es `setup-herdr-app.py` el
  que escribe la sección `mod:editor-green` de los atajos del editor: crea el archivo si no
  está, o fusiona sólo esa sección en uno que ya exista, con copia previa en
  `mod-backups/keys.json.bak-<stamp>` (a mano, como en la sección `editor-green` de esta
  guía). El layout, los temas, `settings.json` y los tres archivos de cada mod propio —el
  editor y el visor— son archivos propios: el script los instala si faltan y los reemplaza sólo con
  `--force`
  (guardando el anterior en `mod-backups/`); si difieren, los reporta y no los reemplaza.
  El fondo Matrix y los mods `github`, `git`, `better-files` y `better-changes` tampoco
  entran en el bundle — el instalador no trae red —: los trae `setup-herdr-app.py` (ver
  [README](../README.md)) o van copiados o descargados a mano.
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

#### Los mods clonados (`agents-green`, `spaces-green`, `workspace-chrome-green`, `workspace-status-green`)

Nueve sustituciones sobre líneas que ya existían; las 105 líneas que la barra de estado agrega no
entran en la tabla. Todos parten del mismo patrón: `theme().chrome` es un color que Herdr deriva y
que el tema no puede escribir, así que el fondo se pide con `theme().surface`, que sí sale de
`colors.surface` del tema.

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
| `workspace-status` | 23 | `.bg(t.chrome)` | `.bg(t.surface)` |

Con los cuatro, el chrome entero —sidebar y barra de estado— queda en `--surface` (`#0A1410`) y
desaparece la costura.
`theme().selected` era la fuente del gris neutro `#1A1C1D` que no está en tu paleta; cambiado por
`theme().raised` (`#160D2B`, tu `--panel`).

Los `svg("mods/workspace-chrome/*.svg")` de `spaces` y `agents` apuntan a la carpeta **original**,
que sigue en su lugar: el clon no rompe iconos. Los archivos conservan los saltos de línea CRLF del
original, para que un `diff` contra el mod de Herdr muestre sólo estas líneas.

`mods/` originales son de Herdr y se reemplazan en cada arranque; las copias `-green/` son tuyas y no
se tocan. Volver atrás es cambiar los cinco nombres en `layouts/my-green.json`.

#### La barra de estado (`workspace-status-green`)

Son nueve reglas: una cambia el fondo a `surface` como en los otros clones, otra achica el gap de
la cadena (16 → 20, que es el aire entre grupos) y las siete restantes agregan. No reescriben la barra: suman un bloque de métodos (`init`, `refresh`, `short`, `hasFigures`, `figures`),
cinco constantes (`TICK`, `HIGH`, `PROBE` —la fuente del sondeo escrita dentro del mod—, `divider` y
`GAP`) —las 105 líneas que agrega el parche entran casi todas por el ancla de la clase—, la carga
detrás de la máquina, la carpeta al final del grupo, una línea en `render()` (`const where`) y los
cuatro nombres nuevos del import de `herdr` (`exec`, `home`, `shared`, `setShared`), que es todo lo
que necesita el sondeo.

El grupo de rama + agentes se abre en la **línea de la rama** y se cierra antes del espaciador, así
que el bloque de agentes queda adentro sin que ninguna regla lo toque. Eso importa: una base cuya
redacción de agentes cambió (la de una app más nueva) se parchea igual, porque ninguna ancla pasa por
esa línea.

La barra se lee como grupos separados por un filete de 1 px (`divider`, del color del borde):
máquina │ `CPU · Memory · Disk` │ rama + agentes │ carpeta. Dentro de un grupo el gap es corto
(`GAP` 8) y entre grupos manda el gap de la cadena (20); el filete va en medio, así que cada grupo respira 20 px de cada lado. Un grupo sin nada que mostrar se lleva su
filete, así que nunca quedan dos líneas seguidas: sin cifras todavía, la barra arranca
máquina │ rama + agentes │ carpeta. El espaciador y el hint de la paleta cierran, así que a la
derecha solo se ve `Ctrl P  commands`.

Herdr no tiene comando de estadísticas y un mod no ve el sistema de archivos, así que el sondeo es
el que mide: la fuente de `metrics.py` viaja dentro del mod como la constante `PROBE` y `exec` la
corre con `python3 -c PROBE carpeta`, local o en la máquina del space activo vía la opción `on` de
`exec`. El intérprete lo elige la **máquina del space**, no la de la aplicación: cada tick prueba
primero el nombre que funcionó la última vez (`shared("status.python")`) y después `python3` y
`python` (sin repetir ninguno); el primero que responde se recuerda para el tick siguiente. La
instalación sigue escribiendo `metrics.py` junto al mod, que es la copia contra la que se compara la
fuente inlinada. `WINDOW` de dos muestras de `/proc/stat` da el CPU, `/proc/meminfo` la memoria y
`shutil.disk_usage` el disco de la carpeta del space —el mod le pasa la carpeta tal cual viene del
core, con `~` incluido, y el sondeo la expande—. Fuera de Linux usa `psutil` si está instalado. Lo
que no puede medir lo devuelve en `null` y la barra omite esa cifra en vez de dibujar un guion.
`cx.timer.every(5000, …)` refresca, y `setShared("status.load", …)` guarda la última lectura y
redibuja la ventana entera —por eso son cinco segundos—, pero solo cuando la lectura cambia: un
tick con cifras idénticas no escribe ni notifica, y no redibuja.

Un space de otra máquina sí muestra cifras: el sondeo corre en su máquina (`on`), con la fuente
viajando dentro del mod, así que no hay que instalar nada allá —solo hace falta `python3` o
`python` en esa máquina. Un sondeo que falla deja las cifras anteriores en su lugar y la barra
nunca imprime un error.

**Necesitan el layout `my-green`**: es el único archivo que apunta esos bloques a los clones. Si volvés
a `main`, Herdr usa los mods originales y no ves el cambio.

Verificación en la app (una línea por mod):

```
herdr-app check %USERPROFILE%\.config\herdr-app\mods\spaces-green
herdr-app check %USERPROFILE%\.config\herdr-app\mods\agents-green
herdr-app check %USERPROFILE%\.config\herdr-app\mods\workspace-chrome-green
herdr-app check %USERPROFILE%\.config\herdr-app\mods\workspace-status-green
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

Cada tarjeta muestra el estado de la sesión, sin rama de Git ni contador total. Debajo aparecen hasta dos subagentes en cascada, una línea por subagente. **+N subagents** abre el resto de las filas disponibles y **Show fewer** vuelve a plegarlas.

- **Perfiles habituales:** `~/.gentle-shell/agent` y `~/.pi/agent`, en la máquina remota. También funciona el perfil aislado de la prueba.
- **Perfiles personalizados:** agrega sus rutas bajo el directorio personal a `~/.config/herdr-app/gentle-shell-roots.json` **en la máquina remota**. Por ejemplo: `["~/perfiles/gentle-trabajo"]`. Un perfil definido mediante `GENTLE_PI_AGENT_HOME` o `PI_CODING_AGENT_DIR` también se reconoce si el proceso remoto de Herdr hereda la variable.
- **Qué se muestra:** nombre, estado y pasos reconocidos. Si un subagente ya está en `running` pero el feed sigue indicando `starting`, la tarjeta de `Zones` muestra solo `running` hasta que se publique un paso concreto. No se envían preguntas, errores de herramientas ni el snapshot completo a la aplicación. Para otros consumidores, el lector comparte una proyección reducida: recuentos de tareas y jobs, tipo de atención y estados. El almacenamiento compartido de Herdr es persistente, así que no guarda títulos, comandos ni nombres personalizados de subagentes.

Se requiere Python 3 en `/usr/bin/python3` y una sesión interactiva que publique el feed de escritorio de Gentle Shell. La detección no consulta otras máquinas en paralelo ni muestra filas para asociaciones ambiguas. Si hay más de 32 terminales candidatos o más de 64 entradas en la carpeta de snapshots de un perfil, el modo `Zones` muestra **Subagent scan limit reached** en su encabezado en lugar de presentar resultados incompletos.

El sondeo vive en `mods/agents-green/activity-probe.js`: `refreshActivity` llena `activityScan.result`, que `render()` de `main.js` consume directo para construir `Zones` — previsualizaciones de subagentes, las zonas **Question pending** / **Approval pending**, el estado **Waiting** y el plegado automático de `expandedSubagents` —. El sondeador también publica el resultado bajo la clave compartida `neon.activity.v1`, pero lo hacía para el panel Activity, que ya no existe: hoy esa clave queda sin lector. Lo que quedó muerto es esa publicación, no el sondeo.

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
- **Panel de Issues**: [jankeesvw/herdr-issues](https://github.com/jankeesvw/herdr-issues), MIT. Retirado: el panel que usaba este layout ya no se incluye.
- **Panel Git y árbol de archivos**: [munza/herdr-mods](https://github.com/munza/herdr-mods), Apache-2.0, **no incluidos** en este repo: se instalan desde su repo.
- **Sistema de diseño**: mío (`design-system/myDESIGN.md`).
