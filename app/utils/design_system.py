"""Sistema de diseño compartido de BIOCORE AI (2026-08-24, Capa 2, Fase
2.3, Tanda 1; consolidado 2026-09-20, Consolidación Visual Tanda 1).

CONSOLIDACIÓN VISUAL, TANDA 1 (2026-09-20): el diagnóstico de rediseño
visual (ver CHANGELOG.md) encontró que Fase 2.3 dejó cuatro cabos sin
resolver -- esta tanda los cierra, aditivamente, sin tocar ninguna
función de Fase 2.3:

1. Dos ejes de honestidad con vocabularios dispersos (`BIOMARKER_*_BADGE`
   en `app/main.py`, `PROVENANCE_*_BADGE` en `twin_shell/pages.py`, un
   literal `"🟢🔵"` suelto) que ya eran alias de `BADGES` en valor pero no
   en nombre -- y, más grave, una colisión semántica real entre los dos
   EJES de honestidad (ver `GRAMMAR_SEVERITY`/`GRAMMAR_NEUTRAL_STATE` más
   abajo).
2. Ninguna superficie compartida para la tarjeta de métrica+badge -- la
   pieza de UI más repetida de toda la app, sin helper (ver
   `render_metric_card()`).
3. `render_module_header()` daba el mismo peso visual de marca a todo
   módulo sin importar su nivel de validación -- la fachada visual que
   el diagnóstico señaló como el hallazgo central (ver el parámetro
   `validation` de `render_module_header()`).
4. CSS global paralelo (`inject_biocore_css()` en `app/main.py`, un
   degradado cian con clases muertas que ganaba visualmente sobre
   `.streamlit/config.toml`) -- ver `inject_global_theme()`.

El recon de la Fase 2.3 original encontró 52 colores hexadecimales distintos sin
ninguna fuente única en toda la app, 4 mecanismos distintos para declarar
el título de un módulo (`st.markdown("<h1>...")`, `st.markdown("<h2>...")`,
`st.header()`, `st.title()` -- ninguno acordado, y Digital Twin OS sin
ninguno de los cuatro), los badges de procedencia de la Capa 3 duplicados
como código en dos sitios (`BIOMARKER_*_BADGE` en `app/main.py` y
`PROVENANCE_*_BADGE` en `app/supermodules/twin_shell/pages.py`, mismos
valores, cero fuente compartida), y los 24 sitios que muestran un error
usando `st.error(f"...{e}")` -- la traza cruda de Python expuesta
directamente al usuario.

Este módulo NO rediseña desde cero: la paleta de estado (`STABLE`/
`WARNING`/`CRITICAL`/`NEUTRAL`) se PROMUEVE de
`app/supermodules/twin_shell/ups_body_visual.py`, que ya la usaba de forma
interna y coherente para colorear el corazón/pulmones del gemelo -- es,
sin haber sido declarado como tal, el diseño más consistente que ya existía
en el repo. Aquí se formaliza como fuente única para que el resto de la
app pueda usarla también, en vez de que cada módulo reinvente su propio
verde/amarillo/rojo.

Alcance de la Tanda 1 (Fase 2.3, Parte B): crea la fuente única y las 4
funciones de UI. NO migra los ~10 módulos que hoy tienen su propio patrón
-- eso son tandas posteriores, cada una verificada por ejecución antes de
tocar el siguiente lote (la lección de Respiratory: nunca asumir que un
cambio presentacional no puede romper el render). Solo 2 módulos piloto
(Digital Twin OS + un lab) usan este sistema en esta tanda -- ver
CHANGELOG.md para cuáles y su verificación.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple, Union

import streamlit as st

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════
# PALETA -- fuente única. Mismos 4 tokens que .streamlit/config.toml
# ([theme]), citados por nombre para que ningún valor se declare dos veces
# con la posibilidad de que diverjan. STABLE/WARNING/CRITICAL/NEUTRAL:
# promovidos tal cual de `twin_shell/ups_body_visual.py` (SEVERITY_COLOR/
# NEUTRAL_COLOR/STABLE_COLOR) -- ese archivo sigue siendo la fuente
# original citable; este módulo es ahora el punto de import compartido.
# ═══════════════════════════════════════════════════════════════════════

class PALETTE:
    """Colores de marca y de fondo. Ratios de contraste WCAG verificados
    por cálculo (fórmula de luminancia relativa estándar), no a ojo -- ver
    CHANGELOG.md para la tabla completa.

    `PRIMARY` es el `primaryColor` de `.streamlit/config.toml` -- pensado
    para los CONTROLES nativos de Streamlit (fondo de botones/sliders,
    donde el contraste que importa es con el texto que Streamlit dibuja
    encima). Por marca no se usa como color de TEXTO aunque, en el kit v2,
    sea la misma tinta del texto: el texto va en `TEXT`/`TINTA_TITULO` y
    los enlaces y el texto de marca en `ACCENT_ON_DARK`."""

    # Tanda 1 de la fase 1 (2026-11-15): ÚNICA fuente de color de la app (decisiones 4-6). `.streamlit/config.toml`
    # repite PRIMARY/BACKGROUND/SECONDARY_BACKGROUND/TEXT (Streamlit no puede leer Python) y una prueba exige que
    # coincidan; ningún otro archivo declara un color de estado ni un gris de «sin dato». Ratios WCAG por par en
    # `CONTRAST_PAIRS` (abajo), verificados por `tests/test_fase1_t1_diseno.py`.
    # Identidad v2 (2026-12-24, «papel por sistema», docs/evolution/11_IDENTIDAD_V2.md §3.2 y §8.2): cada valor es un
    # token del kit v2 (docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json) y `tests/test_tema_v2.py` lo
    # compara. El kit v2 tiene menos colores que el v1.1 (tema Papel, 2026-12-09 a 2026-12-23): los nombres se conservan
    # por compatibilidad y varios apuntan al mismo token. `ACCENT_ON_DARK` es hoy la tinta (enlaces, foco y texto de
    # marca); el naranja de marca (#E8590C) es solo del logo y no está aquí (§3.1).
    PRIMARY = "#1c2230"           # token `tinta`: botón principal, paso abierto, controles. 15.90:1 sobre BACKGROUND
    ACCENT_ON_DARK = "#1c2230"    # token `tinta`: enlaces, foco y texto de marca
    TINTA_TITULO = "#1c2230"      # token `tinta`: títulos de módulo
    TINTA_2 = "#555c6b"           # token `tinta-2`: texto secundario. 6.71:1
    PANEL = "#ffffff"             # token `fondo`
    VIDRIO = "#ffffff"            # token `fondo` (sin vidrio sobre el contenido: §3.2, regla 5)
    RESALTE = "#e6e8ec"           # token `borde-suave`: fondo con el cursor encima y de la página abierta del menú
    BACKGROUND = "#ffffff"        # token `fondo`: la página
    SECONDARY_BACKGROUND = "#ffffff"   # token `fondo`: campos y controles (el borde suave da 4.42:1 con WARNING, < 4.5)
    TEXT = "#1c2230"              # token `tinta`. 15.90:1
    BORDE = "#868c98"             # token `borde-control`: contorno de campos y botones (3.38:1, WCAG 1.4.11)
    DIVISOR = "#d5d8de"           # token `borde`: separadores y adornos (el anillo); no identifica un control

    # Estado clínico: UNA paleta (decisión 4; se retiraron #39ffbe/#ff3333/#ffd700/#ff4d4d/#22c55e/#ef4444...). El color
    # de estado va SIEMPRE con una palabra; nunca solo, y sin parpadeo. Valores del §8.2 del diseño, distintos en
    # luminosidad y no solo en tono; `twin_shell/` los hereda sin cambiar su código.
    STABLE = "#1f6b4a"            # token `estado-estable`. 6.44:1
    WARNING = "#9a5b00"           # token `estado-alerta`. 5.43:1
    CRITICAL = "#a3182e"          # token `estado-critico`. 7.70:1
    NEUTRAL = "#555c6b"           # token `tinta-2`: «sin dato» (el kit v2 no trae otro gris)
    ON_STATE = "#ffffff"          # token `fondo`: texto SOBRE un relleno de estado o de tinta (blanco)

    # Gráficas (no son texto: contraste >= 3:1 de objeto gráfico)
    GRID = "#e6e8ec"              # token `borde-suave`: reglas, separadores y retícula
    # La señal se dibuja en tinta (§3.2, regla 3); el color de un sistema orienta y va con su nombre (`SYSTEMS`).
    TRAZO = "#1c2230"             # token `tinta`: la tinta de la señal y los contornos activos
    SERIES_2 = "#555c6b"          # token `tinta-2`: la segunda serie de una gráfica, neutra (§3.2, regla 4)

    # Diagramas de cableado y marcas de ondas de los tutoriales de hardware (integración 2026-11-16): colores
    # categóricos para distinguir cables o puntos dibujados, siempre con su rótulo al lado; no son estado clínico.
    # WIRE_ORANGE y SENSOR_BOARD no son tokens de ningún kit: el color del cable y de la placa que se dibujan.
    WIRE_ORANGE = "#eb6834"       # el naranja de un cable (era `serie-2` del kit v1.1)
    SENSOR_BOARD = "#7f1d1d"
    DIAGRAM_SERIES = (CRITICAL, NEUTRAL, STABLE, WARNING, WIRE_ORANGE, ACCENT_ON_DARK)

    # Papel ECG (`app/utils/ecg_paper.py`): desde la identidad v2, el papel de Corazón (`SYSTEMS["corazon"]`, una
    # prueba exige que coincidan): papel, cuadrícula de 5 y 1 mm y rótulos en el texto de Corazón; la señal en tinta.
    # Trazo/papel 15.37:1, rótulo/papel 8.68:1, línea gruesa/papel 3.08:1, trazo/línea gruesa 4.99:1 (la de 5 mm es el
    # fuerte de Corazón mezclado con su papel hasta 3:1: ajuste del diseñador del 2026-12-24, §8.2 del diseño). La línea
    # fina (1 mm) subdivide la gruesa y no se lee sola. La variante oscura (`*_DARK`) es la del v1.1, medida y sin uso en la app.
    ECG_PAPER = "#fffafa"
    ECG_GRID_MAJOR = "#d17585"
    ECG_GRID_MINOR = "#f6dada"
    ECG_TRACE = "#1c2230"
    ECG_LABEL = "#8e1a2f"                # nombre de la derivación y rótulo de escala sobre el papel
    ECG_PAPER_DARK = "#0b1220"
    ECG_GRID_MAJOR_DARK = "#a14c58"
    ECG_GRID_MINOR_DARK = "#40283a"
    ECG_TRACE_DARK = "#e0e7ff"           # tinta-1 de Monitor (kit v1.1): la variante oscura queda medida, no se usa
    ECG_LABEL_DARK = "#f2b8b8"


# Pares (frente, fondo, mínimo WCAG) que la prueba de contraste exige: 4.5 texto normal, 3.0 objeto gráfico.
CONTRAST_PAIRS = (
    ("TEXT", "BACKGROUND", 4.5), ("TEXT", "SECONDARY_BACKGROUND", 4.5),
    ("PRIMARY", "BACKGROUND", 4.5), ("ACCENT_ON_DARK", "BACKGROUND", 4.5), ("ACCENT_ON_DARK", "SECONDARY_BACKGROUND", 4.5),
    ("STABLE", "BACKGROUND", 4.5), ("STABLE", "SECONDARY_BACKGROUND", 4.5),
    ("WARNING", "BACKGROUND", 4.5), ("WARNING", "SECONDARY_BACKGROUND", 4.5),
    ("CRITICAL", "BACKGROUND", 4.5), ("CRITICAL", "SECONDARY_BACKGROUND", 4.5),
    ("NEUTRAL", "BACKGROUND", 4.5), ("NEUTRAL", "SECONDARY_BACKGROUND", 4.5),
    ("ON_STATE", "STABLE", 4.5), ("ON_STATE", "WARNING", 4.5), ("ON_STATE", "CRITICAL", 4.5),
    ("ON_STATE", "PRIMARY", 4.5), ("ON_STATE", "ACCENT_ON_DARK", 4.5),
    ("ON_STATE", "TINTA_2", 4.5),                                          # botón principal con el cursor encima (6.71:1)
    ("PRIMARY", "SECONDARY_BACKGROUND", 3.0), ("SERIES_2", "SECONDARY_BACKGROUND", 3.0),
    # El trazo es la tinta de la señal y de los contornos (objeto gráfico, 3.0).
    ("TRAZO", "BACKGROUND", 3.0), ("TRAZO", "SECONDARY_BACKGROUND", 3.0), ("TRAZO", "PANEL", 3.0),
    ("BORDE", "BACKGROUND", 3.0), ("BORDE", "PANEL", 3.0),                 # contorno de controles (WCAG 1.4.11)
    ("ACCENT_ON_DARK", "PANEL", 4.5), ("ACCENT_ON_DARK", "RESALTE", 4.5),
    ("TINTA_TITULO", "BACKGROUND", 4.5), ("TINTA_TITULO", "SECONDARY_BACKGROUND", 4.5),
    ("TINTA_2", "BACKGROUND", 4.5), ("TINTA_2", "SECONDARY_BACKGROUND", 4.5), ("TEXT", "PANEL", 4.5),
    ("TEXT", "RESALTE", 4.5), ("TINTA_TITULO", "RESALTE", 4.5), ("TRAZO", "RESALTE", 3.0),   # cursor encima
    ("NEUTRAL", "PANEL", 4.5), ("TINTA_2", "PANEL", 4.5),   # menú lateral sobre PANEL (2026-11-18)
    # Papel ECG: trazo y rótulos son texto (4.5); la línea gruesa (5 mm) es el objeto gráfico con el que se lee (3.0) y
    # el trazo debe destacar sobre ella (3.0). Las dos variantes medidas.
    ("ECG_TRACE", "ECG_PAPER", 4.5), ("ECG_LABEL", "ECG_PAPER", 4.5),
    ("ECG_GRID_MAJOR", "ECG_PAPER", 3.0), ("ECG_TRACE", "ECG_GRID_MAJOR", 3.0),
    ("ECG_TRACE_DARK", "ECG_PAPER_DARK", 4.5), ("ECG_LABEL_DARK", "ECG_PAPER_DARK", 4.5),
    ("ECG_GRID_MAJOR_DARK", "ECG_PAPER_DARK", 3.0), ("ECG_TRACE_DARK", "ECG_GRID_MAJOR_DARK", 3.0),
)

# ═══════════════════════════════════════════════════════════════════════
# SISTEMAS DEL CUERPO -- identidad v2 (2026-12-24, §3.2 del diseño). Cada
# sistema tiene su color y su papel (la cuadrícula de 1 y 5 mm teñida con
# él). El color orienta (dónde estoy), va SIEMPRE con el nombre del sistema
# y no dice procedencia ni estado clínico. Copia de `sistemas` del kit v2;
# `tests/test_tema_v2.py` los compara.
# ═══════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class SystemColors:
    name: str                 # el nombre que acompaña siempre al color
    strong: str               # gráficos
    text: str                 # texto (>= 4.5:1 sobre el blanco y sobre su papel)
    grid_major: str           # cuadrícula de 5 mm (>= 3:1 sobre su papel: el fuerte mezclado con el papel)
    grid_minor: str           # cuadrícula de 1 mm
    paper: str
    pages: Tuple[str, ...]    # los `url_path` de sus laboratorios (§9.1: Corazón abre el ECG y enlaza la HRV)


SYSTEMS: Dict[str, SystemColors] = {
    "corazon": SystemColors("Corazón", "#b3203a", "#8e1a2f", "#d17585", "#f6dada", "#fffafa", ("ecg", "hrv")),
    "respiracion": SystemColors("Respiración", "#1d64a6", "#154c80", "#6394c2", "#dce9f5", "#f7fafe", ("respiratorio",)),
    "cerebro": SystemColors("Cerebro", "#5b3faf", "#46308a", "#9683cc", "#e7e0f5", "#faf8fe", ("eeg",)),
    "musculo": SystemColors("Músculo", "#23704f", "#1a573d", "#659b84", "#dcefe5", "#f7fcf9", ("emg",)),
}

# url_path -> clave de su sistema.
SYSTEM_OF_PAGE: Dict[str, str] = {page: key for key, system in SYSTEMS.items() for page in system.pages}

# Los cuatro papeles también se miden (ajuste del diseñador del 2026-12-24, §8.2): la cuadrícula de 5 mm sobre su papel
# (objeto gráfico, 3:1), la tinta de la señal sobre esa cuadrícula (3:1) y sobre el papel (4.5). Un nombre
# «<sistema>.<campo>» se lee de SYSTEMS (`token_color`).
CONTRAST_PAIRS += tuple(pair for key in SYSTEMS for pair in (
    (f"{key}.grid_major", f"{key}.paper", 3.0), ("TRAZO", f"{key}.grid_major", 3.0), ("TRAZO", f"{key}.paper", 4.5)))


def token_color(name: str) -> str:
    """El color de un nombre de `CONTRAST_PAIRS`: un atributo de PALETTE («TEXT») o un campo de un sistema
    («corazon.grid_major»)."""
    if "." in name:
        key, field = name.split(".", 1)
        return getattr(SYSTEMS[key], field)
    return getattr(PALETTE, name)


def relative_luminance(hex_color: str) -> float:
    """Luminancia relativa WCAG 2.x de un color `#rrggbb`."""
    h = hex_color.lstrip("#")
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def rgba(hex_color: str, alpha: float) -> str:
    """Un color de `PALETTE` con transparencia: `rgba(PALETTE.CRITICAL, 0.08)`. Así un fondo translúcido sigue saliendo
    de la paleta (antes había `rgba(...)` escritos a mano, alguno con un rojo que ya no existía)."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha:g})"


