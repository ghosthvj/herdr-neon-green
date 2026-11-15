# DESIGN.md — Sistema de diseño verde neón

Guía de uso de dos temas visuales basados en el verde neón: **Cyber** (agresivo, estilo cyberpunk) y **Elegant** (sofisticado y sobrio). Está pensada para la página web y para aplicaciones de escritorio que aceptan estilos personalizados.

---

## 1. Principios

1. **Fondos oscuros siempre.** El neón solo brilla sobre negros y verdes muy profundos. No existe versión sobre fondo claro en este sistema.
2. **El verde manda, el resto acompaña.** El color primario es el protagonista; los acentos de contraste se usan con mucha moderación.
3. **Regla 60-30-10.**
   - 60 %: fondos (`--bg`, `--surface`).
   - 30 %: paneles, bordes y texto (`--panel`, `--line`, `--text`, `--text-muted`).
   - 10 %: color de acción (`--primary`, `--secondary`, `--accent`).
4. **El brillo comunica énfasis.** Si todo brilla, nada destaca. Reserva el glow para lo interactivo o lo importante.
5. **Mismos nombres, distintos valores.** Ambos temas usan los mismos nombres de variable, de modo que cambiar de tema es cambiar un único atributo.

---

## 2. Tema Cyber (agresivo)

Estética: terminal futurista, neones saturados, bordes luminosos, contraste alto.

### 2.1 Paleta

| Token | Nombre | Hex | Uso |
|---|---|---|---|
| `--bg` | Fondo vacío | `#04080A` | Fondo de página o ventana |
| `--surface` | Superficie | `#0A1410` | Barras laterales, cabeceras, tarjetas base |
| `--panel` | Panel violeta | `#160D2B` | Modales, paneles flotantes, bloques destacados |
| `--line` | Línea neón tenue | `#1E4D35` | Bordes, separadores |
| `--text` | Texto | `#D7FFE8` | Texto principal |
| `--text-muted` | Texto secundario | `#6FA38A` | Etiquetas, ayudas, metadatos |
| `--primary` | Verde neón | `#39FF14` | Botón principal, estado activo, marca |
| `--secondary` | Cian eléctrico | `#00F0FF` | Enlaces, selección, información |
| `--accent` | Magenta láser | `#FF00E5` | Hover especial, detalles, etiquetas |
| `--warning` | Amarillo alerta | `#FFE600` | Avisos y estados críticos |

### 2.2 Variables CSS

```css
[data-theme="cyber"] {
  --bg: #04080A;
  --surface: #0A1410;
  --panel: #160D2B;
  --line: #1E4D35;
  --text: #D7FFE8;
  --text-muted: #6FA38A;

  --primary: #39FF14;
  --secondary: #00F0FF;
  --accent: #FF00E5;
  --warning: #FFE600;

  --on-primary: #04120A;
  --on-accent: #2A0024;

  --glow-sm: 0 0 6px var(--primary);
  --glow-md: 0 0 6px var(--primary), 0 0 22px rgba(57, 255, 20, .55);
  --glow-lg: 0 0 8px var(--primary), 0 0 28px rgba(57, 255, 20, .6), 0 0 60px rgba(57, 255, 20, .25);
  --text-glow: 0 0 6px var(--primary), 0 0 18px rgba(57, 255, 20, .6);

  --radius: 2px;
  --border-width: 1.5px;
}
```

### 2.3 Carácter visual

- Esquinas casi rectas (`2px`) o cortadas en diagonal con `clip-path`.
- Bordes de `1.5px` con `--glow-sm` o `--glow-md`.
- Tipografía monoespaciada o angulosa, mayúsculas en etiquetas y botones, con `letter-spacing` amplio.
- Se permiten efectos extra con moderación: líneas de escaneo (scanlines), parpadeo leve en cursores y glitch breve al pasar el ratón.
- Magenta y cian pueden convivir con el verde, pero nunca los tres con brillo intenso en el mismo componente.

