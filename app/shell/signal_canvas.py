"""Lienzo de señal de Biocore (identidad v2, fase 3; docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3 y §5.4).

Dos piezas:

- `canvas_spec(...)`: función PURA. Recibe los canales y devuelve una especificación ya calculada para dibujar: por
  canal, una columna por píxel con el mínimo y el máximo de sus muestras (así un pico de una sola muestra sobrevive a la
  reducción), `None` donde todas las muestras de la columna faltan (un hueco se dibuja como hueco: nunca se interpola
  ni se une), cuántas muestras faltan, el papel de su sistema (`SYSTEMS`) con la tinta de la señal (`PALETTE.TRAZO`), la
  escala y un `aria_label` que dice lo que muestra.
- `render_signal_canvas(spec, key=...)`: monta un componente de Streamlit Components v2 que SOLO dibuja la
  especificación en SVG y devuelve el tramo que la persona arrastró (o `None`). Ninguna cifra que se muestre sale del
  JS: el JS convierte píxeles en segundos para informar el tramo y Python lo recorta y lo mide.

Escala. Con `mm_per_s` y `mm_per_unit` (el ECG: 25 mm/s y 10 mm/mV [MCM]) hay UN solo número de píxeles por milímetro
para los dos ejes, elegido para que la duración mostrada llene `width_px`; la cuadrícula de 1 y 5 mm cae en milímetros
reales, cada carril mide un número entero de cuadros de 5 mm y sus bordes caen en múltiplos de 5 mm de la señal (el
0 mV sobre una línea gruesa). Como el SVG escala con su `viewBox` igual en los dos ejes, la proporción se conserva a
cualquier ancho de pantalla. Sin las dos escalas, la cuadrícula es la del papel del sistema sin unidades, cada canal
ocupa su carril con su propio rango y la escala se declara en el rótulo (`CanvasScale.label`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.utils.design_system import FONT_NUMBERS, FONT_TEXT, PALETTE, SYSTEMS

# Papel sin unidades: la misma proporción que el papel milimetrado (5 cuadros finos por cuadro grueso).
FREE_GRID_MINOR_PX = 6.0
FREE_GRID_MAJOR_PX = 5 * FREE_GRID_MINOR_PX
FREE_LANE_PX = 4 * FREE_GRID_MAJOR_PX       # alto de cada carril sin escala (4 cuadros gruesos)
FREE_PAD_FRACTION = 0.1                     # aire arriba y abajo del rango de cada canal sin escala
MAJOR_MM = 5                                # cuadro grueso
MIN_WIDTH_PX = 120


@dataclass(frozen=True)
class CanvasChannel:
    """Un canal: sus muestras (NaN = muestra que falta), su frecuencia de muestreo, su unidad y su tiempo inicial."""

    name: str
    values: np.ndarray
    fs: float
    unit: str
    t0: float = 0.0


@dataclass(frozen=True)
class CanvasScale:
    """Escala del papel. `mm_per_s` y `mm_per_unit` juntas fijan milímetros reales; `label` la declara siempre."""

    mm_per_s: Optional[float]
    mm_per_unit: Optional[float]
    label: str


def _fmt_s(seconds: float) -> str:
    """Segundos para un rótulo: sin ceros de más (10 s, 4.5 s, 2.25 s)."""
    return f"{round(float(seconds), 3):g}"


def _channel_arrays(channel: CanvasChannel) -> np.ndarray:
    values = np.asarray(channel.values, dtype=float).reshape(-1)
    if not (channel.fs and math.isfinite(channel.fs) and channel.fs > 0):
        raise ValueError(f"El canal «{channel.name}» no declara una frecuencia de muestreo válida.")
    return values


def _envelope(values: np.ndarray, fs: float, t0: float, px_per_s: float):
    """Columnas de píxel con [mínimo, máximo] de sus muestras finitas; `None` si todas faltan.

    Nunca hay más columnas que muestras: con pocas muestras cada una es su propia columna (ninguna columna vacía se
    confunde con un hueco ni se rellena)."""
    n = values.size
    if n == 0:
        return [], []
    span_px = n / fs * px_per_s
    ncols = int(min(n, max(1, math.ceil(span_px - 1e-9))))
    edges = (np.arange(ncols + 1) * n) // ncols
    starts = edges[:-1]
    mins = np.fmin.reduceat(values, starts)       # fmin/fmax ignoran NaN salvo si TODA la columna es NaN
    maxs = np.fmax.reduceat(values, starts)
    col_t = t0 + (starts + edges[1:] - 1) / 2.0 / fs
    columns: List[Optional[List[float]]] = [
        None if math.isnan(lo) else [float(lo), float(hi)] for lo, hi in zip(mins.tolist(), maxs.tolist())
    ]
    return columns, [float(t) for t in col_t.tolist()]


def _missing_between(values: np.ndarray, fs: float, t0: float, a: float, b: float) -> int:
    """Muestras que faltan con tiempo en [a, b)."""
    i0 = max(0, math.ceil((a - t0) * fs - 1e-9))
    i1 = min(values.size, math.ceil((b - t0) * fs - 1e-9))
    if i1 <= i0:
        return 0
    return int(np.count_nonzero(np.isnan(values[i0:i1])))


def _clamp_tramo(tramo, t_start: float, t_end: float) -> Optional[List[float]]:
    """El tramo ordenado y recortado al registro; `None` si no queda nada o no son dos números finitos."""
    if tramo is None:
        return None
    try:
        a, b = tramo
    except (TypeError, ValueError):
        return None
    if isinstance(a, bool) or isinstance(b, bool):
        return None
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(a) and math.isfinite(b)):
        return None
    a, b = sorted((a, b))
    a, b = max(a, t_start), min(b, t_end)
    if b <= a:
        return None
    return [a, b]


def canvas_spec(channels: Sequence[CanvasChannel], *, system: str, scale: CanvasScale, caption: str,
                width_px: int = 1100, tramo: Optional[Tuple[float, float]] = None) -> dict:
    """Especificación del lienzo (pura, sin Streamlit). Ver el docstring del módulo."""
    if system not in SYSTEMS:
        raise ValueError(f"Sistema desconocido «{system}»: el papel sale de SYSTEMS ({', '.join(SYSTEMS)}).")
    if not channels:
        raise ValueError("El lienzo necesita al menos un canal.")
    width = float(max(MIN_WIDTH_PX, int(width_px)))
    colors_of = SYSTEMS[system]
    arrays = [_channel_arrays(ch) for ch in channels]

    t_start = min(float(ch.t0) for ch in channels)
    t_end = max(float(ch.t0) + v.size / float(ch.fs) for ch, v in zip(channels, arrays))
    duration = t_end - t_start
    if not duration > 0:
        raise ValueError("Los canales no tienen muestras: no hay duración que dibujar.")

    scaled = bool(scale.mm_per_s and scale.mm_per_unit)
    px_per_s = width / duration
    if scaled:
        px_per_mm = width / (duration * float(scale.mm_per_s))     # un solo valor para los dos ejes
        grid = {"minor_px": px_per_mm, "major_px": MAJOR_MM * px_per_mm, "units": "mm"}
    else:
        px_per_mm = None
        grid = {"minor_px": FREE_GRID_MINOR_PX, "major_px": FREE_GRID_MAJOR_PX, "units": None}

    clamped = _clamp_tramo(tramo, t_start, t_end)
    out_channels: List[Dict[str, Any]] = []
    lane_top = 0.0
    for ch, values in zip(channels, arrays):
        columns, col_t = _envelope(values, float(ch.fs), float(ch.t0), px_per_s)
        finite = values[np.isfinite(values)]
        if scaled:
            mm_per_unit = float(scale.mm_per_unit)
            if finite.size:
                lo_mm = (math.floor(float(finite.min()) * mm_per_unit / MAJOR_MM + 1e-9) - 1) * MAJOR_MM
                hi_mm = (math.ceil(float(finite.max()) * mm_per_unit / MAJOR_MM - 1e-9) + 1) * MAJOR_MM
            else:
                lo_mm, hi_mm = -MAJOR_MM, MAJOR_MM
            lane_height = (hi_mm - lo_mm) * px_per_mm
            px_per_unit = px_per_mm * mm_per_unit
            v_ref = hi_mm / mm_per_unit
        else:
            lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (-1.0, 1.0)
            span = hi - lo if hi > lo else 1.0
            if hi <= lo:
                lo, hi = lo - span / 2, hi + span / 2
            pad = FREE_PAD_FRACTION * span
            lane_height = FREE_LANE_PX
            px_per_unit = lane_height / (hi - lo + 2 * pad)
            v_ref = hi + pad
        missing = int(np.count_nonzero(np.isnan(values)))
        out_channels.append({
            "name": ch.name, "unit": ch.unit, "fs": float(ch.fs), "t0": float(ch.t0), "n": int(values.size),
            "missing": missing,
            "missing_in_tramo": (_missing_between(values, float(ch.fs), float(ch.t0), *clamped)
                                 if clamped else None),
            "columns": columns, "col_t": col_t,
            "lane_top": lane_top, "lane_height": float(lane_height),
            "px_per_unit": float(px_per_unit), "v_ref": float(v_ref), "y_ref": lane_top,
        })
        lane_top += lane_height

    names = ", ".join(c["name"] for c in out_channels)
    units = sorted({c["unit"] for c in out_channels if c["unit"]})
    tramo_text = (f"tramo de {_fmt_s(clamped[0])} s a {_fmt_s(clamped[1])} s" if clamped else "sin tramo marcado")
    gaps = []
    for c in out_channels:
        if c["missing"]:
            in_tramo = (f", {c['missing_in_tramo']} en el tramo" if c["missing_in_tramo"] is not None else "")
            gaps.append(f"{c['name']}: faltan {c['missing']} muestras{in_tramo}, dibujadas como hueco")
    aria = (f"{colors_of.name} · {caption}. Señal de {names}"
            + (f" ({', '.join(units)})" if units else "")
            + f", {_fmt_s(duration)} s. Escala: {scale.label}; {tramo_text}."
            + (" " + "; ".join(gaps) + "." if gaps else ""))

    return {
        "system": system,
        "system_name": colors_of.name,
        "title": f"{colors_of.name} · {caption}",
        "caption": caption,
        "colors": {
            "paper": colors_of.paper, "grid_major": colors_of.grid_major, "grid_minor": colors_of.grid_minor,
            "label": colors_of.text, "ink": PALETTE.TRAZO, "text_2": PALETTE.TINTA_2,
        },
        "fonts": {"text": FONT_TEXT, "numbers": FONT_NUMBERS},
        "width": width,
        "height": float(lane_top),
        "t_start": t_start, "t_end": t_end, "duration_s": duration,
        "px_per_s": px_per_s, "px_per_mm": px_per_mm,
        "grid": grid,
        "scale": {"mm_per_s": scale.mm_per_s, "mm_per_unit": scale.mm_per_unit, "label": scale.label},
        "channels": out_channels,
        "tramo": clamped,
        "aria_label": aria,
    }


# ── Componente (solo dibuja) ──────────────────────────────────────────────────────────────────────────────────────
# El JS en línea necesita saltos de línea en medio: Streamlit toma por ruta una cadena de una línea con «/» o «[».
_HTML = """<div class="bc-lienzo">
</div>"""

_CSS = """
.bc-lienzo { width: 100%; }
.bc-lienzo .bc-lienzo-titulo { margin: 0 0 2px 0; font-size: 15px; line-height: 1.35; }
.bc-lienzo .bc-lienzo-titulo b { font-weight: 700; }
.bc-lienzo .bc-lienzo-escala { margin: 0 0 6px 0; font-size: 13px; line-height: 1.35; }
.bc-lienzo svg { display: block; width: 100%; height: auto; cursor: crosshair; touch-action: pan-y; }
"""

_JS = """
const SVG_NS = 'http://www.w3.org/2000/svg';