# ═══════════════════════════════════════════════════════════════════════
# ESPACIADO, RADIOS, TIPOGRAFÍA Y SOMBRA -- kit de marca (cierre de la Fase 1
# de la Foundation Release, 2026-12-07; desde el 2026-12-24, el kit v2, que
# conserva el espaciado, los radios y la escala del v1.1). Copia de
# `docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json`
# (Streamlit no lee el JSON); `tests/test_tokens_marca_v2.py` exige que
# coincidan y que los componentes y el CSS global solo usen estos valores.
# ═══════════════════════════════════════════════════════════════════════

class SPACE:
    """Escala de espaciado del kit (`esp-*`), en px. Un margen, un relleno o un hueco de la app sale de aquí."""

    XS = 4        # esp-4: entre ícono y texto de un sello; bajo el encabezado
    S6 = 6        # esp-6: bajo las migas de pan; separación vertical en leyendas
    S = 8         # esp-8: filas de estado; entre título y subtítulo; entre sellos
    S10 = 10      # esp-10: relleno interno de mosaicos
    M = 12        # esp-12: hueco entre mosaicos; relleno de lámina en el celular
    M14 = 14      # esp-14: entre ícono y h1; relleno superior de lámina
    L = 16        # esp-16: relleno lateral de lámina y de tarjetas de lectura
    L18 = 18      # esp-18: separación entre láminas
    XL = 24       # esp-24: entre secciones de una vista
    XXL = 32      # esp-32: márgenes de tarjetas grandes
    X48 = 48      # esp-48: posts y portadas (fuera de la app)
    X64 = 64      # esp-64: carteles (fuera de la app)

    KIT = {"esp-4": 4, "esp-6": 6, "esp-8": 8, "esp-10": 10, "esp-12": 12, "esp-14": 14, "esp-16": 16,
           "esp-18": 18, "esp-24": 24, "esp-32": 32, "esp-48": 48, "esp-64": 64}

    @classmethod
    def values(cls) -> tuple:
        return tuple(cls.KIT.values())


class RADIUS:
    """Radios del kit (`radio-*`), en px, por lo que redondean."""

    LECTURA = 8        # radio-8: contorno de foco; tarjetas de lectura (métrica, «sin dato», vacío, error)
    CONTROL = 10       # radio-10: botones y campos (= `baseRadius` de config.toml, 0.625rem); pestañas
    MOSAICO = 12       # radio-12: mosaicos, ícono de módulo, tablas, la barra de contexto
    LAMINA = 14        # radio-14: láminas (desplegables, avisos, tarjetas por sistema)
    ORGANO = 18        # radio-18: tarjetas de órgano y las tarjetas de Hoy
    PILDORA = 999      # radio-pildora: sellos de procedencia, chips y el menú

    KIT = {"radio-8": 8, "radio-10": 10, "radio-12": 12, "radio-14": 14, "radio-18": 18, "radio-pildora": 999}

    @classmethod
    def values(cls) -> tuple:
        return tuple(cls.KIT.values())


# Familias del kit v2 (§3.4 del diseño), servidas desde app/static/marca/fuentes: Schibsted Grotesk en títulos,
# Atkinson Hyperlegible Next en el texto y Atkinson Hyperlegible Mono en las cifras. Respaldo de toda pila (decisión del
# 2026-12-24): Noto Sans recortada (griego de las bandas del EEG, χ, superíndices y subíndices, que las tres no traen
# completos), Schibsted Grotesk (la única con ↑ → ↓ ↔) y la letra del sistema. ↩ ↻ ∈ ∛ no los trae ninguna de las fuentes
# servidas: se ven con la letra del sistema (`tests/test_fuentes_subconjunto.py` lo mide).
_FALLBACK = '"Noto Sans", "Schibsted Grotesk", system-ui, sans-serif'
FONT_TITLE = '"Schibsted Grotesk", "Noto Sans", system-ui, sans-serif'
FONT_TEXT = f'"Atkinson Hyperlegible Next", {_FALLBACK}'
FONT_NUMBERS = f'"Atkinson Hyperlegible Mono", {_FALLBACK}'
_FAMILY_CSS = {"titulo": FONT_TITLE, "texto": FONT_TEXT}


@dataclass(frozen=True)
class TypeStyle:
    size_px: int
    line_height: float
    weight: int
    family: str                          # «titulo» o «texto», como en el kit
    letter_spacing: Optional[str] = None


# Escala tipográfica del kit (la del v1.1, que el kit v2 conserva), con su nombre. «display» existe en el kit pero el manual dice «nunca dentro de la app».
TYPE = {
    "display": TypeStyle(56, 1.05, 700, "titulo", "-0.02em"),
    "h1": TypeStyle(36, 1.15, 700, "titulo", "-0.01em"),       # el único h1 de cada vista: el nombre del módulo
    "h2": TypeStyle(24, 1.25, 700, "titulo"),                  # secciones de una vista
    "h3": TypeStyle(21, 1.3, 600, "titulo"),                   # subsecciones
    "h4": TypeStyle(18, 1.35, 600, "titulo"),                  # grupos dentro de una sección
    "titulo-lamina": TypeStyle(18, 1.3, 700, "titulo"),        # título de tarjeta
    "h5": TypeStyle(16, 1.4, 600, "titulo"),
    "h6": TypeStyle(14, 1.4, 600, "titulo"),                   # rótulos de bloque
    "lectura": TypeStyle(36, 1.1, 600, "titulo"),              # valores medidos o calculados, con su unidad
    "cuerpo": TypeStyle(16, 1.55, 400, "texto"),               # texto corrido y subtítulo de módulo
    "cuerpo-lamina": TypeStyle(15, 1.55, 400, "texto"),
    "secundario": TypeStyle(14, 1.4, 400, "texto"),            # migas de pan, leyendas, texto de apoyo
    "leyenda": TypeStyle(13, 1.45, 400, "texto"),              # fuentes, notas, citas
    "chip": TypeStyle(12, 1.5, 500, "texto"),                  # sellos de procedencia y chips
    "micro": TypeStyle(11, 1.35, 400, "texto"),                # rótulos de 1-3 palabras bajo una tarjeta de órgano
}


# Estilos que son cifras (la lectura grande de una tarjeta): en la letra de las cifras, con cifras tabulares (§3.4: «cifras
# de ancho fijo para valores que cambian»). El kit conserva su familia `titulo` para el tamaño y el peso.
_NUMERIC_STYLES = frozenset({"lectura"})


def type_css(name: str) -> str:
    """Las declaraciones CSS de un estilo del kit («font-family:…; font-size:36px; …;»), para un `style=` o una regla."""
    s = TYPE[name]
    family = FONT_NUMBERS if name in _NUMERIC_STYLES else _FAMILY_CSS[s.family]
    css = (f"font-family:{family}; font-size:{s.size_px}px; line-height:{s.line_height:g}; "
           f"font-weight:{s.weight};")
    if s.letter_spacing:
        css += f" letter-spacing:{s.letter_spacing};"
    if name in _NUMERIC_STYLES:
        css += " font-variant-numeric:tabular-nums;"
    return css


# Biocore es plano: sin sombras proyectadas (§3.2, regla 5). El único anillo es interior, de 1 px y con el borde del kit
# v2 (el v1.1 lo hacía con el trazo teal al 30 %).
RING = f"inset 0 0 0 1px {PALETTE.DIVISOR}"


# ═══════════════════════════════════════════════════════════════════════
# BADGES DE PROCEDENCIA -- fuente única (2026-08-24). Reemplazó las dos
# definiciones gemelas (`BIOMARKER_*_BADGE` en app/main.py,
# `PROVENANCE_*_BADGE` en twin_shell/pages.py) -- ambas son alias directos
# de esta clase desde Fase 2.3 (mismo valor, dos nombres -- la duplicación
# de VALOR ya no existe, la de nombre queda para una migración de rótulos
# futura, no bloqueante). Consolidación Visual Tanda 1 (2026-09-20): el
# único literal suelto que quedaba sin pasar ni siquiera por un alias
# (`"🟢🔵"` en `twin_shell/pages.py`) se corrigió para usar las constantes
# ya importadas ahí mismo.
# ═══════════════════════════════════════════════════════════════════════

class BADGES:
    """Etiquetas de procedencia (Eje A: de dónde viene el dato). Tanda 1 de la fase 1 (decisión 3): cada constante es
    TEXTO, nunca un círculo de color (antes, un emoji de color por nivel); el color queda para el estado clínico.
    `BADGES.label(b)` = nombre + qué significa (texto plano: captions, `help=`, exportes); `BADGES.tag(b)` = «[nombre]»
    para anteponer a una frase; `badge_html(b)` = la etiqueta visual (borde y texto neutros) de las tarjetas."""

    CLINICAL = "Validado por fuente"       # fórmula o criterio con cita verificable
    HEURISTIC = "Heurística"               # cálculo real con constante/ponderación de ingeniería
    GHOST = "Sin fuente"                   # entrada sin fuente real (Capa 3 los retiró de producción)
    METHOD = "Criterio BIOCORE"            # metodología propia declarada como tal
    PENDING = "Pendiente de validación"    # se calcula, el criterio no está validado (PENDING_VALIDATION)
    SIMULATION = "Simulación"              # señal o escenario simulado, no una medición de un paciente
    # Tanda de heurísticas (2026-11-19): conteos, promedios y cocientes que son la definición del valor (la FR como
    # respiraciones por minuto, cuántas respiraciones…). Pueden depender de un detector con umbrales técnicos de BIOCORE
    # (comprobado contra la verdad de la simulación), pero no juzgan: no dicen si el valor es normal.
    MEASURED = "Cálculo directo"

    _LABELS = {
        CLINICAL: "fórmula o criterio con cita verificable",
        HEURISTIC: "de ingeniería, no de estudio de cohorte",
        GHOST: "entrada sin fuente real disponible",
        METHOD: "metodología propia o valor BIOCORE, no un estándar clínico",
        PENDING: "se calcula; el criterio no está validado",
        SIMULATION: "no es una medición de un paciente",
        MEASURED: "conteo, promedio o cociente sobre la señal; no juzga si el valor es normal",
    }

    @classmethod
    def label(cls, badge: str) -> str:
        """Nombre + significado, en texto: «Heurística (de ingeniería, no de estudio de cohorte)»."""
        meaning = cls._LABELS.get(badge)
        return f"{badge} ({meaning})" if meaning else badge

    @classmethod
    def tag(cls, badge: str) -> str:
        """«[Validado por fuente]»: la etiqueta corta para anteponer a una frase o a una celda."""
        return f"[{badge}]"