---

## 3. Tema Elegant (sofisticado)

Estética: esmeralda profundo, menta luminosa y un toque de champán. Brillo apenas perceptible.

### 3.1 Paleta

| Token | Nombre | Hex | Uso |
|---|---|---|---|
| `--bg` | Fondo | `#0A1210` | Fondo de página o ventana |
| `--surface` | Superficie | `#111E19` | Barras laterales, cabeceras, tarjetas base |
| `--panel` | Panel | `#182A23` | Modales, paneles flotantes |
| `--line` | Línea | `#27443B` | Bordes, separadores |
| `--text` | Texto | `#EAF2EC` | Texto principal |
| `--text-muted` | Texto secundario | `#8CA399` | Etiquetas, ayudas, metadatos |
| `--primary` | Menta luminosa | `#7CFFB2` | Botón principal, estado activo, marca |
| `--secondary` | Esmeralda | `#2FD08C` | Enlaces, selección, iconos |
| `--accent` | Champán | `#D9C28A` | Detalles premium, títulos destacados, insignias |
| `--muted-accent` | Salvia | `#9DB8A8` | Iconos secundarios, estados inactivos |

### 3.2 Variables CSS

```css
[data-theme="elegant"] {
  --bg: #0A1210;
  --surface: #111E19;
  --panel: #182A23;
  --line: #27443B;
  --text: #EAF2EC;
  --text-muted: #8CA399;

  --primary: #7CFFB2;
  --secondary: #2FD08C;
  --accent: #D9C28A;
  --muted-accent: #9DB8A8;
  --warning: #D9C28A;

  --on-primary: #06201A;
  --on-accent: #2A2108;

  --glow-sm: 0 0 6px rgba(124, 255, 178, .18);
  --glow-md: 0 0 12px rgba(124, 255, 178, .25);
  --glow-lg: 0 0 20px rgba(124, 255, 178, .3);
  --text-glow: none;

  --radius: 10px;
  --border-width: 1px;
}
```

### 3.3 Carácter visual

- Esquinas redondeadas (`8–12px`), bordes finos de `1px`.
- Tipografía sans limpia para interfaz y un serif fino opcional para títulos.
- El glow es un halo muy suave, solo en hover, foco o elementos activos.
- El champán se usa como acento escaso: un título, una insignia, una línea decorativa.
- Sin parpadeos, sin glitch, sin scanlines.

---

## 4. Tipografía

| Rol | Cyber | Elegant |
|---|---|---|
| Interfaz | `"JetBrains Mono", "Fira Code", monospace` | `"Inter", "Segoe UI", system-ui, sans-serif` |
| Títulos | `"Orbitron", "Rajdhani", sans-serif` | `"Playfair Display", "Cormorant Garamond", serif` |
| Código | `"JetBrains Mono", monospace` | `"JetBrains Mono", monospace` |

Directivas:
- Cuerpo de texto: 15–16 px, `line-height` 1.6.
- Cyber: etiquetas y botones en mayúsculas con `letter-spacing: .08em`.
- Elegant: títulos en peso 500–600, sin mayúsculas forzadas.
- Pon siempre una fuente de respaldo del sistema, porque las apps de escritorio pueden no tener instaladas las fuentes decorativas.

---

## 5. Espaciado y forma

| Token | Valor |
|---|---|
| Escala de espaciado | 4, 8, 12, 16, 24, 32, 48 px |
| Radio Cyber | 2 px |
| Radio Elegant | 10 px |
| Grosor de borde Cyber | 1.5 px |
| Grosor de borde Elegant | 1 px |

---

## 6. Componentes

### 6.1 Botón principal

```css
.btn-primary {
  background: var(--primary);
  color: var(--on-primary);
  border: var(--border-width) solid var(--primary);
  border-radius: var(--radius);
  padding: 10px 20px;
  font-weight: 600;
  cursor: pointer;
  transition: box-shadow .2s, transform .1s;
}
.btn-primary:hover { box-shadow: var(--glow-md); }
.btn-primary:active { transform: scale(.98); }
.btn-primary:focus-visible { outline: 2px solid var(--secondary); outline-offset: 2px; }
```

