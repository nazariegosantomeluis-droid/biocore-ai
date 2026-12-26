"""Papel ECG: el ÚNICO componente que dibuja un ECG en la app (pulido profesional, 2026-11-16).

Lo usan el Monitoreo y 12 Derivaciones del Laboratorio de ECG. Desde la identidad v2 (fase 3) la tira del Monitoreo
se dibuja en el lienzo de señal (`strip_canvas_spec`, con el mismo contrato de escala); 12 Derivaciones y la miniatura de
Hoy siguen en Plotly (`twelve_lead_figure`, `strip_figure`). Estándar de registro [MCM]: a 25 mm/s, 1 mm = 0.04 s y
5 mm = 0.2 s; a 10 mm/mV, 1 mm = 0.1 mV. Todo va en UN eje con proporción fija (`scaleratio` = 10/25): 0.04 s en
horizontal ocupan los mismos píxeles que 0.1 mV en vertical, a cualquier ancho. Cada tira empieza con el pulso de
calibración de 1 mV (10 mm) y lleva rotuladas la velocidad, la ganancia, el muestreo y el filtro.

12 derivaciones: formato tradicional de 4 columnas (I, II, III · aVR, aVL, aVF · V1–V3 · V4–V6), cada columna un
tramo consecutivo de 2.5 s, más una tira de ritmo de 10 s de II debajo [K2007].
"""

from __future__ import annotations

from typing import Dict, Optional, Sequence

import numpy as np

from app.utils.design_system import PALETTE

MM_PER_S = 25.0                      # velocidad del papel [MCM]
MM_PER_MV = 10.0                     # ganancia [MCM]
MINOR_S, MAJOR_S = 1 / MM_PER_S, 5 / MM_PER_S        # 0.04 s y 0.2 s
MINOR_MV, MAJOR_MV = 1 / MM_PER_MV, 5 / MM_PER_MV    # 0.1 mV y 0.5 mV
CAL_MV = 1.0                         # pulso de calibración: 1 mV = 10 mm
CAL_WIDTH_S = MAJOR_S                # 5 mm de ancho
LEAD_IN_S = 0.4                      # margen antes de t = 0 donde va el pulso
SCALE_LABEL = "25 mm/s · 10 mm/mV"
# Filtro (Parte A): con un corte superior < 150 Hz el filtro es de monitoreo, no diagnóstico [K2007].
MONITOR_FILTER_LABEL = "filtro de monitoreo 0.5–40 Hz, no diagnóstico [K2007]"
NO_FILTER_LABEL = "sin filtro de BIOCORE (la señal tal como viene)"

TWELVE_LEAD_COLUMNS = (("I", "II", "III"), ("aVR", "aVL", "aVF"), ("V1", "V2", "V3"), ("V4", "V5", "V6"))
RHYTHM_LEAD = "II"
STRIP_S = 10.0                       # tira de ritmo de 10 s [K2007]
ROW_MV = 3.0                         # distancia entre filas del formato 3×4 (30 mm)

# Ancho típico del contenido (Parte B: máximo ~1200 px). La altura se calcula para ese ancho; a otro ancho Plotly
# conserva la proporción alargando el papel, nunca deformando la escala.
_DESIGN_WIDTH_PX = 1150

VARIANTS = {
    "papel": dict(paper=PALETTE.ECG_PAPER, major=PALETTE.ECG_GRID_MAJOR, minor=PALETTE.ECG_GRID_MINOR,
                  trace=PALETTE.ECG_TRACE, label=PALETTE.ECG_LABEL),
    "oscuro": dict(paper=PALETTE.ECG_PAPER_DARK, major=PALETTE.ECG_GRID_MAJOR_DARK, minor=PALETTE.ECG_GRID_MINOR_DARK,
                   trace=PALETTE.ECG_TRACE_DARK, label=PALETTE.ECG_LABEL_DARK),
}
DEFAULT_VARIANT = "papel"            # la que cumple AA con más margen (ver PALETTE)


def scale_caption(fs: float, filter_label: str, gain_note: Optional[str] = None) -> str:
    """Rótulo de cada tira: velocidad, ganancia, muestreo y filtro (con lo que no se sabe dicho)."""
    gain = SCALE_LABEL if gain_note is None else f"25 mm/s · 10 mm por unidad ({gain_note})"
    return f"{gain} · {fs:g} muestras/s · {filter_label}"