# ── Sellos de procedencia v2 (identidad v2, diseño §8.1) ─────────────────────────────────────────────────────────────
# Cuatro FORMAS, no cuatro palabras: cada palabra de procedencia se conserva y se distingue por la palabra y el
# contorno, en tinta (nunca en el color del sistema). La palabra va en texto real: se lee una sola vez.
SEAL_FORM: Dict[str, str] = {
    "Medido": "continuo", BADGES.CLINICAL: "continuo", "Referencia citada": "continuo", BADGES.METHOD: "continuo",
    "Registro real": "continuo",        # «Registro real: <fuente>»: lo que ya decía, con su nombre y licencia
    BADGES.MEASURED: "gris", "Calculado por modelo": "gris",
    # El §8.1 no las nombra: se calculan sin una fuente que las respalde, así que van en gris, nunca en tinta.
    BADGES.HEURISTIC: "gris", BADGES.PENDING: "gris", BADGES.GHOST: "gris",
    BADGES.SIMULATION: "discontinuo", "Simulado": "discontinuo",
    "Arrastre temporal": "punteado",
}
NO_SEAL_WORDS = ("Sin dato", "No disponible")       # sin dato: sin sello; el texto de al lado dice el motivo
_CITATION_KEY = re.compile(r"\[([A-Z]+)(\d{4})?[a-z]?\]")


def short_citation(citation: Optional[str]) -> Optional[str]:
    """La cita corta de la primera clave que traiga el texto: «[RCP2017]» → «RCP 2017». Sin clave, ninguna."""
    found = _CITATION_KEY.search(citation or "")
    return " ".join(part for part in found.groups() if part) if found else None


def seal_html(word: str, citation: Optional[str] = None, age: Optional[str] = None, *,
              text: Optional[str] = None) -> str:
    """El único dibujo de sello. `word` es la palabra en español (decide la forma); `text`, la que se ve si la página
    está traducida. Con `age`, el valor es un arrastre: contorno punteado, su palabra de origen y su edad. La cita corta
    solo va en el contorno continuo. «Sin dato» no lleva sello (cadena vacía)."""
    if word in NO_SEAL_WORDS:
        return ""
    form = "punteado" if age else SEAL_FORM[word.split(":")[0]]
    cite = short_citation(citation) if form == "continuo" else None
    shown = " · ".join(part for part in (text or word, cite, age) if part)
    return f"<span class='bc-seal bc-seal--{form}'>{html.escape(shown, quote=False)}</span>"


def seal_css() -> str:
    """Las reglas del sello: las usan el tema global y el informe exportado (HTML autónomo)."""
    return (f".bc-seal {{ display: inline-block; border: 1px solid {PALETTE.TEXT}; border-radius: {RADIUS.PILDORA}px; "
            f"padding: 0 {SPACE.S}px; color: {PALETTE.TEXT}; {type_css('chip')} white-space: normal; }}\n"
            f".bc-seal--gris {{ border-color: {PALETTE.BORDE}; color: {PALETTE.TINTA_2}; }}\n"
            f".bc-seal--discontinuo {{ border-style: dashed; }}\n"
            f".bc-seal--punteado {{ border-style: dotted; }}\n")


def badge_html(badge: str, citation: Optional[str] = None) -> str:
    """La etiqueta de procedencia de una tarjeta: el sello con la palabra (y la cita corta) y, al lado, lo que
    significa (`BADGES._LABELS`)."""
    meaning = BADGES._LABELS.get(badge)
    return seal_html(badge, citation) + (f" ({meaning})" if meaning else "")


# ═══════════════════════════════════════════════════════════════════════
# GRAMÁTICAS DE CLASIFICACIÓN CLÍNICA -- Eje B (2026-09-20, Consolidación
# Visual Tanda 1). `BADGES` de arriba es el Eje A (de dónde viene el
# dato). Este es un eje DISTINTO: qué significa clínicamente un valor ya
# calculado -- lo que devuelven `classify_dar()`/`classify_tbr()`
# (`src/signals/eeg/eeg_analyzer.py`) y `classify_chi()`
# (`src/signals/eeg/spectral_model.py`) como `(nivel, etiqueta, badge)`.
#
# El diagnóstico encontró una colisión real: DAR/TBR usan 🟢/🟡/🔴 como
# semáforo de peligro (verde=bien, rojo=mal); χ usa 🔴/🔵/💤 para un
# estado SIN valencia de peligro (🔴 ahí significa "excitación", no
# "alarma"). Mismo emoji rojo, significado opuesto. La solución NO toca
# ninguna función `classify_*()` -- sus badges (los emoji que ya citan
# DAR_CITATION/TBR_CITATION/CHI_CITATION) se quedan exactamente igual, en
# el mismo lugar de siempre. Lo que cambia es el MARCO que `render_metric_
# card()` dibuja alrededor: la gramática decide el color del borde, no el
# badge.
#
# GRAMMAR_SEVERITY ("severidad"): semáforo verde→ámbar→rojo. El color del
# marco SIGUE el nivel devuelto (normal/leve/severo -> STABLE/WARNING/
# CRITICAL) -- refuerza el badge, no lo contradice.
# GRAMMAR_NEUTRAL_STATE ("estado_neutro"): sin valencia de peligro. El
# marco es SIEMPRE `PALETTE.ACCENT_ON_DARK`, sin importar cuál de los
# niveles salga -- para que un 🔴 de "excitación cortical" nunca quede
# enmarcado como si fuera una alerta de isquemia.
#
# Mapa biomarcador -> gramática (documentado aquí porque es la ÚNICA
# fuente de esta decisión; no se repite en otro archivo):
#   - DAR (Delta/Alfa, Claassen 2004)            -> GRAMMAR_SEVERITY
#   - TBR (Theta/Beta, Boksem 2005)               -> GRAMMAR_SEVERITY
#   - χ / chi_aperiodic (Gao/Voytek 2017)          -> GRAMMAR_NEUTRAL_STATE
#   - Engagement β/(α+θ) relativo (Pope 1995)      -> GRAMMAR_NEUTRAL_STATE
#     (firma del experto 2026-10-18: estado operativo, no diagnóstico; su
#     classification es solo la dirección ↑/↓, ver `engagement_detector.py`)
#   - BAR (Beta/Alfa, Schutter 2006)               -> AMBIGUO, ver nota
#
# BAR queda marcado AMBIGUO a propósito, no forzado: hoy se renderiza como
# `"⚠️ >1.8 arousal"` o nada (`eeg_neuro_lab/page_content.py`), sin pasar
# por un `classify_*()` de 3 niveles. "Arousal" alto no es intrínsecamente
# malo (es un estado, como χ) pero el `⚠️` que ya usa sugiere que sí se
# lee como aviso. Antes de darle una de las dos gramáticas hace falta que
# alguien con criterio clínico (Luis) decida si el arousal cortical alto
# es "un estado a describir" o "un umbral a vigilar" -- esta tanda NO lo
# fuerza, solo dimensiona por qué es un caso aparte de los otros tres.
# ═══════════════════════════════════════════════════════════════════════

GRAMMAR_SEVERITY = "severidad"
GRAMMAR_NEUTRAL_STATE = "estado_neutro"

# `nivel` (primer elemento de la tupla que devuelven classify_dar/
# classify_tbr) -> color de marco, SOLO para GRAMMAR_SEVERITY. classify_chi
# usa nombres de nivel distintos (excitacion/indeterminado/inhibicion) a
# propósito -- bajo GRAMMAR_NEUTRAL_STATE ninguno de esos tres nombres
# pasa por este diccionario, así que no hace falta declararlos aquí.
_SEVERITY_LEVEL_COLOR = {
    "normal": PALETTE.STABLE,
    "leve": PALETTE.WARNING,
    "severo": PALETTE.CRITICAL,
    "no_disponible": PALETTE.NEUTRAL,
}


# ═══════════════════════════════════════════════════════════════════════
# FUNCIONES DE UI
# ═══════════════════════════════════════════════════════════════════════

# Consolidación Visual, Tanda Final (2026-09-22): "VALIDATED"/"HEURISTIC"
# -- vocabulario FORMAL de la firma del experto (Luis), reemplaza los
# nombres provisionales en español minúscula de Tanda 1
# ("validado"/"heuristico") en TODO el repo -- transcripción, no una
# tercera convención en paralelo. Ver CHANGELOG.md para las 9 firmas.
_VALIDATION_TIER_STYLE = {
    # (color de marco, símbolo) -- deliberadamente NO usa STABLE/WARNING/
    # CRITICAL para "HEURISTIC": ser heurístico no es un aviso de peligro
    # (mismo criterio que separó GRAMMAR_SEVERITY de GRAMMAR_NEUTRAL_STATE
    # arriba) -- es un nivel de confianza distinto, no una alarma. Usa
    # NEUTRAL (el mismo tono ya reservado para "sin dato"/"sin alarma").
    "VALIDATED": (PALETTE.STABLE, "✓"),
    "HEURISTIC": (PALETTE.NEUTRAL, "◇"),
}


# La página que se está dibujando (`app/main.py::main` la guarda antes de correrla): el encabezado de módulo pone el ícono
# dibujado de esa página (`NAV_ICONS`), el mismo del menú.
CURRENT_PAGE_KEY = "bc_current_page"


def _module_icon_html() -> str:
    try:
        page = st.session_state.get(CURRENT_PAGE_KEY)
    except Exception:          # fuera de una sesión de Streamlit (pruebas de componentes)
        page = None
    file = NAV_ICONS.get(page) if page else None
    if not file:
        return ""
    # El recuadro (radio-12, anillo de Trazo) va en el CSS global (`.bc-module-icon`), no aquí: el encabezado no es
    # una tarjeta y no debe contarse como un panel más de la primera vista.
    return (f"<span class='bc-module-icon' aria-hidden='true'>"
            f"<img src='{ICONS_URL}/{file}' alt='' width='32' height='32'></span>")


def render_module_header(
    title: str,
    icon: str = "",
    subtitle: Optional[str] = None,
    *,
    validation: Optional[str] = None,
    validation_detail: Optional[str] = None,
    system: Optional[str] = None,
) -> None:
    """Título de módulo: el único h1 de cada vista (manual v1.1, estilo `h1`), con el ícono dibujado de la página a la
    izquierda (el del menú, `NAV_ICONS`; recuadro `radio-12` con el anillo de Trazo) y el subtítulo en `cuerpo`.

    `system` (identidad v2, fase 3, §3.5: «título con el sistema»): la clave de `SYSTEMS` de un laboratorio. Arriba del
    título va la línea «<cuadrito> Corazón · Laboratorio», con el nombre en el color de texto del sistema (regla 1 del
    §3.2: el color siempre con su nombre; el cuadrito, como en el menú, no se lee). El título no cambia. Una clave que no
    está en `SYSTEMS` se ignora, como un `validation` mal escrito.

    `icon` se acepta por compatibilidad y NO se dibuja (cierre de la Fase 1, 2026-12-07): antes era un emoji, y el
    manual no los admite en títulos ni en elementos de identidad. El ícono sale de la página que se está dibujando.

    `validation`/`validation_detail` (Consolidación Visual, 2026-09-20/22): la jerarquía visual de confianza.
    `validation="VALIDATED"` (marco STABLE, ✓) para un módulo con firma del experto que cita su estándar o cohorte;
    `validation="HEURISTIC"` (marco NEUTRAL, ◇; ser heurístico no es una alarma) para uno cuya firma dice que no está
    validado. `validation_detail` es el texto VERBATIM de la firma. `validation=None` explícito es un tercer estrato
    deliberado (módulo mixto, o donde la validación clínica no aplica), siempre con un comentario en la llamada. Un valor
    fuera de `_VALIDATION_TIER_STYLE` se ignora: un error de escritura no debe tirar la página."""
    del icon
    h1 = f"<h1 style='{type_css('h1')} color:{PALETTE.TINTA_TITULO}; margin:0; padding:0;'>{title}</h1>"
    sistema = SYSTEMS.get(system) if system else None
    if sistema is not None:
        h1 = (f"<div class='bc-module-titulo'><p class='bc-module-sistema' style='{type_css('secundario')} "
              f"color:{PALETTE.TINTA_2}; margin:0;'>"
              f"<span class='bc-module-sistema-color' aria-hidden='true' style='background:{sistema.strong};'></span>"
              f"<span class='bc-module-sistema-nombre' style='color:{sistema.text}; font-weight:700;'>{sistema.name}"
              f"</span> · Laboratorio</p>{h1}</div>")
    st.markdown(f"<div class='bc-module-header'>{_module_icon_html()}{h1}</div>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(
            f"<p style='{type_css('cuerpo')} color:{PALETTE.TINTA_2}; margin:0 0 {SPACE.S}px 0;'>{subtitle}</p>",
            unsafe_allow_html=True,
        )
    render_validation_marker(validation, validation_detail)


def render_validation_marker(validation: Optional[str], validation_detail: Optional[str] = None) -> None:
    """La marca de validación de `render_module_header()`, sola -- para una
    SECCIÓN dentro de un módulo mixto cuya parte validada merece su marca sin
    que el módulo entero la lleve (p.ej. el brazo vascular del barorreflejo
    en Digital Twin OS). No dibuja nada si `validation` no es un nivel
    conocido."""
    marker = resolve_validation_marker(validation, validation_detail)
    if marker is not None:
        color, symbol, text = marker
        st.markdown(
            f"<div style='border-left:3px solid {color}; padding:{SPACE.XS}px {SPACE.S10}px; "
            f"margin:{SPACE.XS}px 0 {SPACE.M}px 0; color:{PALETTE.TEXT}; {type_css('secundario')}'>"
            f"{symbol}&nbsp;&nbsp;{text}</div>",
            unsafe_allow_html=True,
        )