### 6.2 Botón secundario (contorno)

```css
.btn-outline {
  background: transparent;
  color: var(--primary);
  border: var(--border-width) solid var(--primary);
  border-radius: var(--radius);
  padding: 10px 20px;
}
.btn-outline:hover { box-shadow: var(--glow-sm), inset 0 0 8px rgba(57, 255, 20, .2); }
```

### 6.3 Campo de texto

```css
.input {
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 10px 12px;
}
.input::placeholder { color: var(--text-muted); }
.input:focus { border-color: var(--primary); box-shadow: var(--glow-sm); outline: none; }
```

### 6.4 Tarjeta

```css
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 16px;
}
.card--highlight { background: var(--panel); border-color: var(--primary); box-shadow: var(--glow-sm); }
```

### 6.5 Enlace

```css
a { color: var(--secondary); text-decoration: none; }
a:hover { text-decoration: underline; text-underline-offset: 3px; }
```

### 6.6 Texto con brillo (solo títulos puntuales)

```css
.glow-text { color: var(--primary); text-shadow: var(--text-glow); }
```

---

## 7. Niveles de brillo

| Nivel | Variable | Cuándo |
|---|---|---|
| Ninguno | (sin sombra) | Texto de lectura, tablas, formularios largos |
| Suave | `--glow-sm` | Foco de campos, hover de tarjetas |
| Medio | `--glow-md` | Botones principales, elementos activos |
| Fuerte | `--glow-lg` | Un único elemento héroe por pantalla (logo, título principal) |

Regla: **máximo un elemento con `--glow-lg` por pantalla.**

---

## 8. Accesibilidad y contraste

Ratios calculados según WCAG 2.1 (mínimo 4.5:1 para texto normal, 3:1 para texto grande y componentes de interfaz).

### Cyber

| Combinación | Ratio |
|---|---|
| Texto sobre fondo | 18.5:1 |
| Texto secundario sobre fondo | 7.0:1 |
| Texto secundario sobre superficie | 6.5:1 |
| Texto sobre panel violeta | 17.2:1 |
| Verde neón sobre fondo | 14.8:1 |
| Cian sobre fondo | 14.3:1 |
| Magenta sobre fondo | 6.1:1 |
| Amarillo sobre fondo | 15.9:1 |
| Texto oscuro sobre verde neón | 14.1:1 |
| Texto oscuro sobre magenta | 5.7:1 |

### Elegant

| Combinación | Ratio |
|---|---|
| Texto sobre fondo | 16.6:1 |
| Texto secundario sobre fondo | 7.1:1 |
| Texto secundario sobre superficie | 6.4:1 |
| Texto sobre panel | 13.2:1 |
| Menta sobre fondo | 15.2:1 |
| Esmeralda sobre fondo | 9.5:1 |
| Champán sobre fondo | 10.9:1 |
| Texto oscuro sobre menta | 13.7:1 |
| Texto oscuro sobre esmeralda | 8.6:1 |

Directivas:
- Sobre colores neón usa **siempre texto oscuro** (`--on-primary`, `--on-accent`), nunca blanco.
- No transmitas información solo con el color: añade icono, texto o forma.
- Respeta `prefers-reduced-motion`: desactiva parpadeos, glitch y animaciones de brillo.

```css
@media (prefers-reduced-motion: reduce) {
  * { animation: none !important; transition: none !important; }
}
```

---

## 9. Cambio de tema en la web

```html
<html data-theme="cyber">
```

```js
const root = document.documentElement;
const saved = localStorage.getItem("theme");
root.dataset.theme = saved || "cyber";

function setTheme(name) {
  root.dataset.theme = name;          // "cyber" | "elegant"
  localStorage.setItem("theme", name);
}
```

Estilos base compartidos:

