"""Lienzo de señal de Biocore (identidad v2, fase 3; docs/evolution/11_IDENTIDAD_V2.md §3.2 reglas 3 y 4, y §5.4).

Dos piezas:

- `canvas_spec(...)`: función PURA. Recibe los canales y devuelve una especificación ya calculada para dibujar: por
  canal, una columna por píxel con el mínimo y el máximo de sus muestras (así un pico de una sola muestra sobrevive a la
  reducción), `None` donde todas las muestras de la columna faltan (un hueco se dibuja como hueco: nunca se interpola
  ni se une), cuántas muestras faltan, el papel de su sistema (`SYSTEMS`) o, sin sistema, el papel neutro (regla 4:
  Integración/HRV), con la tinta de la señal (`PALETTE.TRAZO`), la escala y un `aria_label` que dice lo que muestra. Un canal sin muestreo
  uniforme (la serie RR) da el tiempo de cada valor (`CanvasChannel.times`): cada uno se ubica en el suyo.
- `render_signal_canvas(spec, key=...)`: monta un componente de Streamlit Components v2 que SOLO dibuja la
  especificación en SVG y devuelve el tramo que la persona acaba de arrastrar (o `None`), redondeado a la muestra. Ninguna cifra
  que se muestre sale del JS: el JS convierte píxeles en segundos para informar el tramo y Python lo recorta y lo mide.

Escala. Con `mm_per_s` y `mm_per_unit` (el ECG: 25 mm/s y 10 mm/mV [MCM]) hay UN solo número de píxeles por milímetro
para los dos ejes: el que hace que la duración llene el ancho, pero nunca menos de `MIN_PX_PER_MM`. Si el papel queda
más ancho que su contenedor, se desplaza de lado DENTRO de su propio marco (la página no). La cuadrícula de 1 y 5 mm
cae en milímetros reales, cada carril mide un número entero de cuadros de 5 mm y sus bordes caen en múltiplos de 5 mm
de la señal (el 0 mV sobre una línea gruesa). Sin las dos escalas, la cuadrícula es la del papel sin unidades, cada
canal dibuja su señal en `MIN_CHANNEL_HEIGHT_PX` (no se encoge con el ancho: el ancho solo estira el tiempo) con su
propio rango, y la escala se declara en el rótulo (`CanvasScale.label`). Como sin escala el papel no permite leer la
amplitud, cada canal lleva escrito el rango de sus muestras con su unidad (`range`, cálculo directo: el mínimo y el
máximo), y «sin dato» si todas faltan. Esos rótulos van en una cabecera (el nombre y el máximo) y un pie (el mínimo)
reservados dentro del carril, sin datos debajo (`header_px`, `footer_px`; la señal entre `data_top` y
`data_top + data_height`), y el JS los dibuja debajo del trazo y los mantiene en el borde izquierdo visible cuando el
papel se desliza: ningún rótulo tapa la señal.

El JS dibuja en píxeles CSS (el `viewBox` mide lo mismo que el SVG en pantalla): con el ancho real del contenedor
reescala lo que calculó Python (uniforme en los dos ejes con escala; solo el tiempo sin escala). Así los rótulos van en
px CSS (`LABEL_FONT_PX`) y se leen a cualquier ancho.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.utils.design_system import FONT_NUMBERS, FONT_TEXT, PALETTE, SYSTEMS, TYPE, type_css

# Papel sin unidades: la misma proporción que el papel milimetrado (5 cuadros finos por cuadro grueso).
FREE_GRID_MINOR_PX = 6.0
FREE_GRID_MAJOR_PX = 5 * FREE_GRID_MINOR_PX
# Alto de cada canal sin escala, en px CSS (4 cuadros gruesos): mínimo para leer la forma de la onda, y no depende del
# ancho (a 390 px el canal mide lo mismo que a 1440 px; solo se comprime el tiempo).
MIN_CHANNEL_HEIGHT_PX = 4 * FREE_GRID_MAJOR_PX
FREE_PAD_FRACTION = 0.1                     # aire arriba y abajo del rango de cada canal sin escala
MAJOR_MM = 5                                # cuadro grueso
# Papel con escala (ECG): nunca menos de 3 px por milímetro. Con 3 px el cuadro de 5 mm mide 15 px y se distingue
# claramente del de 1 mm; por debajo, la cuadrícula fina se vuelve una mancha y la escala deja de leerse. Una tira de
# 10 s a 25 mm/s pide entonces 750 px: en un celular se desplaza dentro del lienzo.
MIN_PX_PER_MM = 3.0
MIN_WIDTH_PX = 120                          # ancho mínimo del papel sin escala
# Tope del ancho que pide `min_px_per_s`: el ancho del contenido a 1440 px (≈ 970 px). En escritorio el papel sin escala
# nunca se desliza; a lo angosto, sí.
MAX_MIN_WIDTH_PX = 960
TIMED_STEP_S = 0.01                         # rejilla del arrastre en un canal con tiempos explícitos (paso del control)
LABEL_FONT_PX = TYPE["leyenda"].size_px      # nombre de cada canal dentro del papel, en px CSS (estilo «leyenda»)
# Revisión de la rama (I2): en un canal sin escala los rótulos tienen su propia banda, reservada dentro del carril y sin
# ningún dato debajo. Antes iban sobre la señal con un fondo de papel opaco que tapaba el inicio de la onda (hasta la
# mitad del ancho a 390 px). Cabecera: el nombre y el máximo (dos líneas); pie: el mínimo (una línea). En px CSS.
LABEL_HEADER_PX = 2 * LABEL_FONT_PX + 10
LABEL_FOOTER_PX = LABEL_FONT_PX + 8


@dataclass(frozen=True)
class CanvasChannel:
    """Un canal: sus muestras (NaN = muestra que falta), su frecuencia de muestreo, su unidad y su tiempo inicial.
    `marks`: instantes (s) que se marcan con una raya corta sobre la señal, sin números (los que caen fuera del registro
    no se dibujan). `hline`: una referencia horizontal punteada, (valor en la unidad del canal, rótulo).

    `times`: para una serie SIN muestreo uniforme, el instante (s) de cada valor, en orden y desde `t0`. Cada valor se
    dibuja en su tiempo y `fs` no se usa (va en `None`). Entre dos valores solo va la línea que los une: no se crea
    ningún punto. `end` es el final del registro (nunca antes del último tiempo; sin él, el último tiempo). Un canal con
    tiempos no admite `marks`."""

    name: str
    values: np.ndarray
    fs: Optional[float]
    unit: str
    t0: float = 0.0
    marks: Tuple[float, ...] = ()
    hline: Optional[Tuple[float, str]] = None
    times: Optional[np.ndarray] = None
    end: Optional[float] = None


@dataclass(frozen=True)
class CanvasScale:
    """Escala del papel. `mm_per_s` y `mm_per_unit` juntas fijan milímetros reales; `label` la declara siempre."""

    mm_per_s: Optional[float]
    mm_per_unit: Optional[float]
    label: str


def _fmt_s(seconds: float) -> str:
    """Segundos para un rótulo: sin ceros de más (10 s, 4.5 s, 2.25 s)."""
    return f"{round(float(seconds), 3):g}"


def _fmt_value(value: float) -> str:
    """Una amplitud para un rótulo: 3 cifras significativas, sin notación científica."""
    if value == 0:
        return "0"
    return np.format_float_positional(float(value), precision=3, unique=False, fractional=False, trim="-")


def _drawn_range(finite: np.ndarray, unit: str) -> Dict[str, Any]:
    """Lo que un canal sin escala dice de su amplitud: el mínimo y el máximo de sus muestras, con su unidad."""
    if not finite.size:
        return {"text": "sin dato"}
    lo, hi = float(finite.min()), float(finite.max())
    suffix = f" {unit}" if unit else ""
    return {"min": lo, "max": hi, "min_label": f"mín {_fmt_value(lo)}{suffix}",
            "max_label": f"máx {_fmt_value(hi)}{suffix}", "zero": lo < 0.0 < hi}


def faltan_muestras(n: int) -> str:
    """«falta 1 muestra» o «faltan N muestras»."""
    return "falta 1 muestra" if n == 1 else f"faltan {n} muestras"


def _channel_arrays(channel: CanvasChannel) -> np.ndarray:
    values = np.asarray(channel.values, dtype=float).reshape(-1)
    if channel.times is None and not (channel.fs and math.isfinite(channel.fs) and channel.fs > 0):
        raise ValueError(f"El canal «{channel.name}» no declara una frecuencia de muestreo válida.")
    # Un infinito no se puede dibujar (ni viaja en JSON): se dibuja como hueco, igual que una muestra que falta.
    return np.where(np.isinf(values), np.nan, values)


def _channel_times(channel: CanvasChannel, n: int) -> Optional[np.ndarray]:
    """Los tiempos explícitos del canal, comprobados: uno por valor, finitos, en orden, desde `t0` y hasta `end`."""
    if channel.times is None:
        return None
    times = np.asarray(channel.times, dtype=float).reshape(-1)
    if (times.size != n or not np.isfinite(times).all() or np.any(np.diff(times) < 0)
            or (n and times[0] < channel.t0) or (n and channel.end is not None and not channel.end >= times[-1])
            or channel.marks):
        raise ValueError(f"El canal «{channel.name}» necesita un tiempo finito y en orden por valor, entre su inicio y "
                         "su final, y no admite marcas.")
    return times


def _channel_end(channel: CanvasChannel, values: np.ndarray, times: Optional[np.ndarray]) -> float:
    if times is None:
        return float(channel.t0) + values.size / float(channel.fs)
    if channel.end is not None:
        return float(channel.end)
    return float(times[-1]) if times.size else float(channel.t0)


def _columns(values: np.ndarray, starts: np.ndarray):
    """[mínimo, máximo] de cada columna que empieza en `starts` (`None` si todas sus muestras faltan) y los índices de
    las columnas parciales."""
    mins = np.fmin.reduceat(values, starts)       # fmin/fmax ignoran NaN salvo si TODA la columna es NaN
    maxs = np.fmax.reduceat(values, starts)
    nan_count = np.add.reduceat(np.isnan(values).astype(np.int64), starts)
    sizes = np.diff(np.append(starts, values.size))
    partial = [int(i) for i in np.flatnonzero((nan_count > 0) & (nan_count < sizes))]
    columns: List[Optional[List[float]]] = [
        None if math.isnan(lo) else [float(lo), float(hi)] for lo, hi in zip(mins.tolist(), maxs.tolist())
    ]
    return columns, partial


def _timed_envelope(values: np.ndarray, times: np.ndarray, t0: float, t_end: float, px_per_s: float):
    """Como `_envelope`, para valores con su propio tiempo: cada columna de píxel reúne los puntos que caen en ella.
    Una columna sin puntos no se emite (ahí no falta nada: la serie no tiene muestreo uniforme)."""
    if values.size == 0:
        return [], [], []
    ncols = max(1, math.ceil((t_end - t0) * px_per_s - 1e-9))
    column = np.clip(np.floor((times - t0) * px_per_s).astype(np.int64), 0, ncols - 1)
    starts = np.flatnonzero(np.diff(column, prepend=column[0] - 1))
    ends = np.append(starts[1:], values.size)
    columns, partial = _columns(values, starts)
    return columns, [float(t) for t in ((times[starts] + times[ends - 1]) / 2.0).tolist()], partial


def _envelope(values: np.ndarray, fs: float, t0: float, px_per_s: float):
    """Columnas de píxel con [mínimo, máximo] de sus muestras finitas; `None` si todas faltan. Devuelve también los
    índices de las columnas PARCIALES (con alguna muestra que falta, no todas): se dibujan solas, sin unirse a la
    anterior ni a la siguiente, para que un hueco más corto que una columna tampoco quede cruzado por la línea.

    Nunca hay más columnas que muestras: con pocas muestras cada una es su propia columna (ninguna columna vacía se
    confunde con un hueco ni se rellena)."""
    n = values.size
    if n == 0:
        return [], [], []
    span_px = n / fs * px_per_s
    ncols = int(min(n, max(1, math.ceil(span_px - 1e-9))))
    edges = (np.arange(ncols + 1) * n) // ncols
    starts = edges[:-1]
    col_t = t0 + (starts + edges[1:] - 1) / 2.0 / fs
    columns, partial = _columns(values, starts)
    return columns, [float(t) for t in col_t.tolist()], partial


def _marks(values: np.ndarray, fs: float, t0: float, marks: Sequence[float]) -> List[List[Optional[float]]]:
    """[instante, valor de su muestra] de cada marca dentro del registro; el valor es `None` si esa muestra falta."""
    out: List[List[Optional[float]]] = []
    for t in marks:
        i = int(round((float(t) - t0) * fs))
        if 0 <= i < values.size:
            v = float(values[i])
            out.append([float(t), v if math.isfinite(v) else None])
    return out


def _sample_range(n: int, fs: float, t0: float, a: float, b: float) -> Tuple[int, int]:
    """Índices [i0, i1) de las muestras (de `n`) con tiempo en [a, b); vacío si no hay ninguna."""
    i0 = min(n, max(0, math.ceil((a - t0) * fs - 1e-9)))
    i1 = min(n, math.ceil((b - t0) * fs - 1e-9))
    return i0, max(i0, i1)


def _missing_between(values: np.ndarray, fs: float, t0: float, a: float, b: float) -> int:
    """Muestras que faltan con tiempo en [a, b)."""
    i0, i1 = _sample_range(values.size, fs, t0, a, b)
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


def _paper(system: Optional[str]) -> Tuple[Optional[str], Dict[str, str]]:
    """Nombre y colores del papel: el de su sistema o, sin sistema, el neutro (regla 4: tinta neutra)."""
    if system is None:
        # La línea gruesa a 3:1 sobre el blanco, como la de 5 mm de cada sistema (identidad v2, §8.2).
        return None, {"paper": PALETTE.BACKGROUND, "grid_major": PALETTE.BORDE, "grid_minor": PALETTE.GRID,
                      "label": PALETTE.TEXT, "ink": PALETTE.TRAZO, "text_2": PALETTE.TINTA_2}
    if system not in SYSTEMS:
        raise ValueError(f"Sistema desconocido «{system}»: el papel sale de SYSTEMS ({', '.join(SYSTEMS)}) "
                         "o es neutro (None).")
    s = SYSTEMS[system]
    return s.name, {"paper": s.paper, "grid_major": s.grid_major, "grid_minor": s.grid_minor, "label": s.text,
                    "ink": PALETTE.TRAZO, "text_2": PALETTE.TINTA_2}


def duration_text(seconds: float) -> str:
    """Una duración para leerla de un vistazo en un aviso: hasta 2 min, en segundos con un decimal como mucho («10 s»,
    «7.5 s»); desde 2 min, en minutos con un decimal como mucho («4 min» para 239.13 s, «3.5 min»). No es una medida:
    las cifras exactas están en el control del tramo y en sus lecturas."""
    seconds = float(seconds)
    if seconds < 120:
        return f"{round(seconds, 1):g} s"
    return f"{round(seconds / 60.0, 1):g} min"


def scroll_hint(duration_s: float, what: Optional[str] = None) -> str:
    """Lo que dice el lienzo cuando no cabe a lo ancho y se desliza dentro de su marco (el JS lo muestra solo entonces):
    cuánto tiempo hay en el papel, para que nadie crea que lo que se ve es todo."""
    return (f"El papel es más ancho que la pantalla: deslízalo de lado para ver "
            f"{what or f'los {duration_text(duration_s)}'} completos.")


def canvas_spec(channels: Sequence[CanvasChannel], *, system: Optional[str], scale: CanvasScale, caption: str,
                width_px: int = 1100, tramo: Optional[Tuple[float, float]] = None,
                min_px_per_s: Optional[float] = None) -> dict:
    """Especificación del lienzo (pura, sin Streamlit). Ver el docstring del módulo. `system=None` = papel neutro.

    `min_px_per_s` (identidad v2, fase 3, tarea 7): en un papel sin escala, el mínimo de píxeles por segundo. Una señal
    larga y densa (30 s de EEG, 5 min de respiración) a 390 px se volvía una mancha: con el mínimo el papel conserva su
    ancho y se desliza dentro de su marco, como el del ECG, y lo dice (`scroll_hint`). No quita ni promedia muestras:
    cada columna sigue con el mínimo y el máximo de las suyas. El ancho que pide nunca pasa de `MAX_MIN_WIDTH_PX`."""
    system_name, colors = _paper(system)
    if not channels:
        raise ValueError("El lienzo necesita al menos un canal.")
    requested = float(max(MIN_WIDTH_PX, int(width_px)))
    arrays = [_channel_arrays(ch) for ch in channels]

    stamps = [_channel_times(ch, v.size) for ch, v in zip(channels, arrays)]
    t_start = min(float(ch.t0) for ch in channels)
    t_end = max(_channel_end(ch, v, t) for ch, v, t in zip(channels, arrays, stamps))
    duration = t_end - t_start
    if not duration > 0:
        raise ValueError("Los canales no tienen muestras: no hay duración que dibujar.")

    scaled = bool(scale.mm_per_s and scale.mm_per_unit)
    if scaled:
        width_mm = duration * float(scale.mm_per_s)
        px_per_mm = max(requested / width_mm, MIN_PX_PER_MM)   # un solo valor para los dos ejes, con su mínimo
        width = width_mm * px_per_mm
        min_width = width_mm * MIN_PX_PER_MM
        grid = {"minor_px": px_per_mm, "major_px": MAJOR_MM * px_per_mm, "units": "mm"}
    else:
        px_per_mm = None
        min_width = float(MIN_WIDTH_PX)
        if min_px_per_s is not None and math.isfinite(min_px_per_s) and min_px_per_s > 0:
            min_width = max(min_width, min(duration * float(min_px_per_s), float(MAX_MIN_WIDTH_PX)))
        width = max(requested, min_width)
        grid = {"minor_px": FREE_GRID_MINOR_PX, "major_px": FREE_GRID_MAJOR_PX, "units": None}
    px_per_s = width / duration

    clamped = _clamp_tramo(tramo, t_start, t_end)
    out_channels: List[Dict[str, Any]] = []
    lane_top = 0.0
    for ch, values, times in zip(channels, arrays, stamps):
        if times is None:
            columns, col_t, partial = _envelope(values, float(ch.fs), float(ch.t0), px_per_s)
        else:
            columns, col_t, partial = _timed_envelope(values, times, float(ch.t0), t_end, px_per_s)
        missing_in_tramo = None
        if clamped and times is None:
            missing_in_tramo = _missing_between(values, float(ch.fs), float(ch.t0), *clamped)
        elif clamped:
            inside = (times >= clamped[0] - 1e-9) & (times < clamped[1] - 1e-9)
            missing_in_tramo = int(np.count_nonzero(np.isnan(values[inside])))
        finite = values[np.isfinite(values)]
        hline = ({"value": float(ch.hline[0]), "label": ch.hline[1]}
                 if ch.hline is not None and math.isfinite(ch.hline[0]) else None)
        # El carril incluye la referencia; el rango que se escribe (`range`) sigue siendo el de las muestras.
        in_lane = np.append(finite, hline["value"]) if hline else finite
        if scaled:
            mm_per_unit = float(scale.mm_per_unit)
            if in_lane.size:
                lo_mm = (math.floor(float(in_lane.min()) * mm_per_unit / MAJOR_MM + 1e-9) - 1) * MAJOR_MM
                hi_mm = (math.ceil(float(in_lane.max()) * mm_per_unit / MAJOR_MM - 1e-9) + 1) * MAJOR_MM
            else:
                lo_mm, hi_mm = -MAJOR_MM, MAJOR_MM
            lane_height = (hi_mm - lo_mm) * px_per_mm
            header, footer, data_height = 0.0, 0.0, lane_height
            px_per_unit = px_per_mm * mm_per_unit
            v_ref = hi_mm / mm_per_unit
        else:
            lo, hi = (float(in_lane.min()), float(in_lane.max())) if in_lane.size else (-1.0, 1.0)
            span = hi - lo if hi > lo else 1.0
            if hi <= lo:
                lo, hi = lo - span / 2, hi + span / 2
            pad = FREE_PAD_FRACTION * span
            header, footer, data_height = float(LABEL_HEADER_PX), float(LABEL_FOOTER_PX), float(MIN_CHANNEL_HEIGHT_PX)
            lane_height = header + data_height + footer
            px_per_unit = data_height / (hi - lo + 2 * pad)
            v_ref = hi + pad
        missing = int(np.count_nonzero(np.isnan(values)))
        out_channels.append({
            "name": ch.name, "unit": ch.unit, "fs": None if times is not None else float(ch.fs), "t0": float(ch.t0),
            "n": int(values.size), "missing": missing, "missing_in_tramo": missing_in_tramo,
            "columns": columns, "col_t": col_t, "partial": partial,
            "lane_top": lane_top, "lane_height": float(lane_height),
            "header_px": header, "footer_px": footer, "data_top": lane_top + header, "data_height": float(data_height),
            "px_per_unit": float(px_per_unit), "v_ref": float(v_ref), "y_ref": lane_top + header,
            "range": None if scaled else _drawn_range(finite, ch.unit),
            "marks": [] if times is not None else _marks(values, float(ch.fs), float(ch.t0), ch.marks),
            "hline": hline,
        })
        lane_top += lane_height

    names = ", ".join(c["name"] for c in out_channels)
    units = sorted({c["unit"] for c in out_channels if c["unit"]})
    tramo_text = (f"tramo de {_fmt_s(clamped[0])} s a {_fmt_s(clamped[1])} s" if clamped else "sin tramo marcado")
    gaps = []
    for c in out_channels:
        if c["missing"]:
            in_tramo = (f", {c['missing_in_tramo']} en el tramo" if c["missing_in_tramo"] is not None else "")
            gaps.append(f"{c['name']}: {faltan_muestras(c['missing'])}{in_tramo}, "
                        f"{'dibujada' if c['missing'] == 1 else 'dibujadas'} como hueco")
    ranges = []
    for c in out_channels:
        r = c["range"]
        if r is None:
            continue
        if "text" in r:
            ranges.append(f"{c['name']} {r['text']}")
        else:
            unit = f" {c['unit']}" if c["unit"] else ""
            ranges.append(f"{c['name']} de {_fmt_value(r['min'])} a {_fmt_value(r['max'])}{unit}")
    extras = []
    for c in out_channels:
        if c["marks"]:
            n = len(c["marks"])
            extras.append(f"{c['name']}: {n} {'marca' if n == 1 else 'marcas'} sobre la señal")
        if c["hline"]:
            unit = f" {c['unit']}" if c["unit"] else ""
            extras.append(f"{c['name']}: línea punteada de referencia en {_fmt_value(c['hline']['value'])}{unit}, "
                          f"{c['hline']['label']}")
    title = f"{system_name} · {caption}" if system_name else caption
    aria = (f"{title}. Señal de {names}"
            + (f" ({', '.join(units)})" if units else "")
            + f", {_fmt_s(duration)} s. Escala: {scale.label}; {tramo_text}."
            + (" Rango dibujado: " + "; ".join(ranges) + "." if ranges else "")
            + (" " + "; ".join(extras) + "." if extras else "")
            + (" " + "; ".join(gaps) + "." if gaps else ""))

    return {
        "system": system,
        "system_name": system_name,
        "title": title,
        "caption": caption,
        "colors": colors,
        "fonts": {"text": FONT_TEXT, "numbers": FONT_NUMBERS},
        "label_font_px": LABEL_FONT_PX,
        # «uniforme»: el JS reescala los dos ejes por igual (milímetros reales); «tiempo»: solo el eje del tiempo.
        "fit": "uniforme" if scaled else "tiempo",
        "width": width,
        "requested_width": requested,
        "min_width_px": min_width,
        "scrolls": bool(width > requested + 1e-9),
        "scroll_hint": scroll_hint(duration),
        "height": float(lane_top),
        "t_start": t_start, "t_end": t_end, "duration_s": duration,
        "px_per_s": px_per_s, "px_per_mm": px_per_mm,
        "min_px_per_mm": MIN_PX_PER_MM if scaled else None,
        "grid": grid,
        "scale": {"mm_per_s": scale.mm_per_s, "mm_per_unit": scale.mm_per_unit, "label": scale.label},
        "channels": out_channels,
        "tramo": clamped,
        "aria_label": aria,
        # El marco que se desliza recibe el foco (M3): con el teclado, las flechas lo deslizan de lado.
        "frame_label": (f"Papel de la señal: {title}. Si es más ancho que la pantalla, con el foco en él las flechas "
                        "lo deslizan de lado."),
    }


# ── Componente (solo dibuja) ──────────────────────────────────────────────────────────────────────────────────────
# El JS en línea necesita saltos de línea en medio: Streamlit toma por ruta una cadena de una línea con «/» o «[».
_HTML = """<div class="bc-lienzo">
</div>"""

# Letra del kit (`type_css`), en px CSS: el título en «cuerpo-lamina» con el sistema en negrita, la escala en «leyenda».
_CSS = (
    ".bc-lienzo { width: 100%; max-width: 100%; min-width: 0; }\n"
    f".bc-lienzo .bc-lienzo-titulo {{ margin: 0 0 2px 0; {type_css('cuerpo-lamina')} }}\n"
    ".bc-lienzo .bc-lienzo-titulo b { font-weight: 700; }\n"
    f".bc-lienzo .bc-lienzo-escala {{ margin: 0 0 6px 0; {type_css('leyenda')} }}\n"
    f".bc-lienzo .bc-lienzo-desliza {{ margin: 0 0 6px 0; {type_css('leyenda')} }}\n"
    ".bc-lienzo .bc-lienzo-marco { width: 100%; max-width: 100%; overflow-x: auto; overflow-y: hidden; }\n"
    f".bc-lienzo .bc-lienzo-marco:focus-visible {{ outline: 2px solid {PALETTE.TEXT}; outline-offset: 2px; }}\n"
    ".bc-lienzo svg { display: block; cursor: crosshair; touch-action: pan-x pan-y; }\n"
)

_JS = """
const SVG_NS = 'http://www.w3.org/2000/svg';