function el(name, attrs) {
  const node = document.createElementNS(SVG_NS, name);
  for (const k in attrs) { node.setAttribute(k, String(attrs[k])); }
  return node;
}

function gridPath(step, width, height, skipEvery) {
  // Líneas verticales y horizontales cada `step` px desde el origen; `skipEvery` omite las que dibuja la gruesa.
  let d = '';
  let i = 0;
  for (; i * step <= width + 0.01; i++) {
    if (skipEvery && i % skipEvery === 0) continue;
    d += 'M' + (i * step).toFixed(2) + ' 0V' + height.toFixed(2);
  }
  for (i = 0; i * step <= height + 0.01; i++) {
    if (skipEvery && i % skipEvery === 0) continue;
    d += 'M0 ' + (i * step).toFixed(2) + 'H' + width.toFixed(2);
  }
  return d;
}

function tracePath(ch, spec) {
  // Envolvente mínimo-máximo por columna; una columna `null` levanta la pluma: un hueco nunca se une.
  let d = '';
  let penDown = false;
  const yOf = (v) => ch.y_ref - (v - ch.v_ref) * ch.px_per_unit;
  for (let i = 0; i < ch.columns.length; i++) {
    const c = ch.columns[i];
    if (c === null) { penDown = false; continue; }
    const x = ((ch.col_t[i] - spec.t_start) * spec.px_per_s).toFixed(2);
    const y0 = yOf(c[0]).toFixed(2);
    const y1 = yOf(c[1]).toFixed(2);
    d += (penDown ? 'L' : 'M') + x + ' ' + y0 + 'L' + x + ' ' + y1;
    penDown = true;
  }
  return d;
}