def _calibration(x0: float, baseline: float):
    """Pulso de 1 mV × 0.2 s que empieza en x0 (escalón de calibración)."""
    x = [x0, x0 + 0.08, x0 + 0.08, x0 + 0.08 + CAL_WIDTH_S, x0 + 0.08 + CAL_WIDTH_S, x0 + 0.08 + CAL_WIDTH_S + 0.08]
    y = [baseline, baseline, baseline + CAL_MV, baseline + CAL_MV, baseline, baseline]
    return x, y


def _paper(fig, x_range, y_range, caption: str, colors: dict) -> None:
    """Cuadrícula de 1 mm y 5 mm, proporción fija y rótulo de escala."""
    # `constrain="domain"`: para mantener la proporción Plotly achica el área dibujada, nunca estira el rango. Con
    # "range" guardaba el rango estirado tras el primer dibujo y lo volvía a estirar al cambiar el ancho (medido en el
    # navegador: la tira de 10 s quedaba en 17.9 s de papel).
    grid = dict(showgrid=True, gridwidth=1, zeroline=False, showticklabels=False, ticks="", tick0=0,
                constrain="domain")
    fig.update_xaxes(range=list(x_range), dtick=MAJOR_S, gridcolor=colors["major"],
                     minor=dict(dtick=MINOR_S, showgrid=True, gridcolor=colors["minor"], gridwidth=0.5), **grid)
    fig.update_yaxes(range=list(y_range), dtick=MAJOR_MV, gridcolor=colors["major"],
                     minor=dict(dtick=MINOR_MV, showgrid=True, gridcolor=colors["minor"], gridwidth=0.5),
                     scaleanchor="x", scaleratio=MM_PER_MV / MM_PER_S, constraintoward="top", **grid)
    width_mm = (x_range[1] - x_range[0]) * MM_PER_S
    height_mm = (y_range[1] - y_range[0]) * MM_PER_MV
    top, bottom = 34, 6
    fig.update_layout(
        height=int(round(height_mm * _DESIGN_WIDTH_PX / width_mm)) + top + bottom,
        margin=dict(l=4, r=4, t=top, b=bottom),
        plot_bgcolor=colors["paper"], paper_bgcolor=colors["paper"], showlegend=False,
        title=dict(text=caption, font=dict(color=colors["label"], size=12), x=0.01, y=0.99, yanchor="top"),
        font=dict(color=colors["label"]), dragmode="pan",
    )


def _trace(fig, x, y, name: str, colors: dict) -> None:
    import plotly.graph_objects as go

    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=name, hoverinfo="skip",
                             line=dict(color=colors["trace"], width=1.2)))


def _label(fig, x: float, y: float, text: str, colors: dict) -> None:
    fig.add_annotation(x=x, y=y, text=f"<b>{text}</b>", showarrow=False, xanchor="left", yanchor="bottom",
                       font=dict(color=colors["label"], size=12))