@dataclass(frozen=True)
class TheoryTopic:
    """Un tema de teoría en tres capas (tanda 2 de la fase 1). Toda capa es OPCIONAL: una capa sin contenido con
    fuente se omite, nunca se rellena. `detail` es texto Markdown o una función que dibuja (p. ej. una tabla)."""

    title: str
    idea: Optional[str] = None                                  # capa 1: la idea en una frase (siempre a la vista)
    mechanism: Optional[str] = None                             # capa 2: el mecanismo (a demanda)
    detail: Optional[Union[str, Callable[[], None]]] = None     # capa 3: el detalle (a demanda), con su fuente
    source: Optional[str] = None                                # cita o etiqueta del detalle
    image: Optional[str] = None                                 # solo una imagen que ya exista en el repositorio


THEORY_NO_SOURCE = "no citada en el repositorio (contenido pendiente de firma)"

# Pulido profesional (2026-11-16, Parte C): cada laboratorio es UNA página (sin «Capa de Exploración Cognitiva»):
# arriba el trazo y los valores clave; debajo, plegadas, estas secciones (las que el laboratorio tenga).
LAB_SECTION_HOW = "Cómo se calcula"
LAB_SECTION_SIMULATE = "Simular"
LAB_SECTION_THEORY = "Teoría"
LAB_SECTION_AI = "Narración con IA (opcional)"


def render_theory_topic(topic: TheoryTopic, inside_expander: bool = False) -> None:
    """El ÚNICO componente de teoría: idea (con su imagen si existe) a la vista; mecanismo y detalle a demanda.
    `inside_expander`: el tema ya está dentro de un expander (Streamlit no permite anidarlos); las capas 2 y 3 van
    seguidas, cada una con su rótulo."""
    import contextlib

    def layer(label):
        if inside_expander:
            st.markdown(f"**{label}**")
            return contextlib.nullcontext()
        return st.expander(label)

    st.markdown(f"#### {topic.title}")
    if topic.image:
        st.image(topic.image)
    if topic.idea:
        st.markdown(topic.idea)
    if topic.mechanism:
        with layer("¿Cómo funciona? — mecanismo"):
            st.markdown(topic.mechanism)
    if topic.detail:
        with layer("Detalle y fuente"):
            if callable(topic.detail):
                topic.detail()
            else:
                st.markdown(topic.detail)
            st.caption(f"Fuente: {topic.source or THEORY_NO_SOURCE}")
            if topic.source and re.search(r"\[[A-Z0-9]+\]", topic.source):
                # Pulido profesional: las claves firmadas ([K2007], [MCM]...) enlazan a la página Bibliografía.
                from app.utils import navigation as nav

                nav.link("bibliografia", "Referencias completas en Bibliografía")
    elif topic.source and re.search(r"\[[A-Z0-9]+\]", topic.source):
        # Teoría citada 2: un tema firmado sin capa de detalle también lleva su clave y el enlace a la Bibliografía.
        from app.utils import navigation as nav

        st.caption(f"Fuente: {topic.source}")
        nav.link("bibliografia", "Referencias completas en Bibliografía")


def render_section_header(title: str) -> None:
    """Encabezado de sección (Vista Clínica, etc.) -- `<h2>` sin acento de
    color, para que la jerarquía con `render_module_header()` (que sí lleva
    color) sea visible de un vistazo, no dos títulos compitiendo por
    atención."""
    st.markdown(f"<h2 style='{type_css('h2')} margin:{SPACE.XL}px 0 {SPACE.S}px 0;'>{title}</h2>",
                unsafe_allow_html=True)


def render_empty_state(message: str, action: Optional[str] = None) -> None:
    """Estado de "aún no hay datos" -- extiende el patrón que
    `render_ups_body()` ya usa para "sin snapshot del UPS todavía"
    (`ups_body_visual.py`), formalizado para que cualquier módulo lo use
    igual en vez de un `st.info()` suelto por módulo."""
    icon_html = "<span aria-hidden='true'>○</span>"
    text = message if not action else f"{message} — {action}"
    st.markdown(
        f"<div style='border:1px solid {PALETTE.NEUTRAL}; border-radius:{RADIUS.LECTURA}px; "
        f"padding:{SPACE.M}px {SPACE.L}px; color:{PALETTE.TEXT};'>{icon_html}&nbsp;&nbsp;{text}</div>",
        unsafe_allow_html=True,
    )


def no_data_html(what: str, reason: Optional[str] = None) -> str:
    """El ÚNICO «sin dato» de la plataforma, como HTML (para incrustarlo en tarjetas): dice QUÉ falta y, si se sabe,
    por qué. Texto en `PALETTE.NEUTRAL` con contraste AA y un «○» que no depende del color (tanda 1 de la fase 1)."""
    detail = f"Sin dato: falta {what}" + (f" — {reason}" if reason else "")
    return (f"<span class='biocore-no-data' style='color:{PALETTE.NEUTRAL};'>○ {detail}</span>")


def render_no_data(what: str, reason: Optional[str] = None) -> None:
    """`no_data_html` como bloque de la página (con borde neutro)."""
    st.markdown(
        f"<div style='border:1px solid {PALETTE.NEUTRAL}; border-radius:{RADIUS.LECTURA}px; "
        f"padding:{SPACE.S10}px {SPACE.M14}px; margin:{SPACE.XS}px 0;'>"
        f"{no_data_html(what, reason)}</div>",
        unsafe_allow_html=True,
    )


def render_error_state(message: str, exception: Optional[BaseException] = None) -> None:
    """Estado de error -- caja con el acento CRITICAL, mensaje limpio para
    el usuario. Si se pasa `exception`, la traza completa se manda al
    logger (`logging`, nivel ERROR, con stack trace) -- NUNCA se muestra al
    usuario. Reemplaza el patrón `st.error(f"Error: {e}")` (24 sitios en el
    repo, ver recon de la Fase 2.3) que hoy expone el mensaje crudo de la
    excepción de Python en pantalla -- exactamente lo que más delata
    "prototipo" en una demo. Migrar esos 24 sitios a esta función es una
    tanda posterior; aquí solo se crea la función, verificada de que
    loguea sin filtrar la traza a la UI."""
    if exception is not None:
        logger.error("render_error_state: %s", message, exc_info=exception)
    st.markdown(
        f"<div style='border-left:4px solid {PALETTE.CRITICAL}; border-radius:{RADIUS.LECTURA}px; "
        f"background:{rgba(PALETTE.CRITICAL, 0.08)}; padding:{SPACE.M}px {SPACE.L}px; color:{PALETTE.TEXT};'>"
        f"<span aria-hidden='true' style='color:{PALETTE.CRITICAL};'>▲</span>&nbsp;&nbsp;{message}</div>",
        unsafe_allow_html=True,
    )


AI_FEEDBACK_OFF_MESSAGE = (
    "Sin clave de IA: la calificación funciona igual (la decide el código, no la IA); solo el "
    "feedback narrado queda apagado. Para activarlo, pon tu clave en <b>Ajustes</b> (menú lateral), o tu "
    "<code>ANTHROPIC_API_KEY</code> en <code>.env</code>."
)


def render_ai_feedback_off_notice() -> None:
    """Aviso informativo (no de error) para flujos donde la IA es un EXTRA
    sobre un resultado determinista, como el quiz. Antes ese flujo no hacía
    nada sin clave aunque la respuesta correcta nunca dependió del modelo.
    Art. I intacto: sin clave no se muestra ningún texto "como si" fuera IA,
    solo este aviso."""
    st.markdown(
        f"<div style='border-left:3px solid {PALETTE.NEUTRAL}; padding:{SPACE.S6}px {SPACE.M}px; "
        f"margin:{SPACE.XS}px 0 {SPACE.S10}px 0; color:{PALETTE.TEXT}; {type_css('secundario')}'>"
        f"{AI_FEEDBACK_OFF_MESSAGE}</div>",
        unsafe_allow_html=True,
    )
    from app.utils.navigation import link

    link("ajustes", "Ir a Ajustes para poner tu clave")


@dataclass(frozen=True)
class MetricCardData:
    """Resultado YA RESUELTO de aplicar las reglas de honestidad a una
    métrica -- Consolidación Visual Tanda 2 (2026-09-21). Es la ÚNICA
    fuente que consumen `render_metric_card()` (Streamlit, esta app) y
    `metric_card_to_html()` (`app/reporting.py`, el export que sale de la
    app sin runtime de Streamlit alrededor). Ninguno de los dos
    renderizadores decide badge/color/orden por su cuenta -- ambos solo
    formatean lo que `resolve_metric_card()` ya decidió. Si mañana cambia
    un umbral, una cita o un color de gramática, cambia en `resolve_
    metric_card()` y los DOS renderizadores lo heredan sin tocarlos."""

    label: str
    value: Optional[str]
    border_color: str
    detail_parts: Tuple[str, ...] = ()
    reason: Optional[str] = None

    @property
    def available(self) -> bool:
        return self.value is not None


def resolve_metric_card(
    label: str,
    value: Optional[str] = None,
    *,
    provenance: Optional[str] = None,
    classification: Optional[Tuple[str, str, str]] = None,
    grammar: str = GRAMMAR_SEVERITY,
    citation: Optional[str] = None,
    unavailable_reason: Optional[str] = None,
) -> MetricCardData:
    """La lógica de honestidad de una tarjeta de métrica, SIN Streamlit ni
    HTML -- decide badge/color/orden a partir de valores YA calculados por
    el llamador (`value`, y opcionalmente la tupla que ya devolvió un
    `classify_*()`), misma separabilidad estilo/datos que ya demuestran
    `classify_dar()`/`classify_chi()` al no depender de cómo se pintan.
    `render_metric_card()` y `metric_card_to_html()` son capas de
    presentación finas sobre esto -- ver `MetricCardData`.

    Dos ejes de honestidad, cada uno OPCIONAL e independiente:

    - `provenance` (Eje A -- de dónde viene el dato): un valor de
      `BADGES` (`BADGES.CLINICAL`/`HEURISTIC`/`METHOD`/`GHOST`).
      Formateado con `BADGES.label()` -- el formateador que ya existía sin
      ningún llamador; aquí por fin se usa, para que ningún caption arma
      el texto a mano.
    - `classification` (Eje B -- qué significa clínicamente el valor): la
      tupla `(nivel, etiqueta, badge)` de un `classify_*()`, SIN
      modificar esa función. `grammar` (`GRAMMAR_SEVERITY` por default, o
      `GRAMMAR_NEUTRAL_STATE`) decide el color del MARCO alrededor del
      badge, no el badge en sí -- ver el mapa biomarcador->gramática
      arriba, junto a las constantes. Un `nivel="no_disponible"` (el que
      ya devuelven `classify_dar(None)`/`classify_tbr(None)`/
      `classify_chi(None)`) colorea el marco en `NEUTRAL` bajo cualquier
      gramática -- la ausencia se ve igual de neutra sin importar el eje.
      Sin `classification` (p.ej. BAR, que no tiene `classify_bar()` --
      ver CHANGELOG.md, decisión de no inventar zonas clínicas que
      Schutter 2006 no estableció), el marco por default ya es `NEUTRAL`
      -- la forma honesta de pintar "estado neutro" sin fabricar una
      clasificación de tres niveles que nadie validó.

    `citation`, si se da, se muestra COMPLETA, nunca truncada por espacio
    -- estándar tomado de `CHI_CITATION` (`spectral_model.py`), la cita
    que ya incluye su propia cláusula de alcance en el texto.

    `unavailable_reason`: cuando `value is None`, este es el único texto
    que se muestra -- preserva el motivo EXACTO que ya declara cada
    llamador honesto de la app hoy (p.ej. la duración exacta que le falta
    al PLV, o qué otra métrica falta para la que depende de ella) en vez
    de colapsar los 4 estilos distintos de "no disponible" que encontró
    el diagnóstico en uno solo genérico que perdería esa información. Si
    no se da, se señala en el propio texto (nunca se inventa un motivo) y
    se registra en el logger para que no pase desapercibido en
    desarrollo."""
    if value is None:
        reason = unavailable_reason
        if not reason:
            reason = "sin motivo declarado por quien llamó a resolve_metric_card"
            logger.warning("resolve_metric_card: '%s' sin valor y sin unavailable_reason", label)
        return MetricCardData(label=label, value=None, border_color=PALETTE.NEUTRAL, reason=reason)

    border = PALETTE.NEUTRAL
    parts: list = []

    if classification is not None:
        nivel, etiqueta, badge = classification
        if grammar == GRAMMAR_NEUTRAL_STATE:
            border = PALETTE.NEUTRAL if nivel == "no_disponible" else PALETTE.ACCENT_ON_DARK
        else:
            border = _SEVERITY_LEVEL_COLOR.get(nivel, PALETTE.NEUTRAL)
        if badge:
            parts.append(f"{badge} {etiqueta}")

    if provenance is not None:
        parts.append(badge_html(provenance, citation))

    if citation:
        parts.append(citation)

    return MetricCardData(label=label, value=value, border_color=border, detail_parts=tuple(parts))


def render_metric_card(
    label: str,
    value: Optional[str] = None,
    *,
    provenance: Optional[str] = None,
    classification: Optional[Tuple[str, str, str]] = None,
    grammar: str = GRAMMAR_SEVERITY,
    citation: Optional[str] = None,
    unavailable_reason: Optional[str] = None,
    help: Optional[str] = None,
    text_value: bool = False,
) -> None:
    """Tarjeta de métrica+badge, renderizada como elementos de Streamlit --
    Consolidación Visual Tanda 1 (2026-09-20). La superficie más repetida
    de toda la app (un valor con su honestidad de procedencia/
    clasificación) nunca había tenido un helper compartido; cada lab la
    resolvía a mano (`st.metric`, `st.caption` con f-strings, HTML
    propio). Delega TODA la lógica a `resolve_metric_card()` (ver ahí para
    el significado de cada parámetro) -- esta función solo formatea el
    `MetricCardData` resultante como HTML de Streamlit. `metric_card_to_
    html()`, más abajo, es el mismo dato formateado para `app/
    reporting.py` (Consolidación Visual Tanda 2, 2026-09-21) -- fuente
    única, dos renderizadores."""
    data = resolve_metric_card(
        label, value,
        provenance=provenance, classification=classification, grammar=grammar,
        citation=citation, unavailable_reason=unavailable_reason,
    )
    st.markdown(_metric_card_markup(data, help=help, text_value=text_value), unsafe_allow_html=True)