export default function(component) {
  const { data, parentElement, setStateValue } = component;
  const root = parentElement.querySelector('.bc-lienzo');
  if (!root || !data) return;
  const spec = data;
  const colors = spec.colors;
  root.textContent = '';
  root.style.fontFamily = spec.fonts.text;

  const title = document.createElement('p');
  title.className = 'bc-lienzo-titulo';
  title.style.color = colors.ink;
  const sys = document.createElement('b');
  sys.style.color = colors.label;
  sys.textContent = spec.system_name;
  title.appendChild(sys);
  title.appendChild(document.createTextNode(' · ' + spec.caption));
  root.appendChild(title);

  const scaleLine = document.createElement('p');
  scaleLine.className = 'bc-lienzo-escala';
  scaleLine.style.color = colors.text_2;
  scaleLine.textContent = spec.scale.label;
  root.appendChild(scaleLine);

  const W = spec.width;
  const H = spec.height;
  const svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': spec.aria_label,
                          preserveAspectRatio: 'xMinYMin meet' });
  const t = el('title', {});
  t.textContent = spec.aria_label;
  svg.appendChild(t);
  svg.appendChild(el('rect', { x: 0, y: 0, width: W, height: H, fill: colors.paper }));
  svg.appendChild(el('path', { d: gridPath(spec.grid.minor_px, W, H, 5), stroke: colors.grid_minor,
                               'stroke-width': 0.6, fill: 'none', 'vector-effect': 'non-scaling-stroke' }));
  svg.appendChild(el('path', { d: gridPath(spec.grid.major_px, W, H, 0), stroke: colors.grid_major,
                               'stroke-width': 1, fill: 'none', 'vector-effect': 'non-scaling-stroke' }));

  const band = el('rect', { x: 0, y: 0, width: 0, height: H, fill: colors.ink, 'fill-opacity': 0.08,
                            stroke: colors.ink, 'stroke-width': 1, 'stroke-dasharray': '4 3', visibility: 'hidden' });
  svg.appendChild(band);
  const showBand = (xa, xb) => {
    const lo = Math.max(0, Math.min(xa, xb));
    const hi = Math.min(W, Math.max(xa, xb));
    band.setAttribute('x', lo.toFixed(2));
    band.setAttribute('width', Math.max(0, hi - lo).toFixed(2));
    band.setAttribute('visibility', hi > lo ? 'visible' : 'hidden');
  };
  if (spec.tramo) {
    showBand((spec.tramo[0] - spec.t_start) * spec.px_per_s, (spec.tramo[1] - spec.t_start) * spec.px_per_s);
  }

  for (const ch of spec.channels) {
    svg.appendChild(el('path', { d: tracePath(ch, spec), stroke: colors.ink, 'stroke-width': 1.3, fill: 'none',
                                 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
    const name = el('text', { x: 6, y: ch.lane_top + 15, fill: colors.label, 'font-size': 13, 'font-weight': 700,
                              stroke: colors.paper, 'stroke-width': 3, 'paint-order': 'stroke' });
    name.textContent = ch.name;
    svg.appendChild(name);
  }
  root.appendChild(svg);

  // Arrastre: solo informa el tramo en segundos; Python lo recorta, lo ordena y lo mide.
  let startX = null;
  const toX = (ev) => {
    const r = svg.getBoundingClientRect();
    return r.width > 0 ? (ev.clientX - r.left) * W / r.width : 0;
  };
  svg.addEventListener('pointerdown', (ev) => {
    startX = toX(ev);
    try { svg.setPointerCapture(ev.pointerId); } catch (e) {}
  });
  svg.addEventListener('pointermove', (ev) => {
    if (startX === null) return;
    showBand(startX, toX(ev));
  });
  const finish = (ev) => {
    if (startX === null) return;
    const endX = toX(ev);
    const a = startX;
    startX = null;
    if (Math.abs(endX - a) < 4) return;
    setStateValue('tramo', [spec.t_start + a / spec.px_per_s, spec.t_start + endX / spec.px_per_s]);
  };
  svg.addEventListener('pointerup', finish);
  svg.addEventListener('pointercancel', () => { startX = null; });

  return () => { root.textContent = ''; };
}
"""


def _define_component():
    import streamlit as st

    return st.components.v2.component("biocore_lienzo_senal", html=_HTML, css=_CSS, js=_JS)


_COMPONENT = _define_component()          # una sola definición por proceso


def render_signal_canvas(spec: dict, *, key: str) -> Optional[Tuple[float, float]]:
    """Dibuja el lienzo y devuelve el tramo arrastrado (ordenado y recortado al registro) o `None`."""
    result = _COMPONENT(data=spec, key=key, default={"tramo": None}, on_tramo_change=lambda: None)
    raw = getattr(result, "tramo", None)
    clamped = _clamp_tramo(raw, float(spec["t_start"]), float(spec["t_end"]))
    return (clamped[0], clamped[1]) if clamped else None
