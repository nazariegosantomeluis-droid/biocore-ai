"""Instrumentos de EMG (T4 de la ruta integrada, 2026-11-18).

El código se movió tal cual desde `render_emg_page()`, `_render_emg_lab()` y `_render_emg_save_to_twin()` de
`app/main.py`: ningún cálculo, texto, cita ni compuerta cambió. La página de siempre es la composición de estos
instrumentos con `PAGE` (mismos controles sin clave en el menú lateral); una estación de la ruta los monta con
`station_context(prefijo)`.

- `fuente`: origen (CSV o, solo en la página, el sensor en vivo), fs y duración. Validación de simulaciones
  (2026-12-02): la señal demo (envolvente × ruido blanco, sin modelo publicado y validado) se borró; el modelo validado
  de Fuglevand 1993 (PMID 8120594) queda pendiente de leer su texto completo para tomar sus parámetros.
- `trazo`: la señal en el lienzo (papel de Músculo), «medir un tramo», la «activación muscular» (promedio/pico, no
  %MVC) y el RMS con su tema firmado (A5).
- `guardar`: el único camino de escritura al UPS de este laboratorio (botón explícito; un CSV no se escribe)."""

from __future__ import annotations

import io
import math
import zlib
from dataclasses import dataclass, replace
from typing import Any, List, Optional

import numpy as np
import streamlit as st

from app.instruments import base as instrument_base
from app.instruments.base import InstrumentContext, InstrumentResult, source_control
from app.instruments.common import CSV_SAVE_BLOCKER
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas
from app.shell.tramo import (TramoRow, faltan_muestras, filas_base, render_tramo, segment, tramo_control,
                             tramo_vigente)
from app.utils.design_system import BADGES, render_error_state, render_metric_card, render_no_data

CSV_SOURCE = 'CSV'

@dataclass
class EmgSignal:
    signal: Optional[np.ndarray]
    time_arr: np.ndarray
    fs: float
    source: str
    live: Any = None


def _held_window(ctx: InstrumentContext, live, duration):
    """La ventana en vivo que se analiza queda fija en la sesión (como en el EEG): arrastrar un tramo o mover un control
    repite la ejecución, y sin esto cada repetición medía una señal distinta de la marcada. Se toma otra al pulsar «Leer
    los últimos segundos», al cambiar de equipo, filtro o duración, y al guardar (se guarda lo último del equipo, como
    siempre, y la pantalla pasa a mostrar eso). Sin señal en vivo se suelta: no hay análisis de una ventana vieja.
    La ventana guarda la hora a la que se tomó (`read_at`, revisión de la rama I3): la página la dice junto al lienzo."""
    store = ctx.k("emg_live_window")
    if live is None:
        st.session_state.pop(store, None)
        return None
    ident = (live.label, float(live.fs), st.session_state.get("emglab_live_mains"), duration)
    asked = st.session_state.get("emglab_live_refresh") or st.session_state.get(ctx.k("emg_lab_save_to_ups"))
    held = st.session_state.get(store)
    if asked or held is None or held[0] != ident:
        held = st.session_state[store] = (ident, replace(live, read_at=instrument_base.read_clock()))
    return held[1]


def _live_notices(panel, live) -> None:
    """Los avisos de la ventana que se ve (revisión de la rama, I3), con la hora de la lectura: las muestras perdidas
    (en la barra de la fuente, como antes) y la calidad de la señal (en la página, como antes). Antes se dibujaban con
    cada lectura de la placa, aunque la señal y el análisis fueran los de la ventana fija."""
    from hardware.biosensors.quality import ISSUE_TEXT

    if live is None:
        return
    when = instrument_base.read_time_text(live.read_at)
    prefix = f"{when}: " if when else ""
    for text in live.notices:
        panel.warning(prefix + text)
    for issue in live.issues:
        st.warning(prefix + ISSUE_TEXT[issue])


