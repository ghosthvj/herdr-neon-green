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

## `refresh-mod-clones.py`

Es un solo archivo, con todo lo necesario adentro: puedes copiarlo solo a otra máquina. Hace tres cosas:

1. Clona los mods base de Herdr en sus versiones `-green` y les aplica las personalizaciones (colores, el logo, el modo `Zones`, el botón GitHub).
2. Re-aplica los parches del panel de GitHub si está instalado.
3. Instala el layout, los dos temas y `settings.json` cuando faltan. Si el archivo ya existe y difiere, lo reporta y no lo pisa: solo `--force` lo reemplaza, y guarda la copia previa en `mod-backups/`.

```sh
python3 refresh-mod-clones.py --dry-run            # no escribe nada
python3 refresh-mod-clones.py                      # todo
python3 refresh-mod-clones.py --only agents        # un mod (agents, spaces, tabs, workspace-chrome, workspace-status)
python3 refresh-mod-clones.py --only themes        # un grupo (layout, themes, settings)
python3 refresh-mod-clones.py --only github        # solo los parches del panel
```

Desde WSL con Herdr en Windows:

```sh
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app"
```

**Ojo:** el refresco no instala el fondo Matrix (`backgrounds/matrix-rain.png`) ni los mods de terceros. Esos van copiados a mano, como en los pasos de arriba.

## Ajustar el fondo

`backgrounds/matrix-rain.png` es una imagen fija, no una animación: el fondo animado todavía no existe en Herdr. Se regula con `terminal_opacity` en `layouts/my-green.json`, hoy en `0.62`: más bajo (`0.55`) hay más lluvia, más alto (`0.7`) menos. Para quitarla, pon el `background` del nodo raíz en `"canvas"` y borra `terminal_opacity`.

## Tema de Gentle Shell

1. Copia [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/` (o a la carpeta `themes/` de `PI_CODING_AGENT_DIR`, si lo usas). Créala si no existe.
2. En Gentle Shell, ejecuta `/gentle:customize` y elige **Neon-Green** en **Theme**.

## Más

[Guía técnica](docs/guia-tecnica.md): qué se tocó en cada mod, por qué, cómo cambiar el logo o el tamaño del fondo, y cómo diagnosticar cuando algo no se ve.