def strip_figure(signal: np.ndarray, fs: float, *, lead: str = "ECG", start_s: float = 0.0,
                 duration_s: float = STRIP_S, filter_label: str, gain_note: Optional[str] = None,
                 variant: str = DEFAULT_VARIANT, rows: int = 1):
    """Una tira de `duration_s` desde `start_s` (s), con el pulso de calibración al inicio. Amplitud en mV.

    `rows` > 1 (Instrumento primero, 2026-12-23): la misma tira partida en tramos consecutivos de `duration_s / rows`,
    uno debajo del otro en el MISMO papel (misma proporción 0.04 s = 0.1 mV), cada uno con su pulso de calibración y
    su rótulo de tiempo. Con dos filas de 5 s la tira mide el doble de alto sin cambiar la escala."""
    import plotly.graph_objects as go

    colors = VARIANTS[variant]
    signal = np.asarray(signal, dtype=float)
    i0 = max(0, int(round(start_s * fs)))
    seg = signal[i0:i0 + int(round(duration_s * fs))]
    seg = seg - (np.median(seg) if seg.size else 0.0)   # línea de base en 0 mV (desplazamiento vertical, no filtra)
    lo = min(-1.0, np.floor((seg.min() if seg.size else 0) / MAJOR_MV) * MAJOR_MV - MAJOR_MV)
    hi = max(CAL_MV + MAJOR_MV, np.ceil((seg.max() if seg.size else 0) / MAJOR_MV) * MAJOR_MV + MAJOR_MV)
    rows = max(1, int(rows))
    row_s = duration_s / rows
    row_n = int(round(row_s * fs))
    if rows > 1 and row_n > 0:                          # una señal más corta que la tira no deja filas vacías
        rows = max(1, min(rows, int(np.ceil(seg.size / row_n))))
    span = hi - lo                                      # alto de una fila, en mV (múltiplo de 0.5 mV)
    fig = go.Figure()
    for r in range(rows):
        offset = (rows - 1 - r) * span                  # la primera fila arriba
        part = seg[r * row_n:(r + 1) * row_n] if rows > 1 else seg
        t = np.arange(part.size) / fs
        _trace(fig, *_calibration(-LEAD_IN_S + 0.04, offset), "Calibración 1 mV", colors)
        _trace(fig, t, part + offset, lead, colors)
        a = start_s + r * row_s
        b = a + round(part.size / fs, 1)                # el tiempo que de verdad muestra la fila
        _label(fig, 0.05, CAL_MV + offset, lead if rows == 1 else f"{lead} · {a:g}–{b:g} s", colors)
    width_s = row_s if rows > 1 else max(duration_s, (seg.size - 1) / fs if seg.size else duration_s)
    _paper(fig, (-LEAD_IN_S, width_s), (lo, hi + (rows - 1) * span), scale_caption(fs, filter_label, gain_note), colors)
    return fig


# ── La tira en el lienzo de señal (identidad v2, fase 3, tarea 3) ─────────────────────────────────────────────────────
# El Monitoreo dibuja la tira con `app.shell.signal_canvas` y el mismo contrato que `strip_figure`: 25 mm/s y 10 mm/mV
# con los mismos px/mm en los dos ejes, pulso de calibración de 1 mV × 5 mm al inicio, rótulo de escala, muestreo y
# filtro [MCM] y la línea de base en 0 mV; el papel es el de Corazón (`SYSTEMS["corazon"]`). Una sola fila de 10 s:
# el tiempo del lienzo es uno solo, así el tramo arrastrado no es ambiguo (con dos filas, el mismo píxel serían dos
# instantes). `strip_figure` sigue para Hoy y para lo que lo use.
CAL_RISE_S = -LEAD_IN_S + 0.04 + 0.08    # la misma geometría que `_calibration(-LEAD_IN_S + 0.04, 0)`
CAL_FALL_S = CAL_RISE_S + CAL_WIDTH_S
STRIP_SYSTEM = "corazon"


def strip_segment(signal: np.ndarray, fs: float, start_s: float = 0.0, duration_s: float = STRIP_S) -> np.ndarray:
    """Las muestras de la tira, tal como vienen: las mismas que toma `strip_figure` (desde round(start_s·fs), con
    round(duration_s·fs) muestras). Lo que se dibuja y lo que se mide en un tramo salen de aquí."""
    signal = np.asarray(signal, dtype=float).reshape(-1)
    i0 = max(0, int(round(start_s * fs)))
    return signal[i0:i0 + int(round(duration_s * fs))]


def calibration_samples(fs: float) -> np.ndarray:
    """El margen antes de t = 0 a la frecuencia de la señal: 0 mV, el pulso de 1 mV durante 0.2 s y 0 mV otra vez. Sus
    muestras caen en la misma rejilla de 1/fs que la señal (la k-ésima, en t = (k − n)/fs)."""
    n = int(round(LEAD_IN_S * fs))
    t = (np.arange(n) - n) / fs
    return np.where((t >= CAL_RISE_S - 1e-9) & (t < CAL_FALL_S - 1e-9), CAL_MV, 0.0)