function el(name, attrs) {
  const node = document.createElementNS(SVG_NS, name);
  for (const k in attrs) { node.setAttribute(k, String(attrs[k])); }
  return node;
}

function gridPath(step, width, height, skipEvery) {
  // Líneas cada `step` px desde el origen; `skipEvery` omite las que dibuja la gruesa.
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

function tracePath(ch, spec, kx, ky) {
  // Envolvente mínimo-máximo por columna; una columna `null` levanta la pluma y una parcial (alguna muestra falta) se
  // dibuja sola: un hueco nunca se une, ni el más corto que una columna.
  let d = '';
  let penDown = false;
  const partial = new Set(ch.partial || []);
  const yOf = (v) => (ch.y_ref - (v - ch.v_ref) * ch.px_per_unit) * ky;
  for (let i = 0; i < ch.columns.length; i++) {
    const c = ch.columns[i];
    if (c === null) { penDown = false; continue; }
    const x = ((ch.col_t[i] - spec.t_start) * spec.px_per_s * kx).toFixed(2);
    const isPartial = partial.has(i);
    d += ((penDown && !isPartial) ? 'L' : 'M') + x + ' ' + yOf(c[0]).toFixed(2) + 'L' + x + ' ' + yOf(c[1]).toFixed(2);
    penDown = !isPartial;
  }
  return d;
}

function drawRange(g, ch, spec, ky, colors) {
  // Canal sin escala: el máximo en la cabecera (bajo el nombre) y el mínimo en el pie, ya escritos por Python, en bandas
  // sin datos; la marca del 0, a su altura, solo si cabe dentro de la señal. Todo va en el grupo de rótulos, que se
  // dibuja DEBAJO del trazo: ningún rótulo tapa la señal.
  const r = ch.range;
  if (!r) return;
  const fontPx = spec.label_font_px;
  const top = ch.lane_top * ky;
  const label = (x, y, text) => {
    const node = el('text', { x: x, y: y, fill: colors.label, 'font-size': fontPx });
    node.textContent = text;
    g.appendChild(node);
    // Un fondo de papel detrás: una línea de la cuadrícula a media altura se leería como tachado.
    const box = node.getBBox();
    g.insertBefore(el('rect', { x: box.x - 2, y: box.y, width: box.width + 4, height: box.height,
                                fill: colors.paper }), node);
  };
  const maxY = top + 2 * fontPx + 6;
  if (r.text) { label(6, maxY, r.text); return; }
  label(6, maxY, r.max_label);
  label(6, (ch.lane_top + ch.lane_height) * ky - 5, r.min_label);
  const dataTop = ch.data_top * ky;
  const dataBottom = (ch.data_top + ch.data_height) * ky;
  const zeroY = (ch.y_ref + ch.v_ref * ch.px_per_unit) * ky;
  if (r.zero && zeroY - fontPx / 2 >= dataTop && zeroY + fontPx / 2 <= dataBottom) {
    g.appendChild(el('path', { d: 'M0 ' + zeroY.toFixed(2) + 'H6', stroke: colors.label, 'stroke-width': 1.5,
                               fill: 'none' }));
    label(9, zeroY + fontPx / 3, '0');
  }
}

function referenceY(ch, ky) {
  return (ch.y_ref - (ch.hline.value - ch.v_ref) * ch.px_per_unit) * ky;
}

function drawReference(svg, ch, W, ky, colors) {
  // La referencia horizontal punteada del canal, debajo de la señal.
  if (!ch.hline) return;
  svg.appendChild(el('path', { d: 'M0 ' + referenceY(ch, ky).toFixed(2) + 'H' + W.toFixed(2), stroke: colors.label,
                               'stroke-width': 1.2, 'stroke-dasharray': '6 4', fill: 'none' }));
}

function drawMarks(svg, ch, spec, kx, ky, colors) {
  // Rayas cortas sin números, centradas en la señal (al pie del canal si esa muestra falta).
  let d = '';
  for (const m of ch.marks || []) {
    const x = ((m[0] - spec.t_start) * spec.px_per_s * kx).toFixed(2);
    const y = m[1] === null ? (ch.data_top + ch.data_height) * ky - 8
                            : (ch.y_ref - (m[1] - ch.v_ref) * ch.px_per_unit) * ky;
    d += 'M' + x + ' ' + (y - 7).toFixed(2) + 'V' + (y + 7).toFixed(2);
  }
  if (d) svg.appendChild(el('path', { d: d, stroke: colors.label, 'stroke-width': 2, fill: 'none' }));
}

function factors(spec, avail) {
  // Reescala lo que calculó Python al ancho real: uniforme con milímetros reales (con su mínimo de px/mm), solo el
  // tiempo sin escala (cada canal conserva su alto en px CSS).
  if (spec.fit === 'uniforme') {
    const ppm = Math.max(avail / (spec.duration_s * spec.scale.mm_per_s), spec.min_px_per_mm);
    const k = ppm / spec.px_per_mm;
    return { kx: k, ky: k, kg: k };
  }
  return { kx: Math.max(avail, spec.min_width_px) / spec.width, ky: 1, kg: 1 };
}

export default function(component) {
  const { data, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector('.bc-lienzo');
  if (!root || !data) return;
  // Streamlit 1.69 solo llama a la limpieza al desmontar: cada repetición dejaba un ResizeObserver sobre un marco que
  // ya no estaba. La limpieza vive en la raíz y se llama al empezar cada ejecución.
  if (typeof root.__bcLimpiar === 'function') root.__bcLimpiar();
  const spec = data;
  const colors = spec.colors;
  root.textContent = '';
  root.style.fontFamily = spec.fonts.text;

  const title = document.createElement('p');
  title.className = 'bc-lienzo-titulo';
  title.style.color = colors.ink;
  if (spec.system_name) {
    const sys = document.createElement('b');
    sys.style.color = colors.label;
    sys.textContent = spec.system_name;
    title.appendChild(sys);
    title.appendChild(document.createTextNode(' · ' + spec.caption));
  } else {
    title.textContent = spec.caption;
  }
  root.appendChild(title);

  const scaleLine = document.createElement('p');
  scaleLine.className = 'bc-lienzo-escala';
  scaleLine.style.color = colors.text_2;
  scaleLine.textContent = spec.scale.label;
  root.appendChild(scaleLine);

  // El aviso de que el papel se desliza (texto de Python): solo cuando no cabe en su marco.
  const hint = document.createElement('p');
  hint.className = 'bc-lienzo-desliza';
  hint.style.color = colors.text_2;
  hint.textContent = spec.scroll_hint || '';
  hint.hidden = true;
  root.appendChild(hint);

  const frame = document.createElement('div');
  frame.className = 'bc-lienzo-marco';
  // Se alcanza con el teclado: con el foco, las flechas deslizan el papel (la página no se desliza de lado).
  frame.setAttribute('tabindex', '0');
  frame.setAttribute('role', 'region');
  frame.setAttribute('aria-label', spec.frame_label || spec.title);
  root.appendChild(frame);

  // Los rótulos siguen al papel: su grupo se traslada lo mismo que el marco se desliza, así quedan en el borde visible.
  let labelsNow = null;
  const stick = () => {
    if (labelsNow) labelsNow.setAttribute('transform', 'translate(' + frame.scrollLeft.toFixed(2) + ' 0)');
  };
  frame.addEventListener('scroll', stick, { passive: true });

  let drawnFor = -1;
  const draw = () => {
    const avail = Math.floor(frame.clientWidth || root.clientWidth || spec.width);
    if (avail === drawnFor) return;
    drawnFor = avail;
    const f = factors(spec, avail);
    const W = spec.width * f.kx;
    const H = spec.height * f.ky;
    hint.hidden = !(spec.scroll_hint && W > avail + 1);
    frame.textContent = '';
    const svg = el('svg', { width: W.toFixed(2), height: H.toFixed(2), viewBox: '0 0 ' + W.toFixed(2) + ' ' + H.toFixed(2),
                            role: 'img', 'aria-label': spec.aria_label });
    const t = el('title', {});
    t.textContent = spec.aria_label;
    svg.appendChild(t);
    svg.appendChild(el('rect', { x: 0, y: 0, width: W, height: H, fill: colors.paper }));
    svg.appendChild(el('path', { d: gridPath(spec.grid.minor_px * f.kg, W, H, 5), stroke: colors.grid_minor,
                                 'stroke-width': 0.75, fill: 'none' }));
    svg.appendChild(el('path', { d: gridPath(spec.grid.major_px * f.kg, W, H, 0), stroke: colors.grid_major,
                                 'stroke-width': 1, fill: 'none' }));
    // Los rótulos van debajo del trazo (sobre la cuadrícula): nunca tapan la señal.
    const labels = el('g', {});
    svg.appendChild(labels);
    labelsNow = labels;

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
    const pxPerS = spec.px_per_s * f.kx;
    const restoreBand = () => {
      // La banda vuelve al tramo de la especificación (o se oculta si no hay).
      if (spec.tramo) {
        showBand((spec.tramo[0] - spec.t_start) * pxPerS, (spec.tramo[1] - spec.t_start) * pxPerS);
      } else {
        band.setAttribute('visibility', 'hidden');
      }
    };
    restoreBand();

    const fontPx = spec.label_font_px;
    for (const ch of spec.channels) {
      drawReference(svg, ch, W, f.ky, colors);
      svg.appendChild(el('path', { d: tracePath(ch, spec, f.kx, f.ky), stroke: colors.ink, 'stroke-width': 1.3,
                                   fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
      drawMarks(svg, ch, spec, f.kx, f.ky, colors);
      const name = el('text', { x: 6, y: ch.lane_top * f.ky + fontPx + 2, fill: colors.label, 'font-size': fontPx,
                                'font-weight': 700, stroke: colors.paper, 'stroke-width': 3, 'paint-order': 'stroke' });
      name.textContent = ch.name;
      if (ch.hline) {
        // El rótulo de la referencia va en la cabecera del canal: sobre la línea tapaba la señal en el celular.
        const ref = el('tspan', { 'font-weight': 400 });
        ref.textContent = ' · línea punteada: ' + ch.hline.label;
        name.appendChild(ref);
      }
      labels.appendChild(name);
    }
    frame.appendChild(svg);
    // Con el SVG ya en la página, cada rótulo de rango puede medirse para taparle la cuadrícula.
    for (const ch of spec.channels) drawRange(labels, ch, spec, f.ky, colors);
    stick();

    // Arrastre: solo informa el tramo en segundos; Python lo recorta, lo redondea a la muestra y lo mide.
    let startX = null;
    const toX = (ev) => Math.max(0, Math.min(W, ev.clientX - svg.getBoundingClientRect().left));
    svg.addEventListener('pointerdown', (ev) => {
      if (ev.pointerType !== 'mouse' && ev.pointerType !== 'pen') return;   // con el dedo, desplazar el papel
      startX = toX(ev);
      try { svg.setPointerCapture(ev.pointerId); } catch (e) {}
    });
    svg.addEventListener('pointermove', (ev) => {
      if (startX === null) return;
      showBand(startX, toX(ev));
    });
    svg.addEventListener('pointerup', (ev) => {
      if (startX === null) return;
      const a = startX;
      const b = toX(ev);
      startX = null;
      if (Math.abs(b - a) < 4) { restoreBand(); return; }
      // Un arrastre es un evento: llega a Python una sola vez (repetir el mismo tramo vuelve a contar).
      setTriggerValue('tramo', [spec.t_start + a / pxPerS, spec.t_start + b / pxPerS]);
    });
    svg.addEventListener('pointercancel', () => { startX = null; restoreBand(); });
  };

  draw();
  let observer = null;
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => draw());
    observer.observe(frame);
  }
  const limpiar = () => {
    if (observer) observer.disconnect();
    frame.removeEventListener('scroll', stick);
    if (root.__bcLimpiar === limpiar) root.__bcLimpiar = null;
    root.textContent = '';
  };
  root.__bcLimpiar = limpiar;
  return limpiar;
}
"""


def _define_component():
    import streamlit as st

    return st.components.v2.component("biocore_lienzo_senal", html=_HTML, css=_CSS, js=_JS)


_COMPONENT = _define_component()          # una sola definición por proceso


def _round_to_samples(t: float, spec: dict, mode: str = "nearest") -> float:
    """Un instante a un múltiplo de 1/fs del canal de resolución más fina (contado desde su t0): el más cercano, o hacia
    arriba («ceil») o hacia abajo («floor») para meter un tramo en la rejilla sin salirse del registro. Un canal con
    tiempos explícitos (sin `fs`) usa la rejilla de `TIMED_STEP_S`."""
    rate = lambda c: c["fs"] or 1.0 / TIMED_STEP_S
    finest = max(spec["channels"], key=rate)
    fs, t0 = float(rate(finest)), float(finest["t0"])
    k = (t - t0) * fs
    steps = {"nearest": round(k), "ceil": math.ceil(k - 1e-6), "floor": math.floor(k + 1e-6)}[mode]
    return round(t0 + steps / fs, 9)


def component_key(key: str) -> str:
    """La clave que recibe el componente: Components v2 no admite «__» en ella (es su separador interno) y las claves de
    una estación de la Ruta lo llevan («<prefijo>__…», `station_context`). Escape reversible (dos claves distintas nunca
    dan la misma): cada «-» pasa a «-m» y cada racha de k ≥ 2 «_», a «-u<k>-»; leída de izquierda a derecha, tras un «-»
    viene siempre «m» o «u<k>-»."""
    escaped = key.replace("-", "-m")
    return re.sub(r"_{2,}", lambda m: f"-u{len(m.group(0))}-", escaped)


def render_signal_canvas(spec: dict, *, key: str) -> Optional[Tuple[float, float]]:
    """Dibuja el lienzo y devuelve el tramo recién arrastrado (ordenado, recortado al registro y redondeado a la muestra
    del canal de resolución más fina) o `None`. El arrastre solo llega en la ejecución que provoca: quien lo guarda es
    el control del tramo (`app.shell.tramo.tramo_control`)."""
    result = _COMPONENT(data=spec, key=component_key(key), on_tramo_change=lambda: None)
    t_start, t_end = float(spec["t_start"]), float(spec["t_end"])
    clamped = _clamp_tramo(getattr(result, "tramo", None), t_start, t_end)
    if not clamped:
        return None
    rounded = _clamp_tramo([_round_to_samples(clamped[0], spec), _round_to_samples(clamped[1], spec)],
                           t_start, t_end)
    if not rounded:
        return None
    # Tras el segundo recorte, hacia dentro de la rejilla de 1/fs: el inicio hacia arriba y el final hacia abajo.
    a, b = _round_to_samples(rounded[0], spec, "ceil"), _round_to_samples(rounded[1], spec, "floor")
    return (a, b) if b > a else None
