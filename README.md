# herdr-neon-green

Personalización verde neón para [Herdr](https://github.com/herdrdev/herdr-app): dos temas, el layout `my-green`, mods para la barra lateral, un panel de GitHub Issues y un fondo Matrix que se ve detrás de los terminales. Incluye un tema a juego para Gentle Shell.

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

Para instalar o actualizar **Issues** desde el repositorio original, descarga [jankeesvw/herdr-issues](https://github.com/jankeesvw/herdr-issues) como ZIP o con:

```sh
git clone https://github.com/jankeesvw/herdr-issues.git
```

Copia la carpeta `mods/issues/` de ese repositorio dentro de `mods/` del directorio de Herdr. No necesitas copiar su layout: `my-green` ya integra el panel.

Para usar **Issues**, instala una versión reciente de [GitHub CLI](https://cli.github.com/) y ejecuta `gh auth login` en cada máquina donde corran los spaces que lo usen.

## Refrescar las personalizaciones

Después de actualizar Herdr, ejecuta `refresh-mod-clones.py` con Python 3. Puedes copiar solo ese archivo: las referencias y personalizaciones necesarias vienen incluidas.

```sh
python3 refresh-mod-clones.py --dry-run
python3 refresh-mod-clones.py
```

El primer comando muestra qué cambiaría; el segundo aplica los cambios a los mods `-green`. Si tu configuración de Herdr está en otra ruta, añade `--home "RUTA_A_HERDR"` a ambos comandos. En Windows, usa `py -3` en lugar de `python3` si tienes el lanzador de Python.

### Desde WSL si Herdr está instalado en Windows

Sustituye `<USER_NAME>` por tu usuario de Windows y ejecuta desde este repositorio en WSL:

```sh
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app" --dry-run
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app"
```

## Aplicar el tema de Gentle Shell

1. Copia [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/verde-neon-cyber.json`. Si usas `PI_CODING_AGENT_DIR`, copia el archivo a la carpeta `themes/` de ese directorio. Créala si no existe.
2. En Gentle Shell, ejecuta `/gentle:customize` y elige **Neon-Green** en **Theme**.

[Guía técnica: diseño, funcionamiento y diagnóstico](docs/guia-tecnica.md)
