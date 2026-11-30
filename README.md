# herdr-neon-green

Personalización verde neón para [Herdr](https://github.com/herdrdev/herdr-app): dos temas, el layout `my-green` —con las pestañas **Files**, **Changes** y **GitHub**—, mods para la barra lateral y un fondo Matrix que se ve detrás de los terminales. El panel de GitHub se descarga de [`herdr-github`](https://github.com/alarboulletmarin/herdr-github) y se ofrece como preview. Incluye un tema a juego para Gentle Shell.

![Herdr con el layout my-green y el tema Neon-Green de Gentle Shell](docs/herdr-neon-green.png)

## Instalar en Herdr

1. Descarga este repositorio con **Code → Download ZIP** o clónalo con `git clone https://github.com/ghosthvj/herdr-neon-green.git`.
2. Haz una copia de tu configuración actual. Copia `themes/`, `layouts/`, `mods/`, `backgrounds/` y `settings.json` al directorio de configuración de Herdr, conservando la estructura. No copies `gentle-shell/` ahí.

   | Sistema | Directorio de Herdr |
   |---|---|
   | Windows | `%USERPROFILE%\.config\herdr-app\` |
   | Linux y macOS | `~/.config/herdr-app/` |

3. En Herdr, usa `Ctrl+Shift+L` hasta llegar a `my-green`. En **Settings → Look**, elige `verde-neon-cyber` o `verde-neon-elegant`.

## Fondo Matrix

`backgrounds/matrix-rain.png` es la lluvia de katakana que se ve detrás de los terminales. Se ajusta con `terminal_opacity` en `layouts/my-green.json`: más bajo (`0.55`) hay más lluvia, más alto (`0.7`) menos. Para quitarla, pon el `background` del nodo raíz en `"canvas"` y borra `terminal_opacity`.

Es una imagen fija, no una animación: el fondo animado todavía no existe en Herdr. Para regenerarla y para el detalle técnico, mira la [guía técnica](docs/guia-tecnica.md#el-fondo-matrix-detrás-de-la-terminal).

## Descargar los mods externos

Para habilitar las pestañas **Files** y **Changes**, descarga [munza/herdr-mods](https://github.com/munza/herdr-mods) como ZIP o con:

```sh
git clone https://github.com/munza/herdr-mods.git
```

Desde ese repositorio, copia `better-files/mods/better-files/` y `better-changes/mods/better-changes/` dentro de `mods/` del directorio de Herdr. Sin ellos, esas dos pestañas quedan vacías.

## El panel GitHub (preview)

El panel viene de [`alarboulletmarin/herdr-github`](https://github.com/alarboulletmarin/herdr-github) (MIT) y, igual que `better-files` y `better-changes`, **no se incluye en este repo**: se descarga de su upstream.

```sh
git clone https://github.com/alarboulletmarin/herdr-github.git
```

Copia `mods/github/` y `mods/git/` de ese repositorio dentro de `mods/` del directorio de Herdr y aplicá los dos parches locales que describe la [guía técnica](docs/guia-tecnica.md#los-mods-github-y-git-terceros-con-un-parche-de-claves). Sin el segundo, el panel no sigue el repo del terminal cuando el space corre en una máquina; sin el primero, se pisan las claves de `localStorage` con el panel de Issues, si lo tenés instalado.

En ese panel hay issues, **pull requests** (draft, review y checks), **CI** con re-ejecución de workflows, milestones, projects y un board de stages. Su diálogo de cambios abre `mods/git`, que no tiene botón propio: se llega solo desde el panel. La pestaña Changes sigue siendo `better-changes`.

Necesita [GitHub CLI](https://cli.github.com/) con `gh auth login`. Los projects además piden el scope `read:project`.

## Refrescar las personalizaciones

Después de actualizar Herdr, ejecuta `refresh-mod-clones.py` con Python 3. Puedes copiar solo ese archivo: las referencias, las personalizaciones y los cuatro archivos propios (el layout `layouts/my-green.json`, los dos temas `themes/verde-neon-*.json` y `settings.json`) vienen incluidos.

```sh
python3 refresh-mod-clones.py --dry-run
python3 refresh-mod-clones.py
```

El primer comando muestra qué cambiaría; el segundo aplica los cambios a los mods `-green`. Además, en una instalación limpia deja el layout, los dos temas y `settings.json` en su sitio: si el archivo no existe lo escribe y lo reporta como _creado_, si ya coincide con el que trae el script no lo toca, y si difiere (típicamente porque lo editaste a mano) lo reporta y no lo reemplaza. Sólo `--force` sustituye esos archivos que difieren, y primero mueve el anterior a `mod-backups/` para que nada se pierda. Con `--only layout`, `--only themes` o `--only settings` instalas solamente uno de esos grupos; con los nombres de los mods (`--only agents`, `--only tabs`, …) se refrescan los clones de siempre. Si tu configuración de Herdr está en otra ruta, añade `--home "RUTA_A_HERDR"` a ambos comandos. En Windows, usa `py -3` en lugar de `python3` si tienes el lanzador de Python.

### Desde WSL si Herdr está instalado en Windows

Sustituye `<USER_NAME>` por tu usuario de Windows y ejecuta desde este repositorio en WSL:

```sh
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app" --dry-run
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app"
```

Lo que el refresco **no** instala: el fondo Matrix (`backgrounds/matrix-rain.png`), los mods `mods/github` y `mods/git` del panel de GitHub, y los mods externos `better-files` y `better-changes` siguen copiados o descargados a mano, como en los pasos de arriba. Ni `--force` ni `--only` los toca.

## Aplicar el tema de Gentle Shell

1. Copia [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/verde-neon-cyber.json`. Si usas `PI_CODING_AGENT_DIR`, copia el archivo a la carpeta `themes/` de ese directorio. Créala si no existe.
2. En Gentle Shell, ejecuta `/gentle:customize` y elige **Neon-Green** en **Theme**.

[Guía técnica: diseño, funcionamiento y diagnóstico](docs/guia-tecnica.md)