def fuente(ctx: InstrumentContext) -> EmgSignal:
    """La señal EMG: un CSV (no se guarda al gemelo) o, en la página, el sensor en vivo."""
    from app.supermodules.biosensors import emg as emg_live

    panel = ctx.panel
    k = ctx.auto_key
    sources = [CSV_SOURCE] + ([] if ctx.in_station else [emg_live.SOURCE_LABEL])
    source = source_control(panel, 'Origen EMG', sources, key=k('emg_source'))     # fase 3: control segmentado
    # Instrumento primero (2026-12-23): cada fuente muestra solo sus controles. El muestreo sirve para leer el CSV (el
    # archivo no lo trae); la duración, para la ventana del sensor en vivo (que trae su propio muestreo).
    fs = 1000
    signal = None
    time_arr = np.array([])
    live = None
    if source == CSV_SOURCE:
        fs = panel.selectbox('fs (Hz)', [500,1000,2000], index=1, key=k('emg_fs'))
        f = panel.file_uploader('CSV EMG', type=['csv'], key=k('emg_csv'))   # fase 3: con la fuente, en su barra
        if f:
            try:
                data = np.genfromtxt(io.StringIO(f.read().decode()), delimiter=',')
                signal = data if data.ndim == 1 else data[:, 0]
                time_arr = np.arange(len(signal)) / fs
            except Exception as e:
                render_error_state(
                    "No se pudo leer el archivo CSV de EMG -- verifica el formato.",
                    exception=e,
                )
    elif source == emg_live.SOURCE_LABEL:
        # Sin placa transmitiendo no hay señal: no hay señal de respaldo (2026-11-14, Art. I).
        duration = panel.slider('Duración (s)', 5, 60, 15, key=k('emg_duration'))
        live = _held_window(ctx, emg_live.render_emg_source(duration), duration)
        _live_notices(panel, live)
        if live is not None:
            signal, fs = live.signal, live.fs
            time_arr = np.arange(len(signal)) / fs
    if source != emg_live.SOURCE_LABEL:      # otra fuente: al volver al sensor se lee de nuevo
        st.session_state.pop(ctx.k("emg_live_window"), None)
    return EmgSignal(signal, time_arr, fs, source, live)


# ── Lienzo y «medir un tramo» (identidad v2, fase 3, tarea 5; docs/evolution/11_IDENTIDAD_V2.md §3.2 y §8.5) ────────────
# El tramo usa las MISMAS funciones que la señal entera (`EmgAnalyzer.analyze` y `rms_mv(prepare(...))`), aplicadas al
# trozo [a, b). Ningún número, umbral ni juicio nuevo.
TRAMO_HOW = (
    "**Medir un tramo.** Arrastra sobre el lienzo con el ratón o mueve el control «Tramo a medir (s)». Del tramo se "
    "miden su duración (cálculo directo), la «activación muscular» (promedio/pico, no %MVC) y el RMS (20-450 Hz) con "
    "las mismas funciones que la señal completa: se filtra solo el trozo, así que uno demasiado corto o con huecos dice "
    "«sin dato» con su motivo."
)
_TRAMO_EMPTY = "el tramo no tiene muestras dentro (su inicio y su final coinciden o están entre dos muestras)"
_TOO_SHORT = "señal demasiado corta para filtrar"
_NOT_FINITE = "la señal tiene valores no finitos (texto, celdas vacías o infinitos)"
_SIGNAL_TOO_SHORT = "señal demasiado corta"
_RMS_LABEL = "RMS del EMG (20-450 Hz)"
# La cita del RMS, la misma en la tarjeta de la página y en la fila del tramo (revisión de la rama, M4).
RMS_CITATION = "RMS: el valor recomendado para la amplitud de una contracción [DL1997] (tema A5)"


def _unit(sig: EmgSignal) -> str:
    """Solo el sensor en vivo declara mV; un CSV no dice su unidad."""
    return "mV" if sig.live is not None else "unidades de la señal"


def _drawable(sig: EmgSignal) -> bool:
    return (sig.signal is not None and np.asarray(sig.signal).size > 0
            and math.isfinite(sig.fs) and sig.fs > 0)


def canvas_spec_emg(sig: EmgSignal, tramo=None) -> Optional[dict]:
    """La señal en el lienzo con el papel de Músculo y su propia escala vertical. El tiempo cuenta desde la primera
    muestra (muestra ÷ muestras/s). `None` si no hay muestras que dibujar."""
    if not _drawable(sig):
        return None
    unit = _unit(sig)
    label = f"{unit} · escala vertical propia · {sig.fs:g} muestras/s"
    if sig.live is None:        # el archivo no trae su muestreo: se dice de dónde sale el tiempo
        label += " (las elegidas en «fs (Hz)») · tiempo = muestra ÷ muestras/s"
    channel = CanvasChannel("EMG cruda", sig.signal, float(sig.fs), unit)
    return canvas_spec([channel], system="musculo", scale=CanvasScale(None, None, label),
                       caption="EMG de superficie", tramo=tramo)


