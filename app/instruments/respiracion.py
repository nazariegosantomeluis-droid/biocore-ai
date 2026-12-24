"""Instrumento de Respiración sobre un registro real (validación de simulaciones, 2026-12-02, Art. I).

Antes (T4, 2026-11-18) este instrumento era el generador respiratorio de BIOCORE con su modelo de SpO₂, y «Guardar al
gemelo» pasaba su FR y su SpO₂ al paciente activo como simulación. Pedido de Luis del 2026-12-02: se retira toda
simulación que no implemente un modelo publicado y validado, y la búsqueda en PubMed no encontró uno para la onda
respiratoria (`docs/evolution/04_INVENTARIO_VALIDACION.md`). El generador y su detector se borraron.

Ahora el instrumento muestra la respiración de un registro real de PhysioNet (`src/signals/reference_recordings.py`)
y cuenta sus respiraciones con un método publicado y evaluado (`breath_count.count_orig`, Schäfer y Kratky 2008 como
lo implementó Charlton 2016). Lo que el registro no trae se dice «sin dato» con su motivo: la SpO₂ (no hay oximetría)
y las apneas (Berry 2012 las puntúa con un sensor de flujo oronasal, que el registro no tiene).

**No escribe al gemelo:** es la respiración de otra persona, no la de tu paciente.

- `registro`: elige el registro, lo carga y cuenta las respiraciones. `None` si falta el archivo (lo dice).
- `valores`: la FR con su banda NEWS2, la duración de las respiraciones y lo que no hay.
- `senales`: la señal cruda, la filtrada, el umbral y las respiraciones contadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app.instruments.base import InstrumentContext
from app.utils.design_system import BADGES, PALETTE, render_metric_card, render_no_data, render_section_header
from clinical.calculators import NEWS2_CITATION, news2_respiratory_rate_score
from src.signals.respiration.breath_count import (
    BAND_BPM,
    CITATION as METHOD_CITATION,
    METHOD_LABEL,
    PEAK_THRESHOLD_FRACTION,
    BreathCount,
    count_orig,
    round_half_up,
)

RECORDS = {"Conductor durante un recorrido (drive02, 5 min)": "drive02_resp"}
NOT_SAVED = ("Es la respiración de otra persona (un registro real de PhysioNet), no la de tu paciente: no se guarda "
             "en el gemelo.")
NO_SPO2 = "el registro no trae oximetría"
NO_APNEA = ("Berry 2012 (AASM) puntúa la apnea con un sensor de flujo oronasal y este registro solo trae el canal de "
            "respiración de la base")


@dataclass
class RespRun:
    key: str
    title: str
    detail: str
    source: str
    citation: str
    fs: float
    raw: np.ndarray
    units: str
    count: BreathCount

    # El cuestionario lee estos dos nombres (`views.render_quiz`).
    @property
    def respiratory_rate(self) -> Optional[float]:
        return self.count.rate_bpm

    @property
    def respiratory_rate_rounded(self) -> Optional[int]:
        return None if self.count.rate_bpm is None else round_half_up(self.count.rate_bpm)


@st.cache_data
def _load_and_count(key: str):
    from src.signals import reference_recordings as RR

    rec = RR.load(key)
    d = getattr(RR, key)()
    return rec.title, rec.meta["detail"], RR.source_line(key), rec.citation, d["fs"], d["resp"], d["units"], \
        count_orig(d["resp"], d["fs"])


def registro(ctx: InstrumentContext) -> Optional[RespRun]:
    from src.signals.reference_recordings import ReferenceUnavailableError

    label = ctx.panel.selectbox("Registro real", list(RECORDS), key=ctx.auto_key("resp_record"))
    key = RECORDS[label]
    try:
        title, detail, source, citation, fs, raw, units, count = _load_and_count(key)
    except ReferenceUnavailableError as err:
        render_no_data("el registro respiratorio", str(err))
        return None
    return RespRun(key, title, detail, source, citation, fs, raw, units, count)


def fr_band_text(rounded: Optional[int]) -> Optional[str]:
    """Banda NEWS2 de la FR redondeada (.5 hacia arriba). No es un diagnóstico."""
    if rounded is None:
        return None
    points = news2_respiratory_rate_score(rounded)
    if points == 0:
        return f"dentro de 12–20 (NEWS2); {rounded}/min redondeada"
    return f"fuera de 12–20 (NEWS2): {points} punto(s); {rounded}/min redondeada"


def encabezado(ctx: InstrumentContext, run: RespRun) -> None:
    """El nombre del registro y, plegada, su procedencia completa (Instrumento primero, 2026-12-23: mismo texto)."""
    render_section_header(run.title)
    with st.expander("Sobre este registro", expanded=False):
        st.caption(f"{run.source}. {run.detail} {NOT_SAVED}")


def valores(ctx: InstrumentContext, run: RespRun) -> None:
    """El encabezado del registro y sus lecturas (orden de antes de 2026-12-23)."""
    encabezado(ctx, run)
    lecturas(ctx, run)


def lecturas(ctx: InstrumentContext, run: RespRun) -> None:
    """La FR, su banda NEWS2 y la duración de las respiraciones en una fila, y lo que no se puede saber."""
    c = run.count
    col1, col2, col3 = st.columns(3)
    with col1:
        if c.rate_bpm is None:
            render_metric_card("Frecuencia respiratoria", None, unavailable_reason=c.reason)
        else:
            render_metric_card("Frecuencia respiratoria", f"{c.rate_bpm:.1f} resp/min", provenance=BADGES.MEASURED,
                               citation=f"{METHOD_LABEL}: {METHOD_CITATION}")
    with col2:
        band = fr_band_text(run.respiratory_rate_rounded)
        if band is None:
            render_metric_card("Banda NEWS2 de la FR", None, unavailable_reason="sin FR")
        else:
            render_metric_card("Banda NEWS2 de la FR", band, provenance=BADGES.CLINICAL, citation=NEWS2_CITATION)
    with col3:
        if c.duration_sd_s is None:
            render_metric_card("Duración de las respiraciones", None, unavailable_reason=c.reason or "menos de 2")
        else:
            render_metric_card("Duración de las respiraciones (media ± desviación estándar, descriptiva)",
                               f"{np.mean(c.durations_s):.2f} ± {c.duration_sd_s:.2f} s · {c.n_breaths} contadas",
                               provenance=BADGES.MEASURED)
    render_no_data("la SpO₂", NO_SPO2)
    render_no_data("el conteo de apneas", NO_APNEA)


def senales(ctx: InstrumentContext, run: RespRun) -> None:
    c = run.count
    t = np.arange(len(run.raw)) / run.fs
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, subplot_titles=(
        f"Canal de respiración tal como viene en el archivo ({run.units}, {run.fs:g} muestras/s, sin filtrar)",
        f"Filtrada {BAND_BPM[0]:g}–{BAND_BPM[1]:g} resp/min, con el umbral de Count-orig y las respiraciones contadas"))
    fig.add_trace(go.Scatter(x=t, y=run.raw, name="Registro", line=dict(color=PALETTE.ACCENT_ON_DARK, width=1)),
                  row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=c.filtered, name="Filtrada", line=dict(color=PALETTE.PRIMARY, width=1)),
                  row=2, col=1)
    starts = np.array([p0 for p0, _ in c.breaths], dtype=int)
    if len(starts):
        fig.add_trace(go.Scatter(x=t[starts], y=c.filtered[starts], mode="markers", name="Inicio de cada respiración",
                                 marker=dict(color=PALETTE.TEXT, size=6)), row=2, col=1)
    if np.isfinite(c.threshold):
        fig.add_hline(y=c.threshold, line_dash="dash", line_color=PALETTE.NEUTRAL, row=2, col=1)
    fig.update_xaxes(title_text="Tiempo desde el inicio del tramo (s)", row=2, col=1)
    fig.update_layout(height=520, margin=dict(l=8, r=8, t=40, b=8), paper_bgcolor=PALETTE.BACKGROUND,
                      plot_bgcolor=PALETTE.SECONDARY_BACKGROUND, font=dict(color=PALETTE.TEXT), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True, key=ctx.auto_key("resp_record_chart"))
    st.caption(f"Cómo se cuenta ({METHOD_LABEL}): se filtra entre {BAND_BPM[0]:g} y {BAND_BPM[1]:g} resp/min, se "
               f"ignoran los picos por debajo de {PEAK_THRESHOLD_FRACTION:g} × el percentil 75 de los picos (línea "
               "punteada) y una respiración es el tramo entre dos picos separados por un solo valle bajo cero. "
               f"FR = 60 / la duración media. Fuente: {METHOD_CITATION}.")
