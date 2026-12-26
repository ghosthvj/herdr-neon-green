# herdr-neon-green

Verde neón para [Herdr](https://github.com/herdrdev/herdr-app): el logo de **ghosthvj** en la barra lateral, las tarjetas de spaces, la barra de estado con CPU, memoria y disco del equipo, los medidores de proveedores de Pi (NaN, Codex y Claude) en el pie del sidebar, dos temas, el layout `my-green` y un fondo Matrix detrás de los terminales. Incluye el tema a juego para Gentle Shell.

![Herdr con el layout my-green](docs/herdr-neon-green.png)

## Requisitos

- **Herdr** instalado y abierto al menos una vez. La app crea sola los mods base (`agents`, `spaces`, `tabs`, `workspace-chrome`, `workspace-status`) en su directorio de configuración; de ahí salen los clones que pinta este repo.
- **Python 3** para `setup-herdr-app.py` y `refresh-mod-clones.py`, y para el sondeo de CPU, memoria y disco de la barra de estado: corre **en la máquina del space** (la fuente viaja dentro del mod) y prueba `python3` primero y `python` después, recordando el que responde; la máquina remota necesita al menos uno de los dos.
- Opcional: **GitHub CLI** con `gh auth login` para el panel de GitHub (los projects piden además el scope `read:project`).
- Opcional: las **credenciales de Pi** guardadas en `~/.gentle-shell/agent` o `~/.pi/agent` (la API key de NaN, la sesión OAuth de Codex y/o la de Claude) para las **pestañas de proveedores** del pie del sidebar: el mod las lee de ahí, consulta el endpoint de uso de cada proveedor una vez por minuto —solo GETs, nunca refresca tokens— y no las guarda ni las muestra. Si Pi vive en una máquina de Herdr (Add machine, por SSH), el probe corre ahí vía `exec` y a la ventana solo vuelven las lecturas.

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
   `refresh-mod-clones.py`, que instala los temas, el layout, `settings.json`, el mod del
   editor y los cinco clones `-green`:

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

   En Windows, `py -3` en lugar de `python3`. Si tu configuración está en otra ruta, agrega `--home "RUTA"` a los dos comandos.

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

Al árbol de archivos (`better-files`) le pasa lo mismo, y los accesos **Edit** van en dos lugares: **clic en el árbol = vista previa de sólo lectura** en el panel central, tal como viene de upstream, y sobre esa barra un botón **Edit** —en `mods/better-files/views/viewer.js`— que abre el mismo archivo en el mod del editor (`editor-green`) en una pestaña nueva; y en el menú contextual del archivo —`mods/better-files/views/context-menu.js`— una entrada **Edit** al lado de «Open in new tab», que abre lo mismo. En ambos casos en la máquina donde vive el archivo. Lo añade `refresh-mod-clones.py` —en la corrida normal, o con `--only better-files`, que parchea todos los archivos del mod—: idempotente (si ya está, «up to date» y no escribe), con copia previa en `mod-backups/` y verificación con `node --check`. Si `better-files` no está instalado, lo reporta como opcional y la corrida sigue con código 0; si el upstream cambió de forma, avisa y deja el archivo solo — el árbol sigue funcionando, sólo falta el acceso; y si el archivo de algún parche no vén en la versión instalada del mod (una vieja puede traer archivos de menos), lo avisa sin fallar la corrida y parchea el resto.

## `refresh-mod-clones.py`

Es un solo archivo, con todo lo necesario adentro: puedes copiarlo solo a otra máquina. Hace tres cosas:

1. Clona los mods base de Herdr en sus versiones `-green` y les aplica las personalizaciones (colores, el logo, el modo `Zones`, el botón GitHub).
2. Re-aplica los parches de los mods de terceros instalados: `github`, y en `better-files` los dos accesos **Edit** del visor (botón de la barra y entrada del menú contextual).
3. Instala el layout, los dos temas, `settings.json` y el mod del editor cuando faltan. Si el archivo ya existe y difiere, lo reporta y no lo pisa: solo `--force` lo reemplaza, y guarda la copia previa en `mod-backups/`.

```sh
python3 refresh-mod-clones.py --dry-run            # no escribe nada
python3 refresh-mod-clones.py                      # todo
python3 refresh-mod-clones.py --only agents        # un mod (agents, spaces, tabs, workspace-chrome, workspace-status)
python3 refresh-mod-clones.py --only themes        # un grupo (layout, themes, settings, editor)
python3 refresh-mod-clones.py --only editor        # sólo el mod del editor; funciona en un home limpio
python3 refresh-mod-clones.py --only github        # solo los parches del panel
python3 refresh-mod-clones.py --only better-files  # sólo los accesos Edit del árbol de archivos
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

Se abre una pestaña así —desde la shell o desde un mod con `run()`—, o con los accesos **Edit** de `better-files`: el botón de la barra del visor o la entrada **Edit** del menú contextual de un archivo (los añade `refresh-mod-clones.py`; el clic en el árbol sigue abriendo la vista previa de sólo lectura):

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

## Ajustar el fondo

`backgrounds/matrix-rain.png` es una imagen fija, no una animación: el fondo animado todavía no existe en Herdr. Se regula con `terminal_opacity` en `layouts/my-green.json`, hoy en `0.62`: más bajo (`0.55`) hay más lluvia, más alto (`0.7`) menos. Para quitarla, pon el `background` del nodo raíz en `"canvas"` y borra `terminal_opacity`.

## Tema de Gentle Shell

1. Copia [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/` (o a la carpeta `themes/` de `PI_CODING_AGENT_DIR`, si lo usas). Créala si no existe.
2. En Gentle Shell, ejecuta `/gentle:customize` y elige **Neon-Green** en **Theme**.

## Tema de la app Gentle Shell (`gentle-shell-gpui`)

Tres variantes de la misma paleta, cada una con su fondo animado propio. Van en la carpeta de temas de la app, **no** en `~/.gentle-shell/agent/themes/`: el esquema de Pi rechaza la clave `background`.

| Tema | Archivos | Fondo animado |
|---|---|---|
| **Verde Neon Matrix** | `verde-neon-matrix.json` + `verde-neon-matrix.js` | Escena de lluvia de glifos: columnas verdes, una cyan y una magenta cada tanto, con velo `0.5` sobre la conversación. Dibuja siempre las mismas formas, así la ventana interpola el movimiento entre cuadros calculados (20/60 fps). |
| **Verde Neon Horizonte** | `verde-neon-horizonte.json` | Capas GPU: estrellas, aurora verde→cyan, siluetas `@still`, agua con destellos y lluvia fina de partículas; velo `0.35`. |
| **Verde Neon Brasas** | `verde-neon-brasas.json` | Dos halos radiales que respiran en las esquinas, polvo y brasas neón flotando; velo `0.2`, sin shaders ni escena. |

1. Copia `gentle-shell-gpui/themes/` a la carpeta de datos de la app, dentro de `themes/`:

   | Sistema | Carpeta |
   |---|---|
   | Linux | `~/.local/share/gentle-shell-gpui/themes/` (o `$XDG_DATA_HOME/gentle-shell-gpui/themes/`) |
   | macOS | `~/Library/Application Support/gentle-shell-gpui/themes/` |
   | Windows | `%APPDATA%\gentle-shell-gpui\themes\` |

   El `.json` y, solo para Matrix, su `.js` al lado. Si usás `GENTLE_SHELL_GPUI_DATA_DIR`, es esa carpeta.
2. La app relee la carpeta cada 2 s: no hace falta reiniciar. Elegí el tema en **Configuration › Theme › Animated backgrounds** y mirá el costo del cuadro en `themes/previews/<stem>.txt` y los cuatro momentos en `previews/<stem>.png`, que la app escribe solos.
3. **Scene motion** (Configuración › Appearance) decide el ritmo: Fluid 60 fps, Smooth 20 (por defecto), Calm 12, Still; en batería o con `prefers-reduced-motion` se aquieta solo. **Decorations** esconde el fondo sin cambiar los colores, y **Transparency** deja ver el fondo a través de los paneles de vidrio.

Diseño: [`design/fondo-animado-gpui/`](design/fondo-animado-gpui/) tiene los tres artboards (Lluvia Matrix, Horizonte Neón, Brasas y scanlines) que estas variantes implementan, y [`design/system.md`](design/system.md) los tokens que comparten.

## Más

[Guía técnica](docs/guia-tecnica.md): qué se tocó en cada mod, por qué, cómo cambiar el logo o el tamaño del fondo, y cómo diagnosticar cuando algo no se ve.