def tramo_rows(sig: EmgSignal, tramo, EmgAnalyzerCls) -> List[TramoRow]:
    """Las lecturas del tramo [a, b): duración, muestras que faltan, activación y RMS. Lo que no se puede medir dice
    «sin dato» con su motivo; un tramo vacío o con huecos no llama a las funciones."""
    from app.supermodules.biosensors import emg as emg_live

    trozo, faltan = segment(sig.signal, sig.fs, tramo)
    activation, rms, activation_reason, rms_reason = None, None, None, None
    if trozo.size == 0:
        activation_reason = rms_reason = _TRAMO_EMPTY
    elif faltan:
        activation_reason = rms_reason = f"{faltan_muestras(faltan)} en el tramo y el EMG no se mide con huecos"
    else:
        try:
            activation = f"{EmgAnalyzerCls(sig.fs).analyze(trozo).activation_pct:.1f}"
        except ValueError:          # el pasa-banda ida y vuelta necesita más muestras que su relleno
            activation_reason = _TOO_SHORT
        value = emg_live.rms_mv(emg_live.prepare(trozo, sig.fs, None), sig.fs)
        if value is None:
            rms_reason = _TOO_SHORT
        else:
            rms = f"{value:.3f}"
    unit = "mV" if sig.live is not None else "(unidades de la señal)"
    return filas_base(tramo, faltan) + [
        TramoRow("Activación muscular", activation, "%", BADGES.MEASURED, activation_reason),
        TramoRow(_RMS_LABEL, rms, unit, BADGES.CLINICAL, rms_reason, citation=RMS_CITATION),
    ]


def _tramo_key(ctx: InstrumentContext, sig: EmgSignal) -> str:
    """Clave del control del tramo: lleva la fuente y, con un CSV, sus muestras, para que cambiar de señal no arrastre
    el tramo. En vivo no entran las muestras: el tramo es el de la ventana que se ve."""
    ident = f"{sig.source}|{sig.live.label if sig.live is not None else ''}|{float(sig.fs):g}"
    crc = zlib.crc32(ident.encode("utf-8"))
    if sig.live is None:
        crc = zlib.crc32(np.ascontiguousarray(sig.signal, dtype=float).tobytes(), crc)
    return ctx.k(f"emg_tramo_{crc:08x}")


def _lienzo(ctx: InstrumentContext, sig: EmgSignal) -> None:
    """El lienzo y, justo después, el tramo y sus lecturas. Un arrastre repite la ejecución desde el control del tramo:
    nada costoso ni con efecto va antes de él."""
    from src.signals.emg import EmgAnalyzer

    if not _drawable(sig):
        render_no_data("Trazo del EMG", "el archivo no tiene muestras")
        return
    duration = np.asarray(sig.signal).size / sig.fs
    key = _tramo_key(ctx, sig)
    read = instrument_base.read_time_text(getattr(sig.live, "read_at", None))
    if read:                    # en vivo, la ventana fija dice cuándo se leyó (revisión de la rama, I3)
        st.caption(f"{read} (se actualiza con «Leer los últimos segundos»).")
    dragged = render_signal_canvas(canvas_spec_emg(sig, tramo_vigente(key, duration)), key=ctx.k("emg_lienzo"))
    tramo = tramo_control(duration, key=key, canvas_tramo=dragged,
                          ambito="la ventana que se ve" if sig.live is not None else "el registro")
    render_tramo(tramo_rows(sig, tramo, EmgAnalyzer), key=ctx.k("bc_emg_tramo"))
    if ctx.in_station:      # en la página, la nota va en «Cómo se calcula»
        st.caption(TRAMO_HOW)


def not_finite_reason(sig: EmgSignal) -> Optional[str]:
    """Por qué las medidas de la señal entera no se muestran, o `None`. Con una muestra no finita el filtro la propaga a
    toda la señal: la activación y el RMS salen «nan» y la frecuencia mediana, un 0.0 Hz que nadie midió."""
    return None if np.isfinite(np.asarray(sig.signal, dtype=float)).all() else _NOT_FINITE


def unmeasured_reason(sig: EmgSignal, emg_analysis) -> Optional[str]:
    """Para quien muestra el análisis: sin análisis (señal demasiado corta) o con valores no finitos, el motivo."""
    return _SIGNAL_TOO_SHORT if emg_analysis is None else not_finite_reason(sig)