def _metric_card_markup(data: MetricCardData, extra_style: str = "", help: Optional[str] = None,
                        text_value: bool = False) -> str:
    """El HTML de la tarjeta, compartido por la app y el exporte. `data-label`/`data-value` permiten a las pruebas leer
    la tarjeta como leían `st.metric` (tanda 1 de la fase 1: la tarjeta absorbe `st.metric`)."""
    attrs = f"class='biocore-metric' data-label=\"{data.label}\" data-value=\"{data.value or ''}\""
    if help:
        attrs += f" title=\"{html.escape(help, quote=True)}\""
    if not data.available:
        return (
            f"<div {attrs} style='border:1px solid {PALETTE.NEUTRAL}; border-radius:{RADIUS.LECTURA}px; "
            f"padding:{SPACE.S10}px {SPACE.M14}px; color:{PALETTE.TEXT}; background:{PALETTE.PANEL};{extra_style}'>"
            f"<strong>{data.label}</strong><br/>"
            f"{no_data_html(data.label, data.reason)}</div>"
        )
    # Instrumento primero (2026-12-23): la cifra en grande y, debajo, la insignia y la cita en letra de leyenda. El
    # «: » tras la etiqueta se conserva en el marcado (lo leen pruebas y el exporte, que no lleva el CSS de la app); en
    # la app lo oculta `font-size: 0` de `.biocore-metric`, que da su tamaño a cada hijo.
    # `text_value` (revisión de la rama, M1): el valor es una frase («fuera de 12–20 (NEWS2): 2 punto(s)…»), no una
    # cifra: va en letra de texto (`.bc-metric-value--texto`), no en la grande de las lecturas.
    value_class = "bc-metric-value bc-metric-value--texto" if text_value else "bc-metric-value"
    body = f"<strong>{data.label}</strong>: <span class='{value_class}'>{data.value}</span>"
    if data.detail_parts:
        body += f"<div class='bc-metric-detail'>{' — '.join(data.detail_parts)}</div>"
    return (
        f"<div {attrs} style='border-left:4px solid {data.border_color}; border-radius:{RADIUS.LECTURA}px; "
        f"padding:{SPACE.S10}px {SPACE.M14}px; color:{PALETTE.TEXT}; background:{PALETTE.PANEL};{extra_style}'>"
        f"{body}</div>"
    )


def metric_card_to_html(data: MetricCardData) -> str:
    """`MetricCardData` -- el mismo dato que consume `render_metric_card()`
    -- formateado como HTML AUTÓNOMO (sin depender del runtime de
    Streamlit) para `app/reporting.py`. Consolidación Visual Tanda 2
    (2026-09-21): la superficie que viaja fuera de la app ahora reusa la
    MISMA resolución de honestidad que la app viva -- ver `resolve_metric_
    card()`, la única fuente. Mismo criterio visual que `render_metric_
    card()` (mismos colores de `PALETTE`, mismo orden de las partes) --
    el único cambio es el contenedor (`<div>` autónomo en vez de
    `st.markdown`)."""
    return _metric_card_markup(data, f" margin-bottom:{SPACE.S10}px;")


def resolve_validation_marker(
    validation: Optional[str], validation_detail: Optional[str] = None
) -> Optional[Tuple[str, str, str]]:
    """La misma decisión que `render_module_header(validation=...)` toma
    internamente (Consolidación Visual Tanda 1), expuesta como función
    pura para que `app/reporting.py` (Tanda 2) pueda heredar la jerarquía
    de confianza en el encabezado del export, sin reimplementar
    `_VALIDATION_TIER_STYLE`. Devuelve `(color, símbolo, texto)` o `None`
    si `validation` no es un nivel reconocido -- mismo criterio permisivo
    que `render_module_header()`: un valor inválido se ignora, no rompe
    el render."""
    if validation is None or validation not in _VALIDATION_TIER_STYLE:
        return None
    color, symbol = _VALIDATION_TIER_STYLE[validation]
    return (color, symbol, validation_detail or validation)


CONTENT_KEY = "biocore_content"     # clave del contenedor de cada página (app/main.py::main)
CONTENT_MAX_PX = 1200                # ancho máximo del contenido, centrado (pulido profesional, Parte B)
MEASURE_CH = 72                      # largo de línea máximo de un párrafo (manual v1.1, «cuerpo»: máx. 72 caracteres)


ICONS_URL = "app/static/marca/iconos"     # servida por Streamlit (server.enableStaticServing)
ROUTE_URL = "app/static/marca/ruta"

# Ícono de cada página del menú (2026-11-17). Los del kit v1.1 donde el kit trae uno; los «biocore-icono-app-*» se
# dibujaron con las reglas del manual (p. 21: línea de 1.75 en 24 x 24, puntas y uniones redondas, Trazo) y quedan
# pendientes de revisión de marca (LEEME-iconos-app.txt). Una prueba exige uno por página y que el archivo exista.
NAV_ICONS = {
    "inicio": "biocore-icono-app-inicio-papel.svg",
    "ruta": "biocore-icono-app-ruta-papel.svg",
    # T5 (2026-11-18): los destinos nuevos usan íconos del kit que ya existen (el del gemelo y el de la academia).
    "paciente": "biocore-icono-gemelo-digital-papel.svg",
    "biblioteca": "biocore-icono-academia-papel.svg",
    "temas": "biocore-icono-app-temas-papel.svg",
    "teoria": "biocore-icono-academia-papel.svg",
    "referencias": "biocore-icono-app-referencias-papel.svg",
    "ecg-3d": "biocore-icono-app-ecg-3d-papel.svg",
    "bibliografia": "biocore-icono-app-bibliografia-papel.svg",
    "pregunta": "biocore-icono-app-pregunta-papel.svg",
    "quiz": "biocore-icono-app-quiz-papel.svg",
    "caso-ciego": "biocore-icono-app-caso-ciego-papel.svg",
    "desafio-ecg": "biocore-icono-app-desafio-ecg-papel.svg",
    "caso-guiado": "biocore-icono-app-caso-guiado-papel.svg",
    "cuestionarios": "biocore-icono-app-cuestionarios-papel.svg",
    "casos-simulador": "biocore-icono-app-casos-simulador-papel.svg",
    "what-if": "biocore-icono-app-what-if-papel.svg",
    "detective": "biocore-icono-app-detective-papel.svg",
    "mi-sesion": "biocore-icono-app-mi-sesion-papel.svg",
    "gemelo": "biocore-icono-gemelo-digital-papel.svg",
    "ecg": "biocore-icono-ecg-papel.svg",
    "multisensor": "biocore-icono-fusion-de-sensores-papel.svg",
    "respiratorio": "biocore-icono-respiracion-papel.svg",
    "eeg": "biocore-icono-eeg-papel.svg",
    "emg": "biocore-icono-emg-papel.svg",
    "hrv": "biocore-icono-variabilidad-cardiaca-papel.svg",
    "biomarcadores": "biocore-icono-biomarcadores-papel.svg",
    "calculadoras": "biocore-icono-calculadoras-papel.svg",
    "pacientes": "biocore-icono-pacientes-papel.svg",
    "comparar": "biocore-icono-app-comparar-papel.svg",
    "modelo-3d": "biocore-icono-app-taller-3d-papel.svg",
    "ajustes": "biocore-icono-app-ajustes-papel.svg",
    # Foundation Release (2026-12-07): el espacio Laboratorios usa el ícono del ECG del kit y el diagnóstico, el de Ajustes.
    "laboratorios": "biocore-icono-ecg-papel.svg",
    "sistema": "biocore-icono-app-ajustes-papel.svg",
    "terminos": "biocore-icono-app-terminos-papel.svg",
    "privacidad": "biocore-icono-app-privacidad-papel.svg",
}


# El menú propio (identidad v2, `app/shell/menu.py`): sus enlaces viven en `st.container(key="bc_menu")` y el CSS los
# encuentra por esa clave y por su `href`, nunca por la estructura interna de Streamlit.
MENU_SCOPE = ".st-key-bc_menu"


def _menu_link_selectors(url: str) -> list:
    # `st.page_link` escribe el `href` relativo («ecg»; la página por defecto, «»); con una dirección base, absoluto
    # («…/ecg»). Inicio es la página por defecto: se enlaza a la raíz («» o «…/»), no a «inicio».
    hrefs = ('a[href=""]', 'a[href="inicio"]', 'a[href$="/"]', 'a[href$="/inicio"]') if url == "inicio" else \
        (f'a[href="{url}"]', f'a[href$="/{url}"]')
    return [f"{MENU_SCOPE} {href}" for href in hrefs]


def _nav_icon_selectors(url: str) -> list:
    return [f"{sel}::before" for sel in _menu_link_selectors(url)]


def nav_icon_css() -> str:
    """CSS de los íconos del menú. El espacio del ícono solo existe en los enlaces que tienen regla: antes una regla
    genérica (`a::before`) reservaba 20 px en todos y las páginas sin ícono quedaban con un hueco en blanco."""
    all_selectors = [sel for url in NAV_ICONS for sel in _nav_icon_selectors(url)]
    rules = [", ".join(all_selectors) + ' { content: ""; flex: 0 0 20px; width: 20px; height: 20px; '
             "margin-right: 10px; background: no-repeat center / contain; opacity: .8; "
             "transition: opacity .15s ease, transform .15s ease; }"]
    for url, file in NAV_ICONS.items():
        rules.append(", ".join(_nav_icon_selectors(url)) + f' {{ background-image: url("{ICONS_URL}/{file}"); }}')
    return "\n".join(rules)


def menu_systems_css() -> str:
    """Los cuatro sistemas bajo Laboratorios (identidad v2, §3.5 y §9 del diseño): un escalón de sangría y, delante del
    ícono, el cuadrito del color fuerte del sistema. El color va siempre junto a su nombre, que es el rótulo del enlace
    (en tinta, como los espacios); no dice procedencia ni estado clínico. Cada sistema abre la primera de sus páginas."""
    rules = []
    for system in SYSTEMS.values():
        link = ", ".join(_menu_link_selectors(system.pages[0]))
        after = ", ".join(f"{sel}::after" for sel in _menu_link_selectors(system.pages[0]))
        rules.append(f"{link} {{ padding-left: {SPACE.XXL}px; min-height: 36px; }}")     # sangría dentro del enlace
        rules.append(f'{after} {{ content: ""; order: -1; flex: 0 0 10px; width: 10px; height: 10px; '
                     f"margin-right: {SPACE.S}px; background: {system.strong}; }}")
    return "\n".join(rules)


def route_arrow_html(direction: str) -> str:
    """Flecha decorativa entre dos nodos de la ruta («derecha» o «izquierda»); el lector de pantalla la omite."""
    return (f'<div class="bc-arrow bc-arrow-{direction}" aria-hidden="true">'
            f'<img src="{ROUTE_URL}/biocore-ruta-flecha-{direction}.svg" alt=""></div>')


# Contenedores cuyos botones de radio se dibujan como control segmentado (experiencia visual, 2026-12-09).
_SEGMENTED = ('.st-key-bc_route_units', '.st-key-bc_route_mode', '[class*="st-key-bc_lab_controls"]')


def _seg(selector: str) -> str:
    return ", ".join(f"{scope} {selector}" for scope in _SEGMENTED)


