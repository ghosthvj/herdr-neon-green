# Spaces como tarjetas (`spaces-green`)

Implementar el artboard `design/spaces-panel/02-tarjetas-de-proyecto.html` en el mod `spaces-green`.
El directorio `design/` **no se versiona** (está en `.gitignore`): el artboard vive sólo en la máquina.
La fuente de verdad es `refresh-mod-clones.py` (`RULES["spaces"]`), no el clon: el clon se regenera desde
el mod `spaces` que trae Herdr en cada refresh, así que un cambio editado sólo en el clon se pierde.

Restricción que manda sobre todo: **el comportamiento se conserva**. La tarjeta cambia la anatomía visual,
no la interacción: click para cambiar de space, click derecho para el menú, arrastre para reordenar con su
línea de inserción, fondo `raised` en el activo, y el modo riel (colapsado) intacto.

## Specs

- **S1** — «Implement the design artboard design/spaces-panel/02-tarjetas-de-proyecto.html», con su
  tradeoff: «Cada space es una tarjeta con chip de color, rama, sincronía y actividad: el estado se lee por
  forma, no por texto. Cuesta altura — 4 o 5 tarjetas donde hoy entran 8.»
- **S2** — «No necesitamos relog en los spaces.»
- **S3** — «Los separadores por maquinas me gustan los del artboard 1 "Tabla de proyectos"» (etiqueta en
  versalitas + filete de 1 px hasta el borde, sin ícono).

## Tasks

- **T1** — `RULES["spaces"]`: agregar `agents` al import de `herdr`, insertar el método `card()` y hacer que
  `grouped()` dibuje con `this.card` en vez de `this.row`. `row()` y `gitTail()` quedan en el archivo como
  código muerto a propósito: borrarlos exigiría una regla de 75 líneas que se rompe con cada refresh de
  upstream, y el script se niega entero cuando una regla no matchea. Tests: `node --check` del generado.
- **T2** — `RULES["spaces"]`: encabezado de máquina con el separador del artboard 01 (versalitas + filete),
  ícono sólo en modo riel, donde el riel lo necesita para identificarse.
- **T3** — Regenerar el clon (`--only spaces --no-backup`), verificar idempotencia, sincronizar el espejo
  `mods/spaces-green/main.js`.
- **T4** — Actualizar el README donde describe los altos de fila del panel de spaces (30 px de fila).

## Log

- **L1** — «Implement the design artboard design/spaces-panel/02-tarjetas-de-proyecto.html» (handoff del
  canvas, artboard elegido del diseño `spaces-panel`).
- **L2** — «No necesitamos relog en los spaces.» (comentario `7z42yylr` del canvas).
- **L3** — «Los separadores por maquinas me gustan los del artboard 1 "Tabla de proyectos"» (comentario
  `rmfjtin2` del canvas).

## Estado

- **T1-T4 hechas** en `refresh-mod-clones.py` (`RULES["spaces"]`, 5 reglas nuevas + la constante `SPACES_CARD`),
  clon regenerado y espejo sincronizado. Evidencia: `patch 106 lines vs upstream · node --check ok`, segunda
  corrida `already matches` (idempotente), `node --check` sobre el espejo, y las tallas del generado
  comprobadas (11.5 / 12 / 14 / 9).
- Sin commit: el handoff no commitea.
- **Sin verificación visual**: en esta máquina no hay `herdr-app` ni app corriendo, así que el render real se
  confirma recién en la máquina Windows.
- **L4** — «si, haz las dos refinaciones, "no agents" solo cuando la tarjeta esté activa o al hacer hover y en
  los avatares de los agentes usar los glifos de los programas»: tercera línea con `h(16)` fijo (el alto no
  cambia), `on_hover` propio en `this.hot` —separado de `this.over`, que es el arrastre— y `glyphOf(agent)`
  que usa `program.icon`/`program.tint` con la rosa de `agents-green` para gentle-shell. El artboard 02 se
  actualizó igual: la fila queda vacía en vez de decir «sin agentes». `patch 122 lines`.
- **L5** — «en esta captura facturas está en hover. Creo que con el hover activo casi no se ve el texto»: el
  hover rellenaba la tarjeta con `t.hover` sólido (`#1E4D35`) y ahí `t.muted`/`t.dim` caían por debajo de AA.
  Ahora es un lavado `t.hover + "40"` (25 %), el truco de alfa que ya usaban los clones. Artboard 02 igual.
- **L6** — «Implement the design artboard design/spaces-avatar/03-inicial-sin-color.html»: el chip de color del
  space pasa a ser la inicial sola, `w(11)` en `t.dim` y sin caja, escrita `text_size(10.5)` en la regla para
  que el bump la deje en 12. El color del space sigue vivo en `fill`, que usa el avatar de reserva del agente
  cuando el programa no aporta glifo. `patch 124 lines`.
- **L7** — «revierte los cambios referentes al artboart!! se seleccionó uno equivocado!! manten la franja verde
  de done»: L6 queda revertida — el chip de color vuelve tal cual estaba— y se conserva sólo el filete verde
  de `done`. El diff sin commitear es exactamente esa línea (`edge`) en el script y en el espejo.
- **L8** — «el que quiero implementar es el artboart "Carpeta tintada" el que usa las carpetas con los
  colores!»: el chip pasa a `svg("mods/workspace-chrome/folder.svg").size(15).text_color(fill)` — el folder
  de Lucide que ya trae Herdr, en outline con `currentColor`, así que el color del space va en el trazo.
  `patch 124 lines`, idempotente.