def trazo(ctx: InstrumentContext, sig: EmgSignal):
    """El trazo y los valores clave. Devuelve el análisis del `EmgAnalyzer`, o `None` sin señal o con una demasiado
    corta para analizarla (y entonces lo dice)."""
    from app.supermodules.biosensors import emg as emg_live
    from app.supermodules.learn_theory import SIGNED_EMG_A1, SIGNED_EMG_A5
    from app.utils.design_system import render_theory_topic
    from src.signals.emg import EmgAnalyzer

    signal, fs, live = sig.signal, sig.fs, sig.live
    if signal is None:
        return None
    _lienzo(ctx, sig)
    try:
        emg_analysis = EmgAnalyzer(fs).analyze(signal)
    except ValueError:          # el pasa-banda ida y vuelta necesita más muestras que su relleno
        render_no_data("el análisis del EMG", _SIGNAL_TOO_SHORT)
        return None
    reason = not_finite_reason(sig)
    activation = emg_analysis.activation_pct
    # 2026-11-14 (Art. I): `activation_pct` es media/máximo del EMG rectificado: casi igual en reposo y en contracción.
    # Pulido profesional: es la definición del cálculo, con sus advertencias. Tanda de heurísticas (2026-11-19): un
    # cociente sin umbral ni juicio es «Cálculo directo», no un «Criterio BIOCORE».
    render_metric_card('Activación muscular', None if reason else f'{activation:.1f} %', provenance=BADGES.MEASURED,
                       unavailable_reason=reason)
    st.caption('Cociente entre el promedio y el pico del EMG rectificado y filtrado (20-450 Hz). Describe la forma de '
               'la señal: no es el porcentaje de la contracción máxima (%MVC). En reposo y en una contracción sostenida '
               'da valores parecidos: no lo uses para decir esfuerzo, fatiga ni riesgo.')
    # Teoría citada 2 (2026-11-17, Art. I): decía «Para saber cuánto contraes, mira el RMS: crece con la contracción»,
    # es decir, deducía la fuerza de la amplitud. Lo firmado (A1, A9) dice lo contrario:
    st.caption(SIGNED_EMG_A1.detail)
    rms_value = emg_live.rms_mv(emg_live.prepare(signal, fs, None), fs)
    rms_reason = reason or (None if rms_value is not None and math.isfinite(rms_value) else _TOO_SHORT)
    render_metric_card(
        'RMS del EMG (20-450 Hz)',
        None if rms_reason else (f'{rms_value:.3f} mV' if live is not None else f'{rms_value:.3f} (unidades de la señal)'),
        provenance=BADGES.CLINICAL, citation=RMS_CITATION,
        unavailable_reason=rms_reason,
    )
    if live is not None:
        st.caption('mV en la piel aproximados: ganancia 200 del MyoWare y ADC del ESP32 sin calibrar.')
    with st.expander('¿Qué significa RMS del EMG?', expanded=False):        # tema A5 firmado
        render_theory_topic(SIGNED_EMG_A5, inside_expander=True)
    return emg_analysis