def _streamlit_internals_css() -> str:
    """CSS que apunta a componentes de Streamlit: sus nombres internos (`data-testid`) y, en las pestañas, su rol ARIA. La guía de Streamlit pide no hacerlo: cambian entre
    versiones. Todos viven aquí para revisarlos juntos al subir de versión (verificados con Streamlit 1.69), y su número no
    crece (`tests/test_css_fragil.py`). Antes de agregar uno: un contenedor con clave (`.st-key-*`) o el tema nativo de
    `.streamlit/config.toml`. Va al final del CSS global."""
    return f"""
            /* Tanda 2 de la fase 1: botón principal = texto ON_STATE sobre PRIMARY. Streamlit no expone el color del texto
               del botón en el tema: se fija aquí (el par lo mide `CONTRAST_PAIRS`). */
            [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primary"] *,
            [data-testid="stBaseButton-primaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] * {{
                color: {PALETTE.ON_STATE} !important;
            }}
            .st-key-bc_sidebar_tools [data-testid="stCaptionContainer"] {{ {type_css('secundario')} }}
            /* Al bajar, el logo y el monitoreo suben y se quedan arriba en pequeño (animación ligada al scroll, solo CSS). */
            [data-testid="stMain"] {{ scroll-timeline: --bcmain block; }}
            /* Al pasar el cursor Streamlit oscurece el fondo con un color propio. Identidad v2 (ajuste del 2026-12-24): tinta 2
               con el texto blanco (ON_STATE, 6.71:1), para que el botón principal (en tinta) cambie al pasar el cursor. */
            [data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primary"]:active,
            [data-testid="stBaseButton-primary"]:focus-visible,
            [data-testid="stBaseButton-primaryFormSubmit"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:active {{
                background-color: {PALETTE.TINTA_2} !important;
                border-color: {PALETTE.TINTA_2} !important;
            }}
            /* Pulido estético (2026-11-18): solo tokens de PALETTE; nada cambia de lugar ni de texto. */
            [data-testid="stHeader"] {{ background: {rgba(PALETTE.BACKGROUND, 0.72)} !important; backdrop-filter: blur(10px);
                -webkit-backdrop-filter: blur(10px); }}
            [data-testid="stSidebar"] {{ background: {PALETTE.PANEL}; border-right: 1px solid {PALETTE.GRID}; }}
            [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"],
            [data-testid="stBaseButton-primaryFormSubmit"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
                border-radius: {RADIUS.CONTROL}px !important; padding-left: {SPACE.L18}px; padding-right: {SPACE.L18}px;
                transition: background-color .15s ease, border-color .15s ease, translate .15s ease; }}
            [data-testid="stBaseButton-secondary"] {{ border-color: {PALETTE.BORDE} !important; }}
            /* Botón principal deshabilitado (p. ej. «Ingresar al laboratorio» sin la casilla): la regla ON_STATE de arriba
               dejaba su texto oscuro sobre fondo oscuro, invisible. Texto NEUTRAL sobre el fondo (medido en CONTRAST_PAIRS). */
            [data-testid="stBaseButton-primary"]:disabled, [data-testid="stBaseButton-primary"]:disabled * {{
                color: {PALETTE.NEUTRAL} !important; }}
            [data-testid="stBaseButton-primary"]:disabled {{ background: transparent !important;
                border: 1px solid {PALETTE.GRID} !important; }}
            [data-testid="stBaseButton-secondary"]:hover {{ border-color: {PALETTE.TRAZO} !important;
                background: {PALETTE.RESALTE} !important; translate: 0 -1px; }}
            [data-testid="stBaseButton-secondary"]:hover * {{ color: {PALETTE.TINTA_TITULO} !important; }}
            /* Desplegables (2026-12-09): una lista con separadores, no cajas apiladas. */
            [data-testid="stExpander"] details {{ border: 0 !important; border-top: 1px solid {PALETTE.GRID} !important;
                border-radius: 0 !important; background: transparent; }}
            [data-testid="stExpander"] summary {{ transition: background-color .15s ease; border-radius: {RADIUS.CONTROL}px;
                padding-left: {SPACE.S}px; }}
            [data-testid="stExpander"] summary:hover {{ background: {rgba(PALETTE.TRAZO, 0.06)}; }}
            [data-testid="stExpander"] summary p {{ {type_css('h5')} }}
            /* Pestañas: por su rol ARIA (Streamlit 1.69 dejó BaseWeb). La elegida la marca el tema (raya en `primaryColor`). */
            [role="tablist"] {{ gap: {SPACE.XS}px; }}
            /* La raya inferior es la que Streamlit ya dibuja (`::after`, 2 px): se afina a 1 px en GRID en vez de sumar otra.
               La pestaña va por encima para que la raya no tape la marca de la elegida. */
            [role="tablist"]::after {{ height: 1px; background: {PALETTE.GRID}; }}
            [role="tab"] {{ z-index: 1; border-radius: {RADIUS.CONTROL}px {RADIUS.CONTROL}px 0 0;
                padding: {SPACE.S}px {SPACE.M14}px !important; }}
            [role="tab"]:hover {{ background: {PALETTE.RESALTE}; }}
            /* Avisos (2026-12-09): sobrios. Fondo de panel, texto normal y una barra a la izquierda con el color del tipo
               (el tipo también va en el texto del aviso). */
            [data-testid="stAlert"], [data-testid="stAlertContainer"] {{ border-radius: {RADIUS.LECTURA}px !important; }}
            [data-testid="stAlertContainer"] {{ background: {PALETTE.PANEL} !important; color: {PALETTE.TEXT} !important;
                border-left: 3px solid {PALETTE.NEUTRAL}; }}
            [data-testid="stAlertContainer"] * {{ color: {PALETTE.TEXT} !important; }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ border-left-color: {PALETTE.WARNING}; }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ border-left-color: {PALETTE.CRITICAL}; }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ border-left-color: {PALETTE.STABLE}; }}
            [data-testid="stDataFrame"], [data-testid="stTable"] {{ border: 1px solid {PALETTE.GRID}; border-radius: {RADIUS.MOSAICO}px;
                overflow: hidden; }}
            /* El texto de Markdown de Streamlit lleva un margen inferior negativo: dentro de la barra cortaba la segunda línea. */
            .st-key-bc_context [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
            .st-key-bc_context [data-testid="stMarkdownContainer"] > div {{ margin-bottom: 0 !important; }}
            .st-key-bc_monitor [data-testid="stCaptionContainer"] {{ margin-top: {SPACE.L}px; }}
            /* Accesos rápidos y acciones del vacío: enlaces como chips en una fila que se acomoda sola. */
            .st-key-bc_quick [data-testid="stPageLink"] a, .st-key-bc_empty_actions [data-testid="stPageLink"] a {{
                background: {PALETTE.PANEL}; border: 1px solid {PALETTE.BORDE}; border-radius: {RADIUS.PILDORA}px;
                padding: {SPACE.S6}px {SPACE.M14}px; }}
            .st-key-bc_quick [data-testid="stPageLink"] a:hover, .st-key-bc_empty_actions [data-testid="stPageLink"] a:hover {{
                background: {PALETTE.RESALTE}; }}
            [class*="st-key-bc_card"] [data-testid="stPageLink"] a p, .st-key-bc_quick [data-testid="stPageLink"] a p,
            .st-key-bc_empty_actions [data-testid="stPageLink"] a p {{ color: {PALETTE.ACCENT_ON_DARK}; }}
            [class*="st-key-bc_tile_"] [data-testid="stPageLink"] a {{ padding-left: 0; padding-right: 0; }}
            [class*="st-key-bc_tile_"] [data-testid="stPageLink"] a p {{ {type_css('h5')} color: {PALETTE.TINTA_TITULO}; }}
            {_seg('[data-testid="stRadioOption"]')} {{
                margin: 0 !important; padding: {SPACE.S}px {SPACE.L}px; border-radius: {RADIUS.CONTROL}px; cursor: pointer;
                transition: background-color .15s ease; }}
            {_seg('[data-testid="stRadioOption"] > div > div:first-child')} {{ display: none; }}
            {_seg('[data-testid="stRadioOption"]:hover')} {{ background: {rgba(PALETTE.TRAZO, 0.06)}; }}
            {_seg('[data-testid="stRadioOption"][data-selected="true"]')} {{ background: {PALETTE.RESALTE}; }}
            {_seg('[data-testid="stRadioOption"][data-selected="true"] p')} {{ color: {PALETTE.TINTA_TITULO}; font-weight: 600; }}
            {_seg('[data-testid="stRadioOption"]:focus-within')} {{ outline: 2px solid {PALETTE.ACCENT_ON_DARK}; }}
            /* Instrumento primero (2026-12-23): con deslizadores o listas, la barra es una cuadrícula (dos o tres por
               fila en escritorio, una en el celular) para que los controles no empujen la señal fuera de la primera
               pantalla. La fuente, los avisos, las leyendas y los cargadores ocupan la fila entera. Sin `:has()` el
               navegador los apila como antes. */
            [class*="st-key-bc_lab_controls"]:has([data-testid="stSlider"], [data-testid="stSelectbox"]) {{
                display: grid !important; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
                column-gap: {SPACE.XL}px; row-gap: {SPACE.S}px; align-items: end; }}
            [class*="st-key-bc_lab_controls"] > :has([data-testid="stRadio"]),
            [class*="st-key-bc_lab_controls"] > :has([data-testid="stCaptionContainer"]),
            [class*="st-key-bc_lab_controls"] > :has([data-testid="stFileUploader"]),
            [class*="st-key-bc_lab_controls"] > :has([data-testid="stAlert"]),
            [class*="st-key-bc_lab_controls"] > :has([data-testid="stTextArea"]),
            [class*="st-key-bc_lab_controls"] > :has(> [data-testid="stMarkdown"]),
            [class*="st-key-bc_lab_controls"] > [data-testid="stLayoutWrapper"] {{ grid-column: 1 / -1; }}
            [class*="bc_lab_results"] [data-testid="stMarkdownContainer"] p {{ color: {PALETTE.TINTA_2}; }}
            .st-key-bc_stepper [data-testid="stLayoutWrapper"]:has(> [class*="st-key-bc_step_"]) {{ width: auto !important;
                flex: 0 0 auto !important; }}
            /* Una tabla escrita en Markdown o HTML nunca se corta ni se aplasta: si no cabe, se desliza a lo ancho. */
            .st-key-{CONTENT_KEY} [data-testid="stMarkdownContainer"] table {{ display: block; max-width: 100%;
                overflow-x: auto; }}
            .st-key-bc_thread [data-testid="stBaseButton-tertiary"] p,
            [class*="st-key-bc_ask_ref_"] [data-testid="stBaseButton-tertiary"] p {{ color: {PALETTE.ACCENT_ON_DARK}; text-align: left; }}
            .st-key-bc_thread [data-testid="stBaseButton-tertiary"]:hover p {{ text-decoration: underline; text-underline-offset: 2px; }}
            /* Columnas que se apilan antes de lo que Streamlit apila (640 px): en una tableta, el contenido principal
               arriba y el contexto debajo. Solo en contenedores con clave `bc_stack_*` y en el monitor. */
            @media (max-width: 960px) {{
                [class*="st-key-bc_stack"] [data-testid="stHorizontalBlock"],
                .st-key-bc_context [data-testid="stHorizontalBlock"],
                [class*="st-key-bc_monitor"] [data-testid="stHorizontalBlock"],
                [class*="bc_lab_results"] [data-testid="stHorizontalBlock"] {{ flex-direction: column; gap: {SPACE.L}px; }}
                [class*="st-key-bc_stack"] [data-testid="stColumn"],
                .st-key-bc_context [data-testid="stColumn"],
                [class*="st-key-bc_monitor"] [data-testid="stColumn"],
                [class*="bc_lab_results"] [data-testid="stColumn"] {{ width: 100% !important; flex: 1 1 auto !important; }}
            }}
            /* Instrumento primero (2026-12-23, docs/evolution/10_INSTRUMENTO_PRIMERO.md). Marco: el contenido empieza
               justo bajo la cabecera de Streamlit (60 px) en vez de 6rem más abajo, y los encabezados no muestran su
               ícono de enlace (en el celular quedaba visible junto a cada título). */
            [data-testid="stMainBlockContainer"] {{ padding-top: {SPACE.X64}px; }}
            [data-testid="stHeaderActionElements"] {{ display: none; }}
    """


