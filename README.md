# herdr-neon-green

Personalización verde neón para [Herdr](https://github.com/herdrdev/herdr-app): dos temas, el layout `my-green`, mods para la barra lateral y un panel de GitHub Issues. Incluye un tema a juego para Gentle Shell.

![Herdr con el layout my-green y el tema Neon-Green de Gentle Shell](docs/herdr-neon-green.png)

## Instalar en Herdr

1. Descargá este repo con **Code → Download ZIP** o clonalo con `git clone https://github.com/ghosthvj/herdr-neon-green.git`.
2. Hacé una copia de tu configuración actual. Copiá `themes/`, `layouts/`, `mods/` y `settings.json` al directorio de configuración de Herdr, conservando la estructura. No copies `gentle-shell/` ahí.

   | Sistema | Directorio de Herdr |
   |---|---|
   | Windows | `%USERPROFILE%\.config\herdr-app\` |
   | Linux y macOS | `~/.config/herdr-app/` |

3. En Herdr, usá `Ctrl+Shift+L` hasta llegar a `my-green`. En **Settings → Look**, elegí `verde-neon-cyber` o `verde-neon-elegant`.

## Descargar los mods externos

Para habilitar las pestañas **Files** y **Changes**, descargá [munza/herdr-mods](https://github.com/munza/herdr-mods) como ZIP o con:

```sh
git clone https://github.com/munza/herdr-mods.git
```

Desde ese repo, copiá `better-files/mods/better-files/` y `better-changes/mods/better-changes/` dentro de `mods/` del directorio de Herdr. Sin ellos, esas dos pestañas quedan vacías.

El mod **Issues** ya viene incluido. Para usarlo, instalá una versión reciente de [GitHub CLI](https://cli.github.com/) y ejecutá `gh auth login` en cada máquina donde corran los spaces que lo usen.

## Refrescar las personalizaciones

Después de actualizar Herdr, ejecutá desde este repo con Python 3:

```sh
python3 refresh-mod-clones.py --dry-run
python3 refresh-mod-clones.py
```

El primer comando muestra qué cambiaría; el segundo aplica los cambios a los mods `-green`. Si tu configuración de Herdr está en otra ruta, agregá `--home "RUTA_A_HERDR"` a ambos comandos. En Windows, usá `py -3` en lugar de `python3` si tenés el lanzador de Python.

### Desde WSL si Herdr está instalado en Windows

Reemplazá `<USER_NAME>` por tu usuario de Windows y ejecutá desde este repo en WSL:

```sh
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app" --dry-run
python3 refresh-mod-clones.py --home "/mnt/c/Users/<USER_NAME>/.config/herdr-app"
```

## Aplicar el tema de Gentle Shell

1. Copiá [`gentle-shell/themes/verde-neon-cyber.json`](gentle-shell/themes/verde-neon-cyber.json) a `~/.gentle-shell/agent/themes/verde-neon-cyber.json`. Si usás `PI_CODING_AGENT_DIR`, copiá el archivo a la carpeta `themes/` de ese directorio. Creala si no existe.
2. En Gentle Shell, ejecutá `/gentle:customize` y elegí **Neon-Green** en **Theme**.

[Guía técnica: diseño, funcionamiento y diagnóstico](docs/guia-tecnica.md)
