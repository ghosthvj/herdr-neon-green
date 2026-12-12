# herdr-neon-green

Verde neón para [Herdr](https://github.com/herdrdev/herdr-app): el logo de **ghosthvj** en la barra lateral, las tarjetas de spaces, la barra de estado con CPU, memoria y disco del equipo, dos temas, el layout `my-green` y un fondo Matrix detrás de los terminales. Incluye el tema a juego para Gentle Shell.

![Herdr con el layout my-green](docs/herdr-neon-green.png)

## Requisitos

- **Herdr** instalado y abierto al menos una vez. La app crea sola los mods base (`agents`, `spaces`, `tabs`, `workspace-chrome`, `workspace-status`) en su directorio de configuración; de ahí salen los clones que pinta este repo.
- **Python 3** para `setup-herdr-app.py` y `refresh-mod-clones.py`, y para el sondeo de CPU, memoria y disco de la barra de estado: corre **en la máquina del space** (la fuente viaja dentro del mod) y prueba `python3` primero y `python` después, recordando el que responde; la máquina remota necesita al menos uno de los dos.
- Opcional: **GitHub CLI** con `gh auth login` para el panel de GitHub (los projects piden además el scope `read:project`).
- Un navegador sin cabeza en la máquina donde viven los HTML —Chromium, Chrome, Edge o Brave—, **sólo para el modo Página** del visor (`preview-green`): sin uno, esos archivos abren igual, en **Estructura**.

## Instalar desde cero

1. Clona el repositorio y abre Herdr una vez: la app escribe sola los mods base
   (`agents`, `spaces`, `tabs`, `workspace-chrome`, `workspace-status`) en su directorio de
   configuración — de ahí salen los clones que pinta este repo. El resto del repo
   —`gentle-shell/`, `docs/` y los scripts— se queda donde está:

   ```sh
   git clone https://github.com/ghosthvj/herdr-neon-green.git
   cd herdr-neon-green
   ```

   | Sistema | Directorio de Herdr |
   |---|---|
   | Windows | `%USERPROFILE%\.config\herdr-app\` |
   | Linux y macOS | `~/.config/herdr-app/` |

2. Corre `setup-herdr-app.py`: trae los mods de terceros desde sus repos, copia el fondo
   Matrix y deja la sección de atajos del editor en `keys.json`, y al final llama a
   `refresh-mod-clones.py`, que instala los temas, el layout, `settings.json`, los mods propios
   `editor-green` y `preview-green`, y los cinco clones `-green`:

   ```sh
   python3 setup-herdr-app.py --home "/mnt/c/Users/<USER>/.config/herdr-app"
   ```

   Sin `--home` usa `$HERDR_APP_HOME` o `~/.config/herdr-app`. Hace esto, en orden:

   | Paso | Qué hace |
   |---|---|
   | Mods de terceros | Clona [munza/herdr-mods](https://github.com/munza/herdr-mods) y [alarboulletmarin/herdr-github](https://github.com/alarboulletmarin/herdr-github) en un directorio temporal (`--depth 1`, siempre la rama por defecto de cada upstream, sin pins; se borra siempre) y copia a `mods/` las cuatro carpetas: `better-files`, `better-changes`, `github` y `git`. Una carpeta de terceros que ya existe se deja tal cual (`already there (left alone)`) porque `refresh-mod-clones.py` la parchea en el lugar; `--force` la vuelve a bajar, con la copia previa en `mod-backups/`. |
   | Fondo Matrix | Copia `backgrounds/matrix-rain.png` a `backgrounds/` con las reglas de asset del instalador: lo crea, marca que ya coincide, o se niega sin `--force` si difiere (la copia previa va a `mod-backups/`). |
   | `keys.json` | Si no existe, lo crea con la sección `mod:editor-green` de los atajos del editor; si existe, fusiona sólo esa sección y no toca ninguna otra clave, con copia previa en `mod-backups/keys.json.bak-<stamp>`. Si el archivo no parsea como JSON, no escribe nada (código 2) y muestra la sección para agregarla a mano. |
   | Instalador | Corre `python3 refresh-mod-clones.py --home <home>` como proceso hijo: muestra su salida tal cual y devuelve su código de salida. |

   Idempotente: en un home ya instalado no hay nada que copiar, así que la segunda
   corrida no consulta la red ni escribe nada. Sin versiones fijadas (clona la rama por
   defecto de cada upstream), un cambio upstream que rompa un parche aparece como el
   `shape changed` del instalador y un aviso, nunca como un fallo. `--dry-run` reporta lo
   que haría sin escribir nada — tampoco clona, ni llama al instalador — y `--no-color`
   apaga el color; también honra `NO_COLOR` y las tuberías, como el instalador. Si el home
   no tiene `mods/agents/main.js` — faltó abrir Herdr una vez —, se niega con código 2
   sin escribir nada.

   En una máquina nueva el `settings.json` que Herdr escribe al arrancar difiere del bundle,
   así que el instalador se niega a reemplazarlo sin `--force` y la corrida termina en
   `settings.json -> refused`. El bootstrap lo avisa con un `note` antes de que pase: repetí
   con `--force` para quedarte con los ajustes del tema (la copia previa va a `mod-backups/`).

3. En Herdr: `Ctrl+Shift+L` hasta llegar a `my-green`, y en **Settings → Look** elige
   `verde-neon-cyber` o `verde-neon-elegant`. Herdr recarga los mods solo, no hace falta
   reiniciar.

### Instalación a mano

Los mismos pasos, sin el script de un comando, para quien prefiera no correrlo:

1. Copia estas cinco entradas al directorio de configuración de Herdr, conservando la
   estructura:

   | Copia | Qué es |
   |---|---|
   | `themes/` | los dos temas, `verde-neon-cyber` y `verde-neon-elegant` |
   | `layouts/` | el layout `my-green` |
   | `mods/` | los cinco mods ya pintados: cuatro del sidebar y la barra de estado |
   | `backgrounds/` | la lluvia de katakana |
   | `settings.json` | activa el tema Cyber y las fuentes |

2. Trae los mods de terceros desde sus repos (siguiente sección) y déjalos dentro de `mods/`.

3. Aplica los parches y verifica los clones:

   ```sh
   python3 refresh-mod-clones.py --dry-run   # muestra qué haría
   python3 refresh-mod-clones.py             # lo aplica
   ```

   El mismo paso instala los mods propios del bundle (`editor-green`, `preview-green`) cuando
   faltan. En Windows, `py -3` en lugar de `python3`. Si tu configuración está en otra ruta, agrega `--home "RUTA"` a los dos comandos.

4. En Herdr: `Ctrl+Shift+L` hasta llegar a `my-green`, y en **Settings → Look** elige
   `verde-neon-cyber` o `verde-neon-elegant`. Herdr recarga los mods solo, no hace falta
   reiniciar.

   Faltan además los atajos del editor en `keys.json`: los agrega `setup-herdr-app.py`; a
   mano, la sección está en la parte del editor de más abajo.

## Los mods de terceros

Los paneles de archivos, cambios y GitHub no se incluyen en este repo: se bajan de sus
upstreams y se copian dentro de `mods/`. `setup-herdr-app.py` hace las dos cosas en la
instalación en un comando — una carpeta ya presente se deja tal cual, porque el instalador
la parchea —; abajo está el camino a mano.

```sh
git clone https://github.com/munza/herdr-mods.git
git clone https://github.com/alarboulletmarin/herdr-github.git
```

| Copia esto | Dentro de `mods/` de Herdr | Habilita |
|---|---|---|
| `herdr-mods/better-files/mods/better-files/` | `better-files/` | la pestaña **Files** |
| `herdr-mods/better-changes/mods/better-changes/` | `better-changes/` | la pestaña **Changes** |
| `herdr-github/mods/github/` | `github/` | el panel de **GitHub** |
| `herdr-github/mods/git/` | `git/` | su diálogo de cambios |

El panel de GitHub (`herdr-github`, MIT) trae issues, pull requests, CI, milestones, projects y un board de stages; su diálogo de cambios abre `mods/git`, que no tiene botón propio. La pestaña Changes sigue siendo `better-changes`.

`refresh-mod-clones.py` le aplica dos parches locales a `mods/github/main.js` —uno arregla el remoto en spaces de otra máquina, el otro evita pisar claves de `localStorage`— y los conserva entre corridas. Si el mod no está, lo reporta y sigue; si el upstream cambió de forma, avisa y no toca el archivo.

Y si la corrida en la que vendría el parche termina con un clon que se niega, los parches
externos quedan deliberadamente sin escribir — el home no queda a medias — y se reportan
como `blocked (nothing written; a clone refused, re-run when it applies)`, no como
`patched`. Re-corre el instalador cuando el clon aplique, o escríbelos por su cuenta con
`--only github` o `--only better-files`, que no dependen de ningún clon.

Al árbol de archivos (`better-files`) le pasa lo mismo, y los accesos van en dos lugares: **clic en el árbol = vista previa de sólo lectura** en el panel central, tal como viene de upstream, y sobre esa barra dos botones —en `mods/better-files/views/viewer.js`—: **Edit**, que abre el mismo archivo en el mod del editor (`editor-green`) en una pestaña nueva, y **Ver**, que lo muestra en el visor (`preview-green`); y en el menú contextual del archivo —`mods/better-files/views/context-menu.js`— las entradas **Edit** y **Ver** al lado de «Open in new tab», que abren lo mismo. En todos los casos en la máquina donde vive el archivo. Lo añade `refresh-mod-clones.py` —en la corrida normal, o con `--only better-files`, que parchea todos los archivos del mod—: idempotente (si ya está, «up to date» y no escribe), con copia previa en `mod-backups/` y verificación con `node --check`. Si `better-files` no está instalado, lo reporta como opcional y la corrida sigue con código 0; si el upstream cambió de forma, avisa y deja el archivo solo — el árbol sigue funcionando, sólo falta el acceso; y si el archivo de algún parche no vén en la versión instalada del mod (una vieja puede traer archivos de menos), lo avisa sin fallar la corrida y parchea el resto.

## `refresh-mod-clones.py`

Es un solo archivo, con todo lo necesario adentro: puedes copiarlo solo a otra máquina. Hace tres cosas:

1. Clona los mods base de Herdr en sus versiones `-green` y les aplica las personalizaciones (colores, el logo, el modo `Zones`, el botón GitHub).
2. Re-aplica los parches de los mods de terceros instalados: `github`, y en `better-files` los accesos **Edit** y **Ver** del visor (botones de la barra y entradas del menú contextual).
3. Instala el layout, los dos temas, `settings.json` y los mods propios del editor y del visor cuando faltan. Si el archivo ya existe y difiere, lo reporta y no lo pisa: solo `--force` lo reemplaza, y guarda la copia previa en `mod-backups/`.

```sh
python3 refresh-mod-clones.py --dry-run            # no escribe nada
python3 refresh-mod-clones.py                      # todo
python3 refresh-mod-clones.py --only agents        # un mod (agents, spaces, tabs, workspace-chrome, workspace-status)
python3 refresh-mod-clones.py --only themes        # un grupo (layout, themes, settings, editor, preview)
python3 refresh-mod-clones.py --only editor        # sólo el mod del editor; funciona en un home limpio
python3 refresh-mod-clones.py --only preview       # sólo el visor; funciona en un home limpio
python3 refresh-mod-clones.py --only github        # solo los parches del panel
python3 refresh-mod-clones.py --only better-files  # los accesos Edit y Ver del árbol de archivos
```

Desde WSL con Herdr en Windows:

```sh
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app"
```

**Ojo:** el refresco no instala el fondo Matrix (`backgrounds/matrix-rain.png`) ni los mods
de terceros — de propósito: no trae red. Estos los trae `setup-herdr-app.py` durante la
instalación en un comando; a mano, se copian como en la instalación a mano de arriba.

## El editor de archivos (`editor-green`)

Mod propio, incluido en el bundle del instalador: abre **un archivo por pestaña** con el editor
nativo de Herdr, marca los cambios sin guardar y guarda con `Ctrl/Cmd+S`, tanto en esta
computadora como en la del space. `refresh-mod-clones.py` lo instala junto a los temas y el
layout (la corrida normal, o `--only editor`, incluso en un home sin `mods/`); si el archivo ya
está y lo editaste a mano, lo reporta y no lo pisa sin `--force`. `main.test.mjs` nunca sale
del repo.

Se abre una pestaña así —desde la shell o desde un mod con `run()`—, o con los accesos **Edit** de `better-files`: el botón de la barra del visor o la entrada **Edit** del menú contextual de un archivo (los añade `refresh-mod-clones.py`, que en el mismo lugar agrega **Ver** para el visor `preview-green`; el clic en el árbol sigue abriendo la vista previa de sólo lectura):

```sh
herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path"}}'
herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path","on":"dev-machine"}}'
```

`on` es una máquina de `hc machine ls`; sin él, el archivo es local. **Sin props** el mod
muestra un campo de ruta para escribir una y abrir su pestaña con Enter. La pestaña se cierra
como cualquier otra.

Las teclas del mod **llegan sólo desde el `keys.json` de la app**: un mod no auto-registra
atajos. El que lo deja listo es `setup-herdr-app.py` — crea el archivo con la sección si no
existe, o fusiona sólo esa sección conservando todas las demás, con copia previa en
`mod-backups/keys.json.bak-<stamp>`; si el archivo no parsea como JSON, no escribe nada.
`refresh-mod-clones.py` sigue sin tocarlo: no lo crea, ni lo edita, ni lo fusiona. A mano,
esto es lo que hay que agregar.

| Tecla | Acción | Qué hace |
|---|---|---|
| `Ctrl/Cmd+S` | `editor-green.save` | Guarda el archivo abierto |
| `Ctrl/Cmd+R` | `editor-green.reload` | Descarta los cambios sin guardar y relee el archivo |

El archivo vive junto al `settings.json` de la app: `~/.config/herdr-app/keys.json` en Linux,
`/mnt/c/Users/<USER_NAME>/.config/herdr-app/keys.json` desde WSL con Herdr en Windows. Si
**no existe todavía**, creálo entero con esto:

```json
{
  "mod:editor-green": {
    "ctrl-s": "editor-green.save",
    "ctrl-r": "editor-green.reload",
    "cmd-s": "editor-green.save",
    "cmd-r": "editor-green.reload"
  }
}
```

Si **ya existe**, agregá sólo la sección `"mod:editor-green"` dentro del objeto raíz, sin pisar
las demás:

```json
"mod:editor-green": {
  "ctrl-s": "editor-green.save",
  "ctrl-r": "editor-green.reload",
  "cmd-s": "editor-green.save",
  "cmd-r": "editor-green.reload"
}
```

El prefijo no es opcional: `keys.json` rechaza un `"save"` pelado con `unknown action "save"`.
La forma que acepta es `<mod>.<command>`, y el mod normaliza el sufijo, así que también sirven
`editor.save` o `editor-green.save` si la app deletrea la acción así. El descarte de
`Ctrl/Cmd+R` es deliberado: es la salida cuando la guarda se niega.

Límites del guardado: **local** pasa por `writeTextFile(path, text, expected)`, que compara
`expected` con el texto actual antes de escribir — si el archivo cambió por fuera, la guarda
se niega con aviso y no toca nada. **Remoto** re-lee y compara en la otra máquina y escribe
por base64 a un temporal que `mv -f` reemplaza en un rename atómico que conserva el modo del
archivo. El límite de lectura es **1 MiB en bytes**: lo que exceda abre sólo lectura. La
**guarda remota** lleva el texto en `argv`, y su techo es **360 KiB de UTF-8** por guardado.
Un archivo binario queda **sólo lectura**. Las teclas, de nuevo, sólo llegan de `keys.json`.

## El visor de archivos (`preview-green`)

Mod propio, incluido en el bundle del instalador junto al editor: abre **una imagen o un HTML en su
propia pestaña**, leyéndolo de la máquina del space. No reemplaza nada: `better-files` gana un acceso
**Ver** —el botón de la barra del visor o la entrada del menú contextual de la fila, que añade
`refresh-mod-clones.py`— que lanza la pestaña; también se abre desde la shell:

```sh
herdr-app do tab.new '{"mod":"preview-green","props":{"file":"/abs/path/img.png"}}'
herdr-app do tab.new '{"mod":"preview-green","props":{"file":"/abs/path/img.png","on":"dev-machine"}}'
```

`on` es una máquina de `hc machine ls`; sin ella, el archivo se busca en esta computadora. La pestaña
lleva el nombre del archivo y se cierra como cualquier otra.

Qué abre según la extensión, y los modos del selector de la barra:

| Extensión | Modos | Qué muestra |
|---|---|---|
| `png jpg jpeg gif webp` | Imagen | La imagen a su tamaño natural, escalada a la caja de la pestaña |
| `svg` | Imagen / Ver código | La imagen, y el botón **Ver código** pasa a su markup con colores de sintaxis |
| `html htm xhtml` | Estructura / Página / Fuente | **Estructura** la dibuja con el render de texto enriquecido de Herdr —títulos, listas, tablas, links—, **Página** la dibuja con el navegador de la máquina del archivo —CSS, JS y fuentes— y la muestra como imagen, y **Fuente** muestra el markup con colores |
| cualquier otra | — | Una frase que nombra el archivo y manda a **Edit** en la misma fila |

Toda imagen —Imagen, SVG y también **Página**— tiene zoom: **Ajustar** la mete en la caja de la pestaña sin pasar de 1:1, **1:1** la dibuja a su tamaño natural, y los pasos **− / +** (0,5 · 0,75 · 1 · 1,25 · 1,5 · 2) escalan esa misma captura, con el porcentaje en la barra.

Toda lectura corre en la máquina donde vive el archivo —la `on` de los props, si no la del space de la
pestaña—: `exec("sh", …, { on })` para los bytes de una imagen y `readTextFile(path, { on })` para el
texto de un HTML o un SVG, como el editor. Lo bajado se escribe en la caché del home de Herdr, en el
equipo donde corre la app, y ahí se dibuja: el archivo nunca se busca en esa computadora.

El transporte va en pedazos porque la salida de un `exec` tiene un techo propio: cada llamada lee
**2 MB** en base64 y los concatena hasta completar, con un tope de **50 MB** por archivo de imagen; un
HTML va entero, hasta los **1 MiB** de texto que trae una lectura. Mientras llegan los pedazos, el
cuerpo muestra el progreso —bytes bajados y pedazo n de m—, y la barra mantiene los chips de siempre
(`Preview`, `Loading…`, `read-only`) junto al nombre de la máquina de la lectura.

Lo bajado queda en la caché del home de Herdr, `data/preview-green/`, con clave
`FNV-1a(máquina, ruta, mtime, tamaño)` y el tamaño en hex — para un render de Página, también el modo y el viewport pliegan en el mismo hash—: un archivo sin cambios se dibuja desde la
caché sin bajar un byte otra vez, y un `mtime` nuevo vuelve a bajarlo. El runtime de mods de Herdr no
trae módulos de Node —no hay `fs` ni `crypto`—, así que los bytes se escriben con la API de texto de
Herdr y el shell del equipo (PowerShell en Windows, `sh` en el resto), y el hash es propio. La caché se poda a **200 archivos / 500 MB**,
primero los más viejos. Cada fallo nombra su causa en el cuerpo — el archivo no está, la máquina no
pudo correr el script, un pedazo falló, el header no se entendió, el archivo pasó el tope, el contenido
es binario —, nunca un panel vacío.

La imagen se escala a partir del tamaño leído del header —PNG, GIF, JPEG, WebP y el `width`/`height` o
el `viewBox` del SVG— porque la API de mods no tiene `object_fit` y `image()` estira el rectángulo que
recibe: medir es lo que evita deformar una foto de 3000×2000. Ese ajuste es el modo **Ajustar** de la barra; los pasos de zoom multiplican ese dibujo por una escala, sin pedir otra captura. Un tamaño que no se puede leer no se dibuja: mejor la frase que lo explica.

El HTML tiene además el modo **Página**: un navegador sin cabeza, **en la máquina donde vive el archivo** —ahí están sus assets, nunca en el equipo donde corre la app—, dibuja la página con su CSS y la devuelve como imagen. Por defecto el HTML abre ahí cuando esa máquina tiene navegador, y en **Estructura** cuando no. El dibujo es la primera franja de la página, a un viewport elegido —ancho **1200 · 900 · 420**, alto **2000 · 4000**, recordado para la próxima apertura—; si la página sigue más abajo, se corta ahí y la franja bajo la barra lo dice. Mientras la pestaña está abierta, el archivo se sigue solo: un `stat` cada **5 segundos** a su máquina relee **Estructura**/**Fuente** o re-dibuja **Página** en el lugar si cambió, conservando el modo; el botón **Refrescar** fuerza lo mismo, y los chips `siguiendo` y `desactualizado` de la barra dicen si lo que se ve es lo que hay en el archivo. Sin servidor de por medio —el render va por `file://`, no levanta uno—, una página que pide datos con `fetch()` en runtime puede quedar vacía: para leerla queda Estructura. `bmp`, `ico`,
`tiff` y PDF no entran: quedan en la frase de «no es imagen ni HTML» que manda a Edit. La máquina
remota necesita `sh`; sin él, el cuerpo lo dice. Como con el editor, acá no hay host de Herdr: la
conducta descrita la sostienen los tests de node del mod (`node --test mods/preview-green/`) y queda
por verificar en la máquina del usuario.

## Ajustar el fondo

`backgrounds/matrix-rain.png` es una imagen fija, no una animación: el fondo animado todavía no existe en Herdr. Se regula con `terminal_opacity` en `layouts/my-green.json`, hoy en `0.62`: más bajo (`0.55`) hay más lluvia, más alto (`0.7`) menos. Para quitarla, pon el `background` del nodo raíz en `"canvas"` y borra `terminal_opacity`.

## Tema de Gentle Shell

1. Copia [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/` (o a la carpeta `themes/` de `PI_CODING_AGENT_DIR`, si lo usas). Créala si no existe.
2. En Gentle Shell, ejecuta `/gentle:customize` y elige **Neon-Green** en **Theme**.

## Más

[Guía técnica](docs/guia-tecnica.md): qué se tocó en cada mod, por qué, cómo cambiar el logo o el tamaño del fondo, y cómo diagnosticar cuando algo no se ve.