def inject_global_theme() -> None:
    """Estilo global de la app -- Consolidación Visual Tanda 1 (2026-09-20).
    Reemplaza `inject_biocore_css()` (antes en `app/main.py`), que inyectaba
    un degradado cian con valores hex propios (`#05101f`/`#040812`,
    glow `rgba(12,185,221,...)`) que GANABAN visualmente sobre el fondo
    plano de `.streamlit/config.toml` -- dos fuentes de "cuál es el fondo
    de la app" que nunca coincidían por diseño, desde antes de que este
    módulo existiera. Aquí el fondo/acento se construyen desde `PALETTE`,
    la misma fuente que ya usa el resto de este archivo.

    Las clases `.biocore-card`/`.biocore-panel`/`.status-pill`/
    `.pulse-dot` del bloque original se RETIRAN -- confirmado por grep en
    todo el repo que ningún elemento en ningún archivo las usa; eran CSS
    muerto desde que se escribieron."""
    st.markdown(
        f"""
        <style>
            :root {{ color-scheme: light; }}
            /* Tema Papel (2026-12-09): fondo plano, sin el resplandor radial del tema Monitor. El contenedor de la app
               toma el mismo fondo y texto del tema nativo (`backgroundColor`, `textColor` de config.toml). */
            html, body {{
                background: {PALETTE.BACKGROUND};
                color: {PALETTE.TEXT};
            }}
            /* Pulido profesional (Parte B): el contenido de cada página vive en `st.container(key=CONTENT_KEY)` y se
               limita a CONTENT_MAX_PX, centrado; los párrafos a MEASURE_CH caracteres. Selector por clave de
               contenedor (.st-key-*), el que recomienda la guía de Streamlit: no depende de la estructura interna del
               DOM. Las gráficas (tiras de ECG incluidas) usan todo el ancho del contenedor. */
            .st-key-{CONTENT_KEY} {{ max-width: {CONTENT_MAX_PX}px; margin-left: auto; margin-right: auto; }}
            .st-key-{CONTENT_KEY} p, .st-key-{CONTENT_KEY} li {{ max-width: {MEASURE_CH}ch; }}
            /* Cierre de la Fase 1 (2026-12-07): los títulos de la página con la escala del kit v1.1 (`TYPE`); h1-h3 en
               tinta-titulo. El texto corrido conserva el tamaño de Streamlit (16 px = `cuerpo`) con el interlineado del
               kit: un tamaño en cada `p` cambiaría también rótulos, pestañas y leyendas, que Streamlit ya dibuja a 14 px. */
            .st-key-{CONTENT_KEY} h1 {{ {type_css('h1')} }}
            .st-key-{CONTENT_KEY} h2 {{ {type_css('h2')} }}
            .st-key-{CONTENT_KEY} h3 {{ {type_css('h3')} }}
            .st-key-{CONTENT_KEY} h4 {{ {type_css('h4')} }}
            .st-key-{CONTENT_KEY} h5 {{ {type_css('h5')} }}
            .st-key-{CONTENT_KEY} h6 {{ {type_css('h6')} }}
            .st-key-{CONTENT_KEY} h1, .st-key-{CONTENT_KEY} h2, .st-key-{CONTENT_KEY} h3 {{ color: {PALETTE.TINTA_TITULO}; }}
            /* Identidad v2: el enlace es del color del texto (tinta), así que se reconoce por su subrayado. Los mosaicos,
               los nodos del camino del órgano (ya son botones con borde) y el menú no lo llevan. */
            .st-key-{CONTENT_KEY} a, .st-key-bc_sidebar_tools a {{
                text-decoration: underline; text-underline-offset: 3px; text-decoration-color: {PALETTE.ACCENT_ON_DARK}; }}
            .st-key-{CONTENT_KEY} [class*="st-key-bc_tile_"] a, .st-key-{CONTENT_KEY} [class*="st-key-bc_node"] a {{
                text-decoration: none; }}
            /* Encabezado de módulo: el ícono dibujado de la página (el del menú) en su recuadro del kit, a 14 px del h1. */
            .bc-module-header {{ display: flex; align-items: center; gap: {SPACE.M14}px; margin: 0 0 {SPACE.S}px 0; }}
            .bc-module-icon {{ display: inline-flex; flex: 0 0 auto; padding: {SPACE.S6}px; border-radius: {RADIUS.MOSAICO}px;
                background: {PALETTE.PANEL}; box-shadow: {RING}; }}
            /* El sistema de un laboratorio arriba del título (§3.5): el cuadrito de su color, como en el menú. */
            .bc-module-titulo {{ min-width: 0; }}
            .bc-module-sistema-color {{ display: inline-block; width: 10px; height: 10px; margin-right: {SPACE.S}px;
                vertical-align: baseline; }}
            /* Pasaporte de evidencia (2026-11-17): el botón de cada valor mide al menos 44 px de alto (WCAG 2.5.5, tamaño
               del objetivo), igual con el dedo que con el cursor. Selector por clave del popover (.st-key-*). */
            [class*="st-key-passport_"] button {{ min-height: 44px; }}
            /* Rediseño Duolingo + Apple (2026-11-17): tarjetas, franja de monitoreo, ruta, chips y carrusel. Solo tokens de
               PALETTE; el único color vivo es TRAZO. Selectores por clave de contenedor (.st-key-*). */
            /* Experiencia visual (2026-12-09): tres niveles de superficie y ningún contorno de adorno. La página
               (`fondo-pagina`), la región agrupada (`fondo-panel`, sin borde) y el vidrio del monitor (`fondo-vidrio`, con
               el anillo de Trazo), reservado a lo que el paciente muestra. */
            [class*="st-key-bc_card"] {{ border-radius: {RADIUS.ORGANO}px !important; background: {PALETTE.PANEL};
                border: 0 !important; padding: {SPACE.XL}px !important; }}
            [class*="st-key-bc_monitor"] {{ border-radius: {RADIUS.ORGANO}px !important; border: 0 !important;
                background: {PALETTE.VIDRIO}; box-shadow: {RING}; padding: {SPACE.XL}px !important; }}
            [class*="st-key-bc_node"] a, [class*="st-key-bc_node"] button {{ min-height: 56px; border-radius: {RADIUS.PILDORA}px !important;
                border: 2px solid {PALETTE.TRAZO} !important; padding: {SPACE.S}px {SPACE.XL}px !important; }}
            [class*="st-key-bc_node_b"] {{ margin-left: 22%; }}
            [class*="st-key-bc_node"] a, [class*="st-key-bc_node"] button {{ transition: background-color .15s ease, translate .15s ease; }}
            [class*="st-key-bc_node"] a:hover, [class*="st-key-bc_node"] button:hover {{ background: {PALETTE.RESALTE} !important;
                translate: 0 -2px; }}
            [class*="st-key-bc_node"] a:hover *, [class*="st-key-bc_node"] button:hover * {{ color: {PALETTE.TINTA_TITULO} !important; }}
            [class*="st-key-bc_node"] a:focus-visible, [class*="st-key-bc_node"] button:focus-visible,
            [class*="st-key-bc_card"] a:focus-visible, [class*="st-key-bc_card"] button:focus-visible {{
                outline: 2px solid {PALETTE.ACCENT_ON_DARK} !important; outline-offset: 3px; }}
            /* Flechas de la ruta (`route_arrow_html`): la línea punteada avanza hacia el siguiente nodo; la animación vive
               en el SVG y se detiene con prefers-reduced-motion. Ocupan la franja entre el nodo izquierdo y el derecho. */
            .bc-arrow {{ width: 26%; margin: -{SPACE.M}px 0 -{SPACE.M}px 4%; line-height: 0; pointer-events: none; }}
            .bc-arrow img {{ display: block; width: 100%; height: auto; }}
            [class*="st-key-bc_cmp_col"] {{ border-right: 2px solid {PALETTE.TRAZO}; padding-right: {SPACE.M}px; }}
            [class*="st-key-bc_"] button {{ min-height: 44px; }}
            /* Títulos de las páginas sin `render_module_header` (Hoy, los espacios, la Ruta): el h1 del kit. El rótulo de
               arriba va en estilo oración (manual v1.1: sin mayúsculas sostenidas). */
            .bc-hero {{ {type_css('h1')} color: {PALETTE.TINTA_TITULO}; margin: 0 0 {SPACE.S6}px 0; }}
            .bc-hub-icon {{ width: 28px; height: 28px; opacity: .85; margin-bottom: {SPACE.XS}px; }}
            .bc-eyebrow {{ {type_css('h6')} color: {PALETTE.ACCENT_ON_DARK}; }}
            .bc-chip {{ display: inline-flex; align-items: center; gap: {SPACE.S6}px; border: 1px solid {PALETTE.GRID};
                border-radius: {RADIUS.PILDORA}px; padding: {SPACE.XS}px {SPACE.M}px; margin: 0 {SPACE.S6}px {SPACE.S6}px 0;
                color: {PALETTE.TEXT}; {type_css('secundario')} }}
            .bc-chip b {{ color: {PALETTE.ACCENT_ON_DARK}; }}
            .bc-dots {{ display: flex; gap: {SPACE.S}px; justify-content: center; margin: {SPACE.S}px 0; }}
            .bc-dots span {{ width: 10px; height: 10px; border-radius: {RADIUS.PILDORA}px; background: {PALETTE.GRID}; }}
            .bc-dots span.on {{ background: {PALETTE.TRAZO}; width: 26px; }}
            .bc-value {{ {type_css('h2')} color: {PALETTE.TEXT}; font-variant-numeric: tabular-nums; }}
            .bc-mini b {{ font-family: {FONT_NUMBERS}; font-variant-numeric: tabular-nums; }}
            .bc-lema {{ display: inline-block; border: 1px solid {PALETTE.TRAZO}; border-radius: {RADIUS.PILDORA}px;
                padding: {SPACE.S6}px {SPACE.L18}px; background: {PALETTE.PANEL}; color: {PALETTE.TINTA_TITULO};
                {type_css('h4')} margin: {SPACE.S6}px 0 {SPACE.S}px 0; }}
            .bc-logo img {{ height: 64px; width: auto; }}
            {seal_css()}
            .bc-chip:has(.bc-seal) {{ border: 0; padding-left: 0; }}
            .bc-activity ul, .bc-alerts ul {{ margin: 0; padding-left: {SPACE.L}px; }}
            .bc-activity li, .bc-alerts li {{ margin-bottom: {SPACE.S6}px; }}
            .bc-alerts p {{ margin: 0 0 {SPACE.S}px 0; }}
            .bc-illus {{ float: right; width: 72px; height: 72px; margin: 0 0 {SPACE.S}px {SPACE.M}px; }}
            .bc-preview {{ border: 1px solid {PALETTE.GRID}; border-radius: {RADIUS.LAMINA}px; overflow: hidden;
                background: {PALETTE.VIDRIO}; }}
            .bc-preview img {{ display: block; width: 100%; height: auto; }}
            /* Menú lateral con íconos dibujados (kit v1.1 y «biocore-icono-app-*», sin librería genérica). Cada página
               tiene su regla (`NAV_ICONS`, `nav_icon_css`): ningún enlace reserva un hueco sin ícono. */
            /* Menú (2026-12-09; propio desde la identidad v2, `app/shell/menu.py`): una lista sin contornos. El espacio de
               la página abierta (y su sistema) va en un contenedor `bc_menu_on_*`: fondo resaltado, ícono entero y texto
               en tinta-título y seminegrita; las demás, en silencio (sin el fondo que Streamlit pone a la página actual,
               que en una página fuera del menú no marcaría nada). */
            {MENU_SCOPE} {{ gap: 0; }}
            {MENU_SCOPE} a {{ border: 0; border-radius: {RADIUS.CONTROL}px !important; min-height: 40px;
                margin: {SPACE.XS}px {SPACE.S}px; padding-left: {SPACE.M}px; background: transparent;
                transition: background-color .15s ease; }}
            {MENU_SCOPE} a * {{ color: {PALETTE.TEXT}; font-weight: 400; }}
            [class*="st-key-bc_menu_on_"] a {{ background: {PALETTE.RESALTE}; }}
            [class*="st-key-bc_menu_on_"] a * {{ color: {PALETTE.TINTA_TITULO}; font-weight: 600; }}
            {MENU_SCOPE} a:hover {{ background: {rgba(PALETTE.TRAZO, 0.06)}; }}
            {MENU_SCOPE} a:hover * {{ color: {PALETTE.TINTA_TITULO}; }}
            [class*="st-key-bc_menu_on_"] a:hover {{ background: {PALETTE.RESALTE}; }}
            /* Debajo del menú, las herramientas (buscar, IA, idioma) en un pie discreto. */
            .st-key-bc_sidebar_tools {{ margin-top: {SPACE.S}px; gap: {SPACE.S}px; }}
            {MENU_SCOPE} a:focus-visible {{ outline: 2px solid {PALETTE.ACCENT_ON_DARK}; outline-offset: 2px; }}
            {nav_icon_css()}
            {menu_systems_css()}
            {MENU_SCOPE} a:hover::before, [class*="st-key-bc_menu_on_"] a::before {{ opacity: 1; transform: scale(1.1); }}
            .st-key-bc_sticky {{ position: fixed; top: 0.7rem; left: 50%; transform: translateX(-50%); z-index: 1000;
                display: flex; align-items: center; gap: {SPACE.M14}px; background: {PALETTE.PANEL}; border: 1px solid {PALETTE.GRID};
                border-radius: {RADIUS.PILDORA}px; padding: {SPACE.XS}px {SPACE.L}px; width: auto !important; max-width: 92vw; }}
            .bc-mini {{ display: flex; align-items: center; gap: {SPACE.M14}px; color: {PALETTE.TEXT}; {type_css('secundario')}
                white-space: nowrap; }}
            .bc-mini img {{ height: 22px; width: auto; }}
            /* Franja fija de la Ruta (T3): el paciente siempre presente, abajo al centro en toda la página (arriba la
               tapaba el encabezado de Streamlit). */
            .bc-franja {{ position: fixed; bottom: 0.8rem; left: 50%; transform: translateX(-50%); z-index: 999991;
                background: {PALETTE.PANEL}; border: 1px solid {PALETTE.GRID}; border-radius: {RADIUS.ORGANO}px;
                padding: {SPACE.S6}px {SPACE.L}px; max-width: 70vw; flex-wrap: wrap; white-space: normal; row-gap: {SPACE.XS}px; }}
            .bc-franja-saved {{ color: {PALETTE.ACCENT_ON_DARK}; font-weight: 600; }}
            .bc-franja-when {{ color: {PALETTE.NEUTRAL}; {type_css('leyenda')} }}
            .bc-franja-space {{ height: 96px; }}
            /* En el celular, una sola línea que se desliza (abajo, como en pantallas anchas: arriba tapa el menú). */
            @media (max-width: 640px) {{
                .bc-franja {{ bottom: 0.6rem; max-width: 94vw; overflow-x: auto; flex-wrap: nowrap; white-space: nowrap; }}
            }}
            [class*="st-key-bc_node"] button:disabled, [class*="st-key-bc_node"] button:disabled * {{ opacity: 1; color: {PALETTE.TINTA_TITULO} !important; background: {PALETTE.RESALTE} !important; border-color: {PALETTE.TRAZO} !important; }}
            @supports (animation-timeline: scroll()) {{
                .st-key-bc_sticky {{ animation: bc-reveal linear both; animation-timeline: --bcmain; animation-range: 160px 320px; }}
            }}
            /* Animaciones de scroll (2026-11-17): tarjetas, monitoreo, nodos y flechas aparecen al entrar en la vista.
               Solo donde el navegador soporta view(); sin soporte, todo se ve desde el inicio. */
            /* Un solo movimiento al cargar (la página aparece); nada aparece por partes al bajar. */
            .bc-preview img {{ animation: bc-draw 1.6s ease-out both; }}
            /* Biocore es plano (kit v1.1): sin sombra proyectada al pasar el cursor; el anillo interior de Trazo. */
            [class*="st-key-bc_card"] {{ transition: box-shadow .2s ease; }}
            [class*="st-key-bc_card"]:hover {{ box-shadow: {RING}; }}
            @keyframes bc-rise {{ from {{ opacity: 0; transform: translateY(18px) scale(0.98); }} to {{ opacity: 1; transform: none; }} }}
            @keyframes bc-draw {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}
            @keyframes bc-reveal {{ from {{ opacity: 0; visibility: hidden; }} to {{ opacity: 1; visibility: visible; }} }}
            @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
            .st-key-{CONTENT_KEY} p, .st-key-{CONTENT_KEY} li {{ line-height: {TYPE['cuerpo'].line_height:g}; }}
            button:focus-visible, a:focus-visible, [role="tab"]:focus-visible, summary:focus-visible {{
                outline: 2px solid {PALETTE.ACCENT_ON_DARK} !important; outline-offset: 2px; }}
            /* El radio de los campos (texto, número, listas, áreas de texto) y del popover es el `baseRadius` de config.toml. */
            hr {{ border-color: {PALETTE.GRID} !important; opacity: 0.8; }}
            ::selection {{ background: {PALETTE.RESALTE}; color: {PALETTE.TINTA_TITULO}; }}
            * {{ scrollbar-width: thin; scrollbar-color: {PALETTE.GRID} transparent; }}
            ::-webkit-scrollbar {{ width: 10px; height: 10px; }}
            ::-webkit-scrollbar-thumb {{ background: {PALETTE.GRID}; border-radius: {RADIUS.PILDORA}px; border: 2px solid transparent;
                background-clip: content-box; }}
            ::-webkit-scrollbar-thumb:hover {{ background-color: {PALETTE.NEUTRAL}; }}
            /* Foundation Release (2026-12-07): la barra de contexto arriba de cada página y el estado por sistema de Hoy.
               No es fija al bajar: Streamlit envuelve cada contenedor en otro del mismo alto y `sticky` no tiene dónde
               moverse (se probó en la app corriendo). */
            /* Barra de contexto (2026-12-09): una línea de estado sin caja, bajo las migas de pan, con un separador. */
            .st-key-bc_context {{ background: transparent; border: 0; border-bottom: 1px solid {PALETTE.GRID};
                border-radius: 0; padding: 0 0 {SPACE.S}px 0; margin-bottom: {SPACE.L}px; }}
            .bc-context {{ {type_css('secundario')} line-height: {TYPE['cuerpo'].line_height:g}; color: {PALETTE.TEXT}; }}
            .bc-context code {{ color: {PALETTE.TINTA_TITULO}; background: transparent; padding: 0; }}
            .bc-context-sep {{ color: {PALETTE.NEUTRAL}; margin: 0 {SPACE.S}px; }}
            /* Hoy (2026-12-09): los sistemas en una fila de columnas separadas por una raya arriba, sin cajas. */
            .bc-systems {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: {SPACE.XL}px;
                margin-bottom: {SPACE.S}px; }}
            .bc-system {{ border-top: 2px solid {PALETTE.GRID}; padding-top: {SPACE.M}px; color: {PALETTE.TEXT};
                {type_css('secundario')} line-height: {TYPE['cuerpo'].line_height:g}; }}
            .bc-system .bc-eyebrow {{ display: block; margin-bottom: {SPACE.XS}px; }}
            .bc-systems-empty {{ display: block; color: {PALETTE.TINTA_2}; {type_css('secundario')} }}
            .bc-activity, .bc-alerts {{ border-top: 0; padding-top: 0; }}
            @media (max-width: 1024px) {{ .bc-systems {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
            @media (max-width: 640px) {{ .bc-systems {{ grid-template-columns: 1fr; }} }}
            /* Cabecera de Hoy: el título y el logotipo pequeño en la misma línea; el lema y el descriptor debajo. */
            .bc-page-head {{ display: flex; align-items: center; justify-content: space-between; gap: {SPACE.L}px; }}
            .bc-page-head .bc-hero {{ margin: 0; }}
            .bc-head-logo {{ height: 28px; width: auto; opacity: .92; }}
            .bc-page-sub {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; margin: {SPACE.S}px 0 {SPACE.XL}px 0; }}
            .bc-lema-inline {{ color: {PALETTE.TINTA_TITULO}; font-weight: 600; margin-right: {SPACE.XS}px; }}
            /* El monitor del paciente: lecturas grandes (estilo «lectura»), su unidad, su sello y sus puntos NEWS2. */
            .bc-monitor-head {{ display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap;
                gap: {SPACE.S}px; margin-bottom: {SPACE.L}px; }}
            .bc-monitor-id {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; }}
            .bc-monitor-id code {{ color: {PALETTE.TINTA_TITULO}; background: transparent; padding: 0; }}
            .bc-readings {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: {SPACE.XL}px; }}
            .bc-reading-label {{ {type_css('h6')} color: {PALETTE.TINTA_2}; margin-bottom: {SPACE.XS}px; }}
            .bc-reading-value {{ {type_css('lectura')} color: {PALETTE.TINTA_TITULO}; margin-bottom: {SPACE.S6}px; }}
            .bc-reading-unit {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; margin-left: {SPACE.S6}px; }}
            .bc-reading-none {{ {type_css('h3')} color: {PALETTE.NEUTRAL}; }}
            .bc-reading-note {{ {type_css('leyenda')} color: {PALETTE.TINTA_2}; margin-top: {SPACE.XS}px; }}
            .bc-empty-title {{ {type_css('h2')} color: {PALETTE.TINTA_TITULO}; margin: {SPACE.S}px 0 {SPACE.S}px 0; }}
            .bc-empty-text {{ color: {PALETTE.TEXT}; max-width: 60ch; margin: 0 0 {SPACE.L}px 0; }}
            .bc-alerts-none {{ margin: 0 0 {SPACE.XS}px 0 !important; }}
            .bc-alerts-why {{ {type_css('leyenda')} color: {PALETTE.TINTA_2}; }}
            .bc-section {{ {type_css('h2')} color: {PALETTE.TINTA_TITULO}; margin: {SPACE.XXL}px 0 {SPACE.M}px 0; }}
            /* Actividad: una línea de tiempo con la hora a la izquierda y separadores finos. */
            .bc-activity ul, .bc-alerts ul {{ list-style: none; margin: 0; padding: 0; }}
            .bc-activity li, .bc-alerts li {{ padding: {SPACE.S10}px 0; border-bottom: 1px solid {PALETTE.GRID};
                margin: 0 !important; max-width: none !important; }}
            .bc-activity li .bc-franja-when {{ display: inline-block; min-width: 88px; }}
            /* Mosaicos de los espacios (Paciente, los laboratorios, Biblioteca, Ajustes): superficie de panel sin contorno; el
               nombre de la página en tinta-título; con el cursor encima, el anillo de Trazo. */
            [class*="st-key-bc_tile_"] {{ background: {PALETTE.PANEL}; border-radius: {RADIUS.LAMINA}px;
                padding: {SPACE.L}px {SPACE.L}px !important; height: 100%; transition: box-shadow .15s ease; gap: {SPACE.XS}px; }}
            [class*="st-key-bc_tile_"]:hover {{ box-shadow: {RING}; }}
            /* Instrumento primero (2026-12-23): cada mosaico es una fila: el ícono en su columna de 28 px y, a su lado,
               el nombre y la descripción; la miniatura del registro real (si la hay) a todo el ancho debajo. */
            [class*="st-key-bc_tile_"] {{ display: grid !important; grid-template-columns: 28px minmax(0, 1fr);
                column-gap: {SPACE.M}px; row-gap: {SPACE.XS}px; align-content: start; }}
            [class*="st-key-bc_tile_"] > * {{ grid-column: 2; min-width: 0; }}
            [class*="st-key-bc_tile_"] > :has(.bc-hub-icon-box) {{ grid-column: 1; grid-row: 1 / span 2; }}
            [class*="st-key-bc_tile_"] > :has(.bc-hub-figure) {{ grid-column: 1 / -1; }}
            .bc-hub-icon-box {{ width: 28px; height: 28px; }}
            .bc-hub-icon-box .bc-hub-icon {{ display: block; margin: 0; }}
            .bc-hub-figure {{ margin: {SPACE.S}px 0 0 0; }}
            .bc-hub-thumb {{ display: block; width: 100%; height: 44px; }}
            .bc-hub-figure figcaption {{ {type_css('leyenda')} color: {PALETTE.TINTA_2}; margin-top: {SPACE.XS}px; }}
            /* Controles segmentados (2026-12-09): los selectores de modo y de unidad de la Ruta son botones de radio
               (las pruebas y el estado los leen así) dibujados como un control segmentado: sin el círculo, la opción
               elegida con fondo resaltado. Solo dentro de su contenedor con clave. */
            {_seg('[role="radiogroup"]')} {{
                display: inline-flex; flex-wrap: wrap; gap: {SPACE.XS}px; background: {PALETTE.PANEL};
                padding: {SPACE.XS}px; border-radius: {RADIUS.MOSAICO}px; }}
            /* La barra de controles de un laboratorio: arriba de la señal, en una superficie de panel. Dentro, la
               fuente como control segmentado (el fondo del panel ya agrupa: el grupo de opciones va sobre la página). */
            [class*="st-key-bc_lab_controls"] {{ background: {PALETTE.PANEL}; border-radius: {RADIUS.LAMINA}px;
                padding: {SPACE.L}px {SPACE.XL}px !important; margin-bottom: {SPACE.L}px; box-shadow: {RING}; }}
            [class*="st-key-bc_lab_controls"] [role="radiogroup"] {{ background: {PALETTE.BACKGROUND}; }}
            [class*="bc_lab_results"] {{ margin-top: {SPACE.L}px; }}
            /* Identidad v2, fase 3, tarea 7: la fuente es un control segmentado nativo en su contenedor con clave
               (`instruments.base.source_control`, con `wrap=True`: las opciones pasan a otra fila). `wrap` no parte el
               TEXTO de una opción: «Simulación: acoplamiento cardiopulmonar…» se salía de la barra a 390 px (probado).
               Por eso la opción larga se parte en líneas dentro de su botón con estas reglas, sin puntos suspensivos.
               La regla de los radios dibujados como segmentado (`_seg`) también encuentra este `radiogroup`: aquí se
               anula (sin hueco, relleno ni fondo propios) para que se vea el control nativo. */
            [class*="st-key-bc_lab_source"] [role="radiogroup"] {{ gap: 0; padding: 0; background: transparent; }}
            [class*="st-key-bc_lab_source"] button {{ height: auto !important; min-height: 2.5rem; max-width: 100%; }}
            [class*="st-key-bc_lab_source"] button * {{ white-space: normal !important; overflow: visible !important;
                text-overflow: clip !important; text-align: left; }}
            /* Identidad v2, fase 3, tarea 7: en el celular la barra lleva el relleno de lámina del celular (esp-12) y
               los deslizadores van de dos en dos, para que la fuente y sus controles no empujen la señal fuera de la
               primera pantalla y media. La fuente, los avisos y los cargadores siguen ocupando la fila entera. */
            @media (max-width: 640px) {{
                [class*="st-key-bc_lab_controls"] {{ padding: {SPACE.M}px !important;
                    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)) !important; column-gap: {SPACE.L}px !important; }}
            }}
            .st-key-bc_route_units {{ margin-bottom: {SPACE.XL}px; }}
            /* Paso a paso de la Ruta: una línea fina detrás de los pasos; el abierto en Núcleo, los visitados con el
               borde de Trazo, los que faltan en silencio. */
            .st-key-bc_stepper {{ background: linear-gradient({PALETTE.GRID}, {PALETTE.GRID}) center / 100% 1px no-repeat;
                margin: {SPACE.L}px 0 {SPACE.XL}px 0; }}
            [class*="st-key-bc_step_"] button {{ min-height: 40px; border-radius: {RADIUS.PILDORA}px !important;
                background: {PALETTE.BACKGROUND} !important; border: 1px solid {PALETTE.GRID} !important; }}
            [class*="st-key-bc_step_"] button p {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; white-space: nowrap; }}
            [class*="st-key-bc_step_done"] button {{ border-color: {PALETTE.TRAZO} !important; }}
            [class*="st-key-bc_step_done"] button p {{ color: {PALETTE.TEXT}; }}
            [class*="st-key-bc_step_now"] button, [class*="st-key-bc_step_now"] button:disabled {{
                background: {PALETTE.PRIMARY} !important; border-color: {PALETTE.PRIMARY} !important; opacity: 1; }}
            [class*="st-key-bc_step_now"] button p, [class*="st-key-bc_step_now"] button:disabled * {{
                color: {PALETTE.ON_STATE} !important; font-weight: 600; }}
            /* La estación en una columna de lectura (tablas y citas a su ancho, sin comprimir). */
            .st-key-bc_route_body {{ max-width: 820px; }}
            .st-key-bc_route_nav {{ margin-top: {SPACE.XL}px; padding-top: {SPACE.L}px; border-top: 1px solid {PALETTE.GRID}; }}
            .bc-route-patient {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; }}
            /* Hilo del concepto (visión 2027, 2026-12-09): una lámina blanca con cinco filas separadas por reglas; el
               paso a la izquierda, el destino como enlace a la derecha y la página actual marcada «Aquí». */
            .st-key-bc_thread {{ background: {PALETTE.PANEL}; border-radius: {RADIUS.LAMINA}px; padding: {SPACE.L}px {SPACE.XL}px;
                margin-top: {SPACE.L}px; }}
            [class*="st-key-bc_thread_row_"] {{ border-top: 1px solid {PALETTE.GRID}; padding: {SPACE.S6}px 0; min-height: 40px;
                flex-direction: row !important; flex-wrap: wrap; justify-content: flex-start !important; align-items: center; }}
            [class*="st-key-bc_thread_row_"] > div {{ width: auto !important; flex: 0 1 auto !important; }}
            .bc-thread-step {{ display: inline-block; min-width: 78px; {type_css('leyenda')} font-weight: 600; color: {PALETTE.NEUTRAL}; }}
            .bc-thread-here {{ color: {PALETTE.TINTA_TITULO}; font-weight: 600; }}
            .bc-arrival {{ {type_css('secundario')} color: {PALETTE.TINTA_2}; border-left: 3px solid {PALETTE.TRAZO};
                padding-left: {SPACE.M}px; }}
            .st-key-bc_biblio_focus {{ background: {PALETTE.PANEL}; border-radius: {RADIUS.LAMINA}px; padding: {SPACE.L}px {SPACE.XL}px;
                box-shadow: {RING}; margin-bottom: {SPACE.XL}px; }}
            @media (max-width: 960px) {{ .st-key-bc_stepper {{ background: none; }} }}
            /* Tarjeta de métrica: etiqueta, cifra grande (estilo `lectura` del kit) y detalle en leyenda. */
            .biocore-metric {{ font-size: 0; }}
            .biocore-metric > strong {{ display: block; {type_css('secundario')} color: {PALETTE.TINTA_2}; }}
            .biocore-metric .bc-metric-value {{ display: block; {type_css('lectura')} color: {PALETTE.TINTA_TITULO};
                margin: {SPACE.XS}px 0; }}
            .biocore-metric .bc-metric-value--texto {{ {type_css('cuerpo')} color: {PALETTE.TEXT}; }}
            .biocore-metric .bc-metric-detail {{ {type_css('leyenda')} color: {PALETTE.TINTA_2}; }}
            .biocore-metric .bc-metric-detail * {{ font-size: inherit; }}
            /* Texto solo para el lector de pantalla (p. ej. «Estás en: …» del menú). */
            .bc-sr-only {{ position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden;
                clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }}
            @media (max-width: 960px) {{ .bc-readings {{ grid-template-columns: repeat(3, minmax(0, 1fr)); gap: {SPACE.L}px; }} }}
            .st-key-{CONTENT_KEY} {{ animation: bc-fade .35s ease-out both; }}
            /* Solo opacidad: un transform en este contenedor haría que la barra fija del Inicio dejara de ser fija. */
            @keyframes bc-fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
            {_streamlit_internals_css()}
        </style>
        """,
        unsafe_allow_html=True,
    )