def strip_canvas_spec(signal: np.ndarray, fs: float, *, lead: str = "ECG", start_s: float = 0.0,
                      duration_s: float = STRIP_S, filter_label: str, gain_note: Optional[str] = None,
                      width_px: int = 1100, tramo=None) -> dict:
    """La tira de `duration_s` desde `start_s` como especificación del lienzo de señal (ver el bloque de arriba). El
    tiempo del lienzo cuenta desde el inicio de la tira (0 s = la primera muestra que se ve; el pulso va en el margen
    negativo) y `tramo` está en ese mismo tiempo."""
    from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, duration_text, scroll_hint

    seg = strip_segment(signal, fs, start_s, duration_s)
    finite = seg[np.isfinite(seg)]
    baseline = float(np.median(finite)) if finite.size else 0.0      # desplazamiento vertical, no filtra
    cal = calibration_samples(fs)
    shown_from = max(0, int(round(start_s * fs))) / fs
    shown_s = seg.size / fs
    label = scale_caption(fs, filter_label, gain_note)
    caption = f"{lead} · segundos {shown_from:g}–{round(shown_from + shown_s, 2):g} del registro"
    channel = CanvasChannel(lead, np.concatenate([cal, seg - baseline]), float(fs),
                            "mV" if gain_note is None else "unidades sin verificar", t0=-cal.size / fs)
    spec = canvas_spec([channel], system=STRIP_SYSTEM, scale=CanvasScale(MM_PER_S, MM_PER_MV, label),
                       caption=caption, width_px=width_px, tramo=tramo)
    spec["aria_label"] += (f" Antes de los 0 s, el pulso de calibración de 1 mV ({LEAD_IN_S:g} s de margen); la línea de "
                           "base va en 0 mV.")
    spec["calibration"] = {"mv": CAL_MV, "width_s": CAL_WIDTH_S, "t_rise": CAL_RISE_S, "t_fall": CAL_FALL_S}
    spec["strip"] = {"start_s": shown_from, "duration_s": shown_s, "baseline": baseline}
    # A lo angosto el papel conserva su escala y se desliza; el aviso nombra la tira, no el margen del pulso.
    spec["scroll_hint"] = scroll_hint(shown_s, f"los {duration_text(shown_s)} de la tira")
    return spec


def twelve_lead_figure(leads: Dict[str, np.ndarray], fs: float, *, filter_label: str,
                       variant: str = DEFAULT_VARIANT, missing: Sequence[str] = ()):
    """Formato 3×4 + tira de ritmo de 10 s de II [K2007], todo en un solo papel. `missing`: derivaciones que no
    vienen en el registro (se rotulan «no viene», no se dibujan planas)."""
    import plotly.graph_objects as go

    colors = VARIANTS[variant]
    n = int(round(STRIP_S * fs))
    col_s = STRIP_S / len(TWELVE_LEAD_COLUMNS)
    t = np.arange(n) / fs
    fig = go.Figure()
    for row in range(4):
        baseline = (3 - row) * ROW_MV
        _trace(fig, *_calibration(-LEAD_IN_S + 0.04, baseline), "Calibración 1 mV", colors)
    for c, column in enumerate(TWELVE_LEAD_COLUMNS):
        a, b = int(round(c * col_s * fs)), int(round((c + 1) * col_s * fs))
        for r, name in enumerate(column):
            baseline = (3 - r) * ROW_MV
            _label(fig, c * col_s + 0.05, baseline + 1.0, name if name not in missing else f"{name}: no viene", colors)
            if name in missing or name not in leads:
                continue
            seg = np.asarray(leads[name], dtype=float)[:n]
            seg = seg - np.median(seg)
            _trace(fig, t[a:b][:seg[a:b].size], seg[a:b] + baseline, name, colors)
    rhythm = np.asarray(leads.get(RHYTHM_LEAD, np.zeros(0)), dtype=float)[:n]
    _label(fig, 0.05, 1.0, f"{RHYTHM_LEAD} (tira de ritmo, 10 s)", colors)
    if rhythm.size:
        _trace(fig, t[:rhythm.size], rhythm - np.median(rhythm), f"{RHYTHM_LEAD} ritmo", colors)
    for c in range(1, len(TWELVE_LEAD_COLUMNS)):          # marca de cambio de derivación entre columnas
        for r in range(3):
            baseline = (3 - r) * ROW_MV
            fig.add_shape(type="line", x0=c * col_s, x1=c * col_s, y0=baseline - 0.3, y1=baseline + 0.3,
                          line=dict(color=colors["trace"], width=1.2))
    _paper(fig, (-LEAD_IN_S, STRIP_S), (-1.5, 3 * ROW_MV + 1.8), scale_caption(fs, filter_label), colors)
    return fig


def render(fig, key: str) -> None:
    """Dibuja el papel a todo el ancho del contenedor (Parte B: las tiras pueden usar el ancho completo)."""
    import streamlit as st

    st.plotly_chart(fig, use_container_width=True, key=key, config={"displaylogo": False, "scrollZoom": False})
