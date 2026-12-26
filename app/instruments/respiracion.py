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
- `senales`: en el lienzo (papel de Respiración), la señal cruda, la filtrada, el umbral y las respiraciones contadas,
  y «medir un tramo» con el mismo conteo.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import streamlit as st

from app.instruments.base import InstrumentContext
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas
from app.shell.tramo import (TramoRow, faltan_muestras, filas_base, render_tramo, segment, tramo_control,
                             tramo_vigente)
from app.utils.design_system import BADGES, render_metric_card, render_no_data, render_section_header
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


# Identidad v2, fase 3, tarea 7: a 390 px los 5 min apretaban las respiraciones hasta que las rayas no se distinguían.
# Con 3 px por segundo cada respiración (unos 3 s en el registro) ocupa unos 9 px; a lo angosto el papel se desliza y
# lo dice. Elección de dibujo: no cambia el conteo.
RESP_MIN_PX_PER_S = 3.0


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
            # Una frase, no una cifra (revisión de la rama, M1): en letra de texto, no en la grande de las lecturas.
            render_metric_card("Banda NEWS2 de la FR", band, provenance=BADGES.CLINICAL, citation=NEWS2_CITATION,
                               text_value=True)
    with col3:
        if c.duration_sd_s is None:
            render_metric_card("Duración de las respiraciones", None, unavailable_reason=c.reason or "menos de 2")
        else:
            render_metric_card("Duración de las respiraciones (media ± desviación estándar, descriptiva)",
                               f"{np.mean(c.durations_s):.2f} ± {c.duration_sd_s:.2f} s · {c.n_breaths} contadas",
                               provenance=BADGES.MEASURED)
    render_no_data("la SpO₂", NO_SPO2)
    render_no_data("el conteo de apneas", NO_APNEA)


# ── Lienzo y «medir un tramo» (identidad v2, fase 3, tarea 5; docs/evolution/11_IDENTIDAD_V2.md §3.2 y §8.5) ────────────
# El tramo usa la MISMA función que el registro entero (`count_orig`, con su compuerta de 3 respiraciones), aplicada al
# trozo [a, b). Ningún número, umbral ni juicio nuevo.
TRAMO_HOW = (
    "**Medir un tramo.** Arrastra sobre el lienzo con el ratón o mueve el control «Tramo a medir (s)». Del tramo se "
    "miden su duración (cálculo directo), la frecuencia respiratoria con el mismo Count-orig que el registro completo y "
    f"la banda NEWS2 de esa FR ({NEWS2_CITATION}). Se filtra y se cuenta solo el trozo, así que su resultado puede no "
    "coincidir con las rayas dibujadas cerca de sus bordes; con menos de 3 respiraciones dice «sin dato»."
)
_TRAMO_EMPTY = "el tramo no tiene muestras dentro (su inicio y su final coinciden o están entre dos muestras)"
_TRAMO_SHORT = "el tramo es demasiado corto para el filtro del conteo"


def canvas_spec_resp(run: RespRun, tramo=None) -> dict:
    """Dos canales sobre el papel de Respiración: el registro tal como viene y la señal filtrada, con el umbral de
    Count-orig y el inicio de cada respiración contada."""
    c = run.count
    band = f"{BAND_BPM[0]:g}–{BAND_BPM[1]:g} resp/min"
    caption = (f"Arriba: Canal de respiración tal como viene en el archivo ({run.units}, {run.fs:g} muestras/s, sin "
               f"filtrar). Abajo: Filtrada {band}, con el umbral de Count-orig y las respiraciones contadas")
    label = (f"{run.units} · cada canal con su propia escala vertical · el tiempo cuenta desde el inicio del registro · "
             "cada raya vertical es el inicio de una respiración contada")
    channels = [
        CanvasChannel("Registro", run.raw, float(run.fs), run.units),
        CanvasChannel("Filtrada", c.filtered, float(run.fs), run.units,
                      marks=tuple(p0 / run.fs for p0, _ in c.breaths),
                      hline=(c.threshold, "umbral de Count-orig")),
    ]
    return canvas_spec(channels, system="respiracion", scale=CanvasScale(None, None, label), caption=caption,
                       tramo=tramo, min_px_per_s=RESP_MIN_PX_PER_S)


def tramo_rows(run: RespRun, tramo) -> List[TramoRow]:
    """Las lecturas del tramo [a, b): duración, muestras que faltan, FR de Count-orig y su banda NEWS2. Lo que no se
    puede medir dice «sin dato» con su motivo; un tramo vacío o con huecos no llama al conteo."""
    trozo, faltan = segment(run.raw, run.fs, tramo)
    count, reason = None, None
    if trozo.size == 0:
        reason = _TRAMO_EMPTY
    elif faltan:
        reason = f"{faltan_muestras(faltan)} en el tramo y el conteo no mide una señal con huecos"
    else:
        try:
            count = count_orig(trozo, run.fs)
        except ValueError:      # el filtro ida y vuelta necesita más muestras que su relleno
            reason = _TRAMO_SHORT
        else:
            reason = count.reason or None
    rate = None if count is None else count.rate_bpm
    band = None if rate is None else fr_band_text(round_half_up(rate))
    return filas_base(tramo, faltan) + [
        TramoRow("Frecuencia respiratoria", None if rate is None else f"{rate:.1f}", "resp/min", BADGES.MEASURED,
                 reason),
        TramoRow("Banda NEWS2 de la FR", band, "", BADGES.CLINICAL,
                 None if band else "no hay FR del tramo (ver la fila de arriba)", wide=True, citation=NEWS2_CITATION),
    ]


def senales(ctx: InstrumentContext, run: RespRun) -> None:
    """El lienzo, el tramo y sus lecturas, y cómo se cuenta. Un arrastre repite la ejecución desde el control del tramo:
    nada costoso ni con efecto va antes de él (la carga y el conteo del registro están en caché)."""
    duration = len(run.raw) / run.fs
    key = ctx.k(f"resp_tramo_{zlib.crc32(run.key.encode() + np.ascontiguousarray(run.raw, dtype=float).tobytes()):08x}")
    dragged = render_signal_canvas(canvas_spec_resp(run, tramo_vigente(key, duration)), key=ctx.k("resp_lienzo"))
    tramo = tramo_control(duration, key=key, canvas_tramo=dragged)
    render_tramo(tramo_rows(run, tramo), key=ctx.k("bc_resp_tramo"))
    if ctx.in_station:      # en la página, la nota va en «Cómo se calcula»
        st.caption(TRAMO_HOW)
    st.caption(f"Cómo se cuenta ({METHOD_LABEL}): se filtra entre {BAND_BPM[0]:g} y {BAND_BPM[1]:g} resp/min, se "
               f"ignoran los picos por debajo de {PEAK_THRESHOLD_FRACTION:g} × el percentil 75 de los picos (línea "
               "punteada) y una respiración es el tramo entre dos picos separados por un solo valle bajo cero. "
               f"FR = 60 / la duración media. Fuente: {METHOD_CITATION}.")
