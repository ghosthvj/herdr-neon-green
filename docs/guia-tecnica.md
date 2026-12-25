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
| `mods/github/` y `mods/git/` | [herdr-github](https://github.com/alarboulletmarin/herdr-github) (MIT): panel de GitHub y diálogo de cambios. **No se incluyen acá**, se bajan de su repo; `refresh-mod-clones.py` le aplica los dos parches a `mods/github/main.js` | Sí, se bajan de su repo |
| `mods/issues/` | Retirado: el panel de [herdr-issues](https://github.com/jankeesvw/herdr-issues) que usaba este layout ya no se incluye | No |
| — (no viven acá) | [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): el árbol de archivos y el panel Git que usa el layout | Sí, se bajan de su repo |
| `refresh-mod-clones.py` | Re-clona y re-parchea los cinco mods desde el Herdr instalado, e instala el layout, los temas y `settings.json` en una máquina limpia | No (es una herramienta) |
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
| `mods/workspace-chrome-green/` | Clon del mod `workspace-chrome`: brand (el logo de **ghosthvj**) y footer (Settings / Add machine) en `surface`, más el bloque de **medidores de proveedores** (pestañas NaN / Codex / Claude y el panel del activo) arriba de Settings | Opcional — requiere el layout |
| `mods/workspace-status-green/` | Clon del mod `workspace-status`: la barra inferior suma `CPU · Memory · Disk` del equipo del space justo después del nombre de la máquina y cierra el grupo de la izquierda con la carpeta —máquina │ carga │ rama + agentes │ carpeta, con un filete de 1 px entre grupos—, refrescado cada 5 s. Solo el hint de la paleta queda a la derecha | Opcional — requiere el layout |
| — (no incluidos) | Mods de terceros [better-files](https://github.com/munza/herdr-mods/tree/main/better-files) y [better-changes](https://github.com/munza/herdr-mods/tree/main/better-changes) (Apache-2.0): árbol de archivos y panel Git. No se copian acá, se instalan desde su repo | Opcional — requiere el layout, ver abajo |
| `mods/tabs-green/` | Clon del mod `tabs`: agrega el botón **GitHub** después de `Changes` y antes de los controles de ventana, reusando el ícono del mod upstream | Opcional — requiere el layout |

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

**El botón Edit (`editor-green`).** El árbol monta un visor de sólo lectura en el panel central: un
clic en un archivo abre la vista previa, y eso queda **byte a byte como lo trae el upstream**. El
complemento es que ese visor se pueda editar, y eso lo presta el mod propio. Además del botón en la
barra, el menú contextual del archivo gana su propia entrada con la misma acción, así que se edita
desde cualquiera de los dos lugares: `refresh-mod-clones` —en la corrida normal, o con
`--only better-files`, que parchea todos los archivos del mod— añade **dos accesos**: un botón
**Edit** a la barra de acciones del visor, dentro de `viewerActions()`, y una entrada **Edit** en el
menú contextual del archivo (`menuItems(target)`), inmediatamente después de «Open in new tab». Ambos
abren el archivo en una pestaña nueva con `tab.new` apuntando a `editor-green`, con `on` con la
máquina del space (o del visor si no hay):

```js
run("tab.new", {
  space: this.viewerEntry()?.space ?? this.viewerSpace,
  name: baseName(file.path),
  mod: "editor-green",
  props: { file: file.path, on: file.on ?? null },
})
```

El parche va sobre dos archivos de `better-files`, con dos reglas cada uno:

1. la línea de import de `herdr`, que gana `run` (ambos accesos emiten `run`), en cada archivo (`views/
   viewer.js` y `views/context-menu.js`). Es **independiente de la versión** del mod: no busca una lista
   exacta de nombres —upstream 1.7.0 importa `readTextFile, setShared, shared, theme, window` y una
   instalación 1.5.1 importa `appHome, exec, focused, …`—, sino que encuentra la línea que sea
   `import { … } from "herdr";`, mete `run` en la lista que ya tenga y la reordena alfabéticamente sin
   distinguir mayúsculas, así que re-aplicar es un no-op y la diferencia es una palabra. Si el archivo
   no tiene ninguna línea así —o tiene más de una—, es una forma que no se adivina: se avisa con la
   regla y el archivo queda sin tocar (con la corrida en código 0).
2. En `views/viewer.js`, la última cadena de la barra de acciones, `      .when(editors.length > 0, (el) =>`,
   verificada única en el upstream 1.7.0 (y ASCII), que recibe antes de sí misma el `TextButton`
   (`id: "viewer-edit"`, `label: "Edit"`) con el `run("tab.new")` de arriba; la propia cadena va al
   final del reemplazo, así que la estructura del archivo queda como estaba y el botón se mete entre
   los controles de la vista y la lista de editores externos.
3. En `views/context-menu.js`, el menú es una lista de literales en `menuItems(target)`, con el
   archivo en alcance dos líneas arriba
   (`const file = { path: target.path, root: target.root, on: target.on };`). El primero es
   `        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },`,
   una línea única verificada en upstream 1.7.0 (y ASCII), y después de ella entra la
   entrada `Edit` (`id: "edit"`, `label: "Edit"`), que también emite
   `tab.new` hacia `editor-green`: el nombre
   del tab se calcula inline sobre la ruta (`file.path.split("/").pop()` —el menú no trae helper de
   `baseName`, y la entrada no depende de uno) y `on` lleva la máquina del archivo o null. La línea
   ancla va al principio del reemplazo, así que la lista queda como la escribió upstream, y el marcador
   `id: "edit"` no aparece en ninguna versión conocida del upstream, así que mirar el marcador primero
   mantiene en no-op una re-corrida.

La detección de «ya está» son dos miradas distintas, por archivo: la del import mira si `run` ya está
en la lista de nombres (re-aplicar no toca el archivo), y las de los dos inserts miran el marcador
(`id: "viewer-edit"`, `id: "edit"`) primero, así que el reemplazo —que contiene a su propia ancla— no
puede duplicarse; al escribir se guarda la copia previa en `mod-backups/viewer.js.bak-*` y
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
python refresh-mod-clones.py --only spaces  # un mod solo (repetible)
python refresh-mod-clones.py --only agents --only tabs --dry-run
python refresh-mod-clones.py --only layout  # sólo el layout my-green (o themes, settings o editor)
python refresh-mod-clones.py --only editor # sólo el mod del editor; funciona en un home limpio
python refresh-mod-clones.py --force        # reemplaza los archivos propios que difieren
```

Además de los clones, el script instala los archivos propios incluidos en su bundle:
`layouts/my-green.json`, los dos temas `themes/verde-neon-*.json`, `settings.json` y —como
grupo a parte— los tres del mod del editor: `mods/editor-green/main.js`, `mod.json` e
`index.js` (el repo conserva `main.test.mjs`; nunca se instala). El grupo `editor` funciona
en un home limpio: `--only editor` crea `mods/editor-green/` sin que exista un directorio `mods/`. Cuando
el archivo no existe, lo escribe y lo reporta como **creado**; cuando ya
coincide byte a byte con el que trae el script, no escribe nada (**up to date**); cuando difiere,
lo reporta y no lo reemplaza: esos son archivos que se editan a mano, y por defecto nunca se
sobreescriben. `--force` es la única forma de reemplazar un archivo que difiere, y antes
mueve el anterior a `mod-backups/` (igual que con los clones: la convención de backups y la poda
de los 3 más recientes por archivo son las mismas). `--dry-run` reporta todas estas decisiones sin
escribir nada, tampoco los backups. Con `--only layout`, `--only themes`, `--only settings` o
`--only editor` se instala sólo el grupo nombrado (un `--only` con nombres de mods no instala
archivos propios; la corrida normal —como `--only editor`— sí instala el mod del editor).
Por fuera de ese bundle, `--only github` —o la corrida normal— re-aplica los dos parches de
[`alarboulletmarin/herdr-github`](https://github.com/alarboulletmarin/herdr-github) sobre
`mods/github/main.js` cuando el mod está instalado: cada parche se aplica, se reporta como ya
presente o —si el upstream cambió la forma del código— queda avisado sin escribir nada. La copia
previa va a `mod-backups/main.js.bak-*` y el detalle está en la sección de los mods
github y git de más arriba. Lo mismo, en su propia sección, vale para `--only better-files` y los accesos
**Edit** que se le añaden al código de archivos (`better-files`, de `munza/herdr-mods`: dos archivos,
`views/viewer.js` y `views/context-menu.js`, dos reglas cada uno). Los dos son instalaciones de archivo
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
herdr mod refresh v1.21
  home    /mnt/c/Users/Ghost/.config/herdr-app
  script  34 rules · 7 bundled assets · agents, spaces, tabs, workspace-chrome, workspace-status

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
  guía). El layout, los temas, `settings.json` y los tres archivos del mod del editor son
  archivos propios: el script los instala si faltan y los reemplaza sólo con `--force`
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

#### Los medidores de proveedores (`workspace-chrome-green`)

Arriba de **Settings** va el bloque de proveedores (diseño `design/provider-meters/03-pestanas-con-medidores`):
una **tira de pestañas** —una por proveedor de Pi con lectura: NaN, Codex (OpenAI) y Claude
(Anthropic)— y debajo el **panel del proveedor activo** con todas las ventanas que reporta. Las
pestañas son botones reales (`role("tab")`, `accessibility_selected`), con la marca real de cada
proveedor: el isotipo de NaN (`nan.png`, el apple-touch-icon de 180 px escalado a 40 px con Lanczos,
**RGBA** —fondo transparente, sin el cuadro opaco del favicon—) y los paths de simple-icons v14 de
OpenAI y Anthropic (`openai.svg`, `anthropic.svg`: SVG de un solo color para que `svg()` los tienda
con el tinte del tema). La pestaña activa va levantada (`t.raised` + filete) y guarda la elección en
`shared("nan.credits.active")`; el panel es el enlace a la página de uso del proveedor, sin fondo al
pasar el puntero. El panel trae un encabezado (título + cifra: `Credits  5,656 / 14,000`,
`Codex · Plus  resets 21:30`, `Claude  resets 18:00`) y una fila de barra por ventana, cada una con
su etiqueta (`5 h`, `semana`, y `Opus` solo si la cuenta la reporta), su porcentaje y su color.

Las barras y su cifra cambian de color con el mismo tramo de siempre (`creditColor`): verde
(`t.accent`) hasta el 50 %, amarillo en 70 % (`t.blocked`), naranja `#FF8A00` en 85 % y el rojo del
tema (`t.ansi1`) en 100 %; un 91 % ya lee rojo. `frozen` de NaN va en rojo aunque el número no
llegue a 100. Agotado o `frozen`, el tooltip lo dice (estado, packs y renovación). En el rail
colapsado quedan la barra de 32 px y un punto del color del **proveedor activo**, con el tooltip
completo, y abre la página de ese proveedor. Un filete de 1 px (`creditDivider`, `t.border`) separa
el bloque de Settings; se dibuja solo mientras al menos un proveedor tenga lectura, igual que el
bloque, y cruza todo el ancho interior del pie (el bloque conserva su `px 8`, así que la barra de
progreso queda más angosta que el filete, como en el artboard).

El panel tiene el alto de sus filas (8 + 15 + 19 × filas: barra, encabezado y filas de 15 con gap
4) y el bloque `sidebar-footer` del layout lo acompaña con `run("layout.resize", { id:
"sidebar-footer", px })` (`fitFooter`): 132 + 19 × filas → **151 px** con NaN (una fila, como el
artboard), 170 con dos ventanas y **189 px** con las tres de Claude; en el rail colapsado 100 y sin
lecturas 69 (solo Settings y Add machine). El layout arranca en 189 (el máximo) y el mod lo ajusta
al leer. Las barras del panel van por `.children([head, ...bars])`: `child()` de `gpui-kit` toma un
solo argumento y con `.child(head, ...bars)` las barras se caían sin error. Las pestañas son
`Tabs`/`Tab` de `gpui-base` (roles de tab y estado `selected`) y `role("tab")`/`accessibility_selected`
no existen en `gpui-kit`; el borde de la pestaña activa usa `t.border` (`theme()` no tiene `line`).

El tamaño 11.5 se pide como `text_size(9.5)`: el bump de +2 px de los clones de sidebar
(`SIZE_MAP`) lo convierte en 11.5, igual que el diseño.

Los datos salen de tres endpoints, todos **GET** y JSON, y se consultan **una vez por minuto**
(`CREDITS_TICK = 60000`). El brand y el footer son el mismo mod montado dos veces y comparten
módulo: el layout marca con `props.footer` a la copia que dibuja los medidores, y **solo esa
copia consulta** (`footerCopy`); la del brand no consulta ni consume el intervalo de `due()`, así
que el footer encuentra la cache compartida al arrancar en frío en lugar de quedarse vacío hasta
que un cambio de layout lo remonta. El timer del footer tiquea cada `CREDITS_RETRY = 5000` y
`due(now, creditsWait(hasReading, tries))` decide qué tick pregunta: **cada minuto** con una
lectura en pantalla y **cada 5 s** mientras ninguna llegó (un arranque en frío falla el primer
intento porque el machine de Herdr o su SSH todavía está subiendo, y esperar el minuto entero
dejaba los medidores afuera hasta el primer reintento; a los `CREDITS_EAGER = 6` intentos vuelve
al minuto aunque no haya proveedor logueado):

- **NaN**: `GET https://api.nan.builders/v1/usage?start_date=<hoy>&end_date=<hoy>` con la key como
  `Authorization: Bearer`. Devuelve `credits` del período de facturación actual (`allowance`,
  `used`, `remaining`, `pack_credits`, `frozen`, `period_start`/`period_end`) sin importar la
  ventana pedida. La lectura vive en `shared("nan.credits")`.
- **Codex** (OAuth de `openai-codex` o `openai`): `GET https://chatgpt.com/backend-api/wham/usage`
  con `Authorization: Bearer <access>` y `ChatGPT-Account-Id` (del campo `account_id`/`accountId`
  de la credencial, o decodificado del claim `["https://api.openai.com/auth"].chatgpt_account_id`
  del JWT). Devuelve `plan_type` y `rate_limit.primary_window` (5 h) y `secondary_window` (semana),
  cada una con `used_percent` y `resets_at`.
- **Claude** (OAuth de `anthropic`): `GET https://api.anthropic.com/api/oauth/usage` con
  `Authorization: Bearer <access>` y `anthropic-beta: oauth-2025-04-20`. Devuelve `five_hour`,
  `seven_day` y `seven_day_opus` (anulable), cada una con `utilization` y `resets_at`.

Las lecturas de Codex y Claude viven en `shared("nan.credits.other")`; si la lectura no cambió, no
se escribe ni se redibuja (`sameCredits` / `sameReading`). Los proveedores que solo tienen una API
key de pago por uso (`openai` / `anthropic` con `type: "api_key"`) no tienen fuente de uso y no se
muestran.

Las credenciales son **las de Pi**, las mismas con las que corre la sesión: el mod las lee con
`readTextFile` de `~/.gentle-shell/agent/auth.json` (o `~/.pi/agent/auth.json`, el primero que
exista) con `localProviders`/`providersFromStore`. Formas reconocidas: `{type:"api_key", key}` y
`{type:"oauth", access, refresh, expires /* ms epoch */, ...}`. Una key `!comando` (gestor de
secretos) se salta: el mod no la resuelve. Una entrada OAuth con `expires` vencido se salta
también: la sesión gastada **oculta** a ese proveedor. **Nunca se refrescan tokens** —solo salen
GETs—, así que el mod no rota el refresh token de Pi. Si Pi corre en una **máquina de Herdr**
(Add machine, por SSH) y la ventana en Windows, el mod ejecuta un probe Python embebido
(`REMOTE_PROBE`, stdlib) con `exec(python, ["-c", REMOTE_PROBE], { on: machine })` sobre las
máquinas de `machines()`: el probe lee las credenciales y consulta los tres endpoints **ahí**, e
imprime todas las respuestas crudas en un solo JSON `{"nan": …, "codex": …, "claude": …}`; ninguna
credencial cruza (S6: el módulo normaliza ambas fuentes con las mismas funciones,
`readingsFromAnswers`). La ruta que responde (`machine` e intérprete: `python3` y si no `python`)
queda en `shared("nan.credits.route")` y se prueba primero en el tick siguiente. Mientras no haya
ninguna lectura —o si todas las APIs fallan— el bloque no se dibuja; ante un error de un
proveedor, ese proveedor desaparece y los demás siguen.

El bloque de cada proveedor es un enlace a su página de uso (`creditsUrl`):
`https://cloud.nan.builders/dashboard` para NaN (`CREDITS_URL`), `https://chatgpt.com/codex/
settings/usage` para Codex y `https://claude.ai/settings/usage` para Claude. `role("link")`,
`cursor_pointer` y `on_click` lo abren en el navegador de la ventana con `exec` (herdr no tiene
comando de abrir URL: `cmd /c start "" <url>` en Windows, `open` en macOS, `xdg-open` en Linux;
ver `openUrlArgv`). El enlace es invisible: sin fondo ni cambio de color al pasar el puntero, el
bloque se ve igual que siempre.

La lógica pura vive en `mods/workspace-chrome-green/providers.js` (se instala junto a `main.js`
por `PROBE_FILES`) y se prueba con `node --test mods/workspace-chrome-green/providers.test.mjs`;
`main.js` solo orquesta `init`, el timer, las pestañas y el panel. Volver atrás es sacar las reglas
del bloque en `RULES["workspace-chrome"]`, correr `python3 tools/sync-refresh-bundle.py` y
`python3 -m unittest discover -s tests`.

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