```css
body {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-ui, system-ui, sans-serif);
}
```

---

## 10. Aplicación en apps de escritorio

Equivalencia entre los tokens de este sistema y los campos habituales de los temas personalizados:

| Token | Fondo de editor | Barra lateral | Texto | Cursor / selección | Enlaces | Error / aviso |
|---|---|---|---|---|---|---|
| Cyber | `--bg` | `--surface` | `--text` | `--primary` | `--secondary` | `--warning` / `--accent` |
| Elegant | `--bg` | `--surface` | `--text` | `--primary` | `--secondary` | `--accent` |

### Esquema de colores de terminal (ANSI)

**Cyber**

| Color | Hex |
|---|---|
| Fondo | `#04080A` |
| Primer plano | `#D7FFE8` |
| Cursor | `#39FF14` |
| Selección | `#1E4D35` |
| Negro | `#0A1410` |
| Rojo | `#FF3B6B` |
| Verde | `#39FF14` |
| Amarillo | `#FFE600` |
| Azul | `#00A8FF` |
| Magenta | `#FF00E5` |
| Cian | `#00F0FF` |
| Blanco | `#D7FFE8` |

**Elegant**

| Color | Hex |
|---|---|
| Fondo | `#0A1210` |
| Primer plano | `#EAF2EC` |
| Cursor | `#7CFFB2` |
| Selección | `#27443B` |
| Negro | `#111E19` |
| Rojo | `#E58A8A` |
| Verde | `#7CFFB2` |
| Amarillo | `#D9C28A` |
| Azul | `#8FB8D9` |
| Magenta | `#C9A0DC` |
| Cian | `#2FD08C` |
| Blanco | `#EAF2EC` |

### Ejemplo de tema JSON (para terminales y editores con colores personalizables)

```json
{
  "name": "Verde Neon Cyber",
  "background": "#04080A",
  "foreground": "#D7FFE8",
  "cursorColor": "#39FF14",
  "selectionBackground": "#1E4D35",
  "black": "#0A1410",
  "red": "#FF3B6B",
  "green": "#39FF14",
  "yellow": "#FFE600",
  "blue": "#00A8FF",
  "purple": "#FF00E5",
  "cyan": "#00F0FF",
  "white": "#D7FFE8"
}
```

Notas para apps de escritorio:
- Si la aplicación no soporta `box-shadow` o `text-shadow` (la mayoría de editores y terminales), prescinde del glow y confía en el contraste del color.
- Si soporta CSS completo (Obsidian, Discord con temas, apps Electron), puedes reutilizar las variables de las secciones 2 y 3 tal cual.
- Mantén el mismo tema en web y escritorio para reforzar la identidad.

---

## 11. Qué hacer y qué evitar

**Hacer**
- Usar `--primary` solo para la acción más importante de cada vista.
- Reservar el magenta (Cyber) y el champán (Elegant) para detalles puntuales.
- Mantener fondos oscuros y bordes finos.
- Probar el tema con el brillo desactivado para comprobar que sigue siendo legible.

**Evitar**
- Verde neón como fondo de bloques grandes o de texto largo.
- Texto blanco sobre verde neón.
- Más de dos colores neón por componente.
- Glow en párrafos, tablas o texto de lectura.
- Mezclar valores de un tema con los del otro en la misma pantalla.
- Fondos puros `#000000`: usa `--bg`, que tiene un matiz verdoso y queda más natural.

---

## 12. Checklist antes de publicar

- [ ] Todos los colores salen de variables, sin hex sueltos en los componentes.
- [ ] Texto principal y secundario cumplen un mínimo de 4.5:1.
- [ ] Solo hay un elemento con `--glow-lg` por pantalla.
- [ ] Los estados de foco son visibles con teclado.
- [ ] Se respeta `prefers-reduced-motion`.
- [ ] Las fuentes tienen alternativa del sistema.
- [ ] El tema se ve bien en la web y en cada app de escritorio.