def guardar(ctx: InstrumentContext, sig: EmgSignal, emg_analysis) -> InstrumentResult:
    """Capa 5A dominio muscular, Tanda 3 (2026-09-10): botón explícito, opt-in. Lo que llega al músculo del UPS es la
    `activation` y la `median_frequency` MEDIDAS por `EmgAnalyzer` sobre la señal filtrada, no un slider. Qué NO se
    envía: `fatigue_index` (con la señal demo es una constante; `_muscular_state()` lo difiere). Fase 0 (2026-11-13): el
    organismo ya no deriva nada del músculo, así que al UPS llegan EXACTAMENTE las dos medidas.

    Procedencia (2026-11-14): `SENSOR_REAL` solo con la placa real transmitiendo y sin avisos de calidad; una placa que se
    declara simulada va como `SIMULACION`; un CSV cargado no se escribe (2026-11-16: archivo sin procedencia
    verificable, `CSV_SAVE_BLOCKER`).

    T4 (2026-11-18): antes `_render_emg_save_to_twin()` de `app/main.py`. Con `PAGE`, la clave del botón es la de
    siempre (`emg_lab_save_to_ups`). `saved_snapshot_id` dice qué snapshot se escribió en este rerun (o `None`)."""
    from app.utils.patient_session import get_active_patient_id, get_active_session_factory
    from domain.physiology.state import from_digital_twin_organism, save_state

    source, live = sig.source, sig.live
    st.markdown("---")
    st.markdown("#### Guardar estado al gemelo")

    if emg_analysis is None and sig.signal is not None:
        st.info(f"Sin dato que guardar: {_SIGNAL_TOO_SHORT} para analizarla.")
        return InstrumentResult()

    if emg_analysis is None:
        # Origen=CSV sin archivo: el botón no finge, declara que no hay señal analizable que persistir.
        if ctx.in_station:                 # la estación no ofrece la placa en vivo: no la menciona
            st.info("Sin señal EMG analizable (CSV sin archivo cargado). No hay nada que persistir al gemelo; un CSV "
                    "tampoco se guarda (no dice de quién viene).")
        else:
            st.info(
                "Sin señal EMG analizable (CSV sin archivo cargado, o placa en vivo sin transmitir). No hay nada "
                "que persistir al gemelo -- conecta la placa en vivo."
            )
        return InstrumentResult()

    if source == CSV_SOURCE:
        # Contención antes de la prueba con estudiantes (2026-11-16, Art. I): un CSV cargado se escribía al gemelo
        # como SIMULACION, pero no es una simulación: no se sabe de quién ni de qué equipo viene.
        st.button(f"{ctx.deco('💾')}Guardar estado al gemelo", key=ctx.k("emg_lab_save_to_ups"), disabled=True,
                  help=CSV_SAVE_BLOCKER)
        st.warning(f"{ctx.deco('⛔')}No se guarda al gemelo: {CSV_SAVE_BLOCKER}.")
        return InstrumentResult()

    from app.supermodules.biosensors import emg as emg_live

    reason = not_finite_reason(sig)     # nunca se ofrece escribir al gemelo un «nan» ni el 0.0 Hz que sale de él
    if reason:
        st.info(f"Sin dato que guardar: {reason}.")
        return InstrumentResult()

    twin_prov, twin_note = emg_live.twin_provenance(live)
    st.caption(
        f"Escribe la **«activación muscular»** ({emg_analysis.activation_pct:.1f}%: promedio/pico del EMG "
        f"rectificado, no %MVC) y la **frecuencia mediana** ({emg_analysis.median_frequency_hz:.1f} Hz) "
        "analizadas de esta señal al estado fisiológico unificado (UPS) del paciente activo: el gemelo digital las "
        "mostrará con su procedencia la próxima vez que lo abras. Vienen del analizador de EMG (señal filtrada "
        "20-450 Hz), no del control «Fatiga muscular» del gemelo. "
        f"El índice de fatiga no se escribe ni se muestra: no tiene fuente. {twin_note}"
    )
    blocker = emg_live.save_blocker(live)
    if blocker:
        st.warning(f"{ctx.deco('⛔')}No se guarda al gemelo: {blocker}")
        return InstrumentResult()
    if not st.button(f"{ctx.deco('💾')}Guardar estado al gemelo", key=ctx.k("emg_lab_save_to_ups")):
        return InstrumentResult()
    from app.engines.digital_twin_organism import DigitalTwinOrganism

    session_factory = get_active_session_factory()
    patient_id = get_active_patient_id()

    emg_organism = DigitalTwinOrganism()
    emg_organism.update_from_sensors({
        "emg": {
            "activation": float(emg_analysis.activation_pct),
            "median_frequency": float(emg_analysis.median_frequency_hz),
        }
    })
    state = from_digital_twin_organism(
        emg_organism, patient_id, provenance=twin_prov,
        source_detail=f"emg_muscle_lab:origen={live.label if live is not None else source}",
    )
    with session_factory() as session:
        snapshot_id = save_state(session, state)

    st.success(f"Estado guardado al gemelo -- snapshot: {snapshot_id}")
    muscular = state.muscular
    if muscular.descriptors:
        st.caption(
            f"muscular: {len(muscular.descriptors)} descriptores · "
            f"activation = {muscular.get('activation').value:.1f}% "
            f"({muscular.get('activation').provenance.value}) · "
            f"median_frequency = {muscular.get('median_frequency').value:.1f} Hz · "
            "sin derivados del organismo (fase 0: health_score, risk_score, neuromuscular_efficiency y "
            "movement_smoothness retirados) · sin fatigue_index (diferido) · sin campos fantasma"
        )
    else:
        st.caption("muscular: 0 descriptores (gate no cumplido -- inesperado con activation enviada)")
    st.caption(
        f"cardiovascular: {len(state.cardiovascular.descriptors)} · "
        f"respiratory: {len(state.respiratory.descriptors)} · "
        f"neurological: {len(state.neurological.descriptors)} "
        "(vacíos esperados -- este laboratorio solo envía EMG)"
    )
    return InstrumentResult(saved_snapshot_id=snapshot_id)
