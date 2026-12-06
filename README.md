# herdr-neon-green

Verde neón para [Herdr](https://github.com/herdrdev/herdr-app): el logo de **ghosthvj** en la barra lateral, las tarjetas de spaces, la barra de estado con CPU, memoria y disco del equipo, dos temas, el layout `my-green` y un fondo Matrix detrás de los terminales. Incluye el tema a juego para Gentle Shell.

![Herdr con el layout my-green](docs/herdr-neon-green.png)

## Requisitos

- **Herdr** instalado y abierto al menos una vez. La app crea sola los mods base (`agents`, `spaces`, `tabs`, `workspace-chrome`, `workspace-status`) en su directorio de configuración; de ahí salen los clones que pinta este repo.
- **Python 3** para `refresh-mod-clones.py` y para el sondeo de CPU, memoria y disco de la barra de estado: corre **en la máquina del space** (la fuente viaja dentro del mod) y prueba `python3` primero y `python` después, recordando el que responde; la máquina remota necesita al menos uno de los dos.
- Opcional: **GitHub CLI** con `gh auth login` para el panel de GitHub (los projects piden además el scope `read:project`).

## Instalar desde cero

1. Clona el repositorio:

   ```sh
   git clone https://github.com/ghosthvj/herdr-neon-green.git
   cd herdr-neon-green
   ```

2. Copia estas cinco entradas al directorio de configuración de Herdr, conservando la estructura. El resto del repo —`gentle-shell/`, `docs/` y los scripts— se queda donde está:

   | Copia | Qué es |
   |---|---|
   | `themes/` | los dos temas, `verde-neon-cyber` y `verde-neon-elegant` |
   | `layouts/` | el layout `my-green` |
   | `mods/` | los cinco mods ya pintados: cuatro del sidebar y la barra de estado |
   | `backgrounds/` | la lluvia de katakana |
   | `settings.json` | activa el tema Cyber y las fuentes |

   | Sistema | Directorio de Herdr |
   |---|---|
   | Windows | `%USERPROFILE%\.config\herdr-app\` |
   | Linux y macOS | `~/.config/herdr-app/` |

3. Trae los mods de terceros desde sus repos (siguiente sección) y déjalos dentro de `mods/`.

4. Aplica los parches y verifica los clones:

   ```sh
   python3 refresh-mod-clones.py --dry-run   # muestra qué haría
   python3 refresh-mod-clones.py             # lo aplica
   ```

   En Windows, `py -3` en lugar de `python3`. Si tu configuración está en otra ruta, agrega `--home "RUTA"` a los dos comandos.

5. En Herdr: `Ctrl+Shift+L` hasta llegar a `my-green`, y en **Settings → Look** elige `verde-neon-cyber` o `verde-neon-elegant`. Herdr recarga los mods solo, no hace falta reiniciar.

## Los mods de terceros

Los paneles de archivos, cambios y GitHub no se incluyen en este repo: se bajan de sus upstreams y se copian dentro de `mods/`.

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

**Ojo:** el refresco no instala el fondo Matrix (`backgrounds/matrix-rain.png`) ni los mods de terceros. Esos van copiados a mano, como en los pasos de arriba.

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
atajos, y ese archivo es de la persona, así que el instalador no lo crea, ni lo edita, ni lo
fusiona. Queda a mano; esto es lo que hay que agregar.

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

## Más

[Guía técnica](docs/guia-tecnica.md): qué se tocó en cada mod, por qué, cómo cambiar el logo o el tamaño del fondo, y cómo diagnosticar cuando algo no se ve.
