"""Instrumentos de variabilidad cardiaca (T2, 2026-11-18).

El código se movió tal cual desde `render_hrv_page()` y `_render_hrv_save_to_twin()` de `app/main.py`: ningún
cálculo, texto, cita ni compuerta cambió. La página de siempre (`render_hrv_page`) es ahora la composición de estos
instrumentos con `PAGE`; una estación de la ruta los monta con `station_context(prefijo)`.

- `rr_source`: la serie RR (simulación con RSA o serie manual). Sus controles van en `ctx.panel`.
- `tacograma`: la serie RR en el lienzo (papel neutro) y «medir un tramo» con las fórmulas de `time_domain`.
- `tiempo`: SDNN, RMSSD y pNN50 con su «¿Qué significa…?» firmado (B2, [SG2017]).
- `frecuencia`: espectro y potencias LF/HF, con la razón LF/HF rotulada «interpretación discutida» [B2013].
- `rsa`, `no_lineal`: los paneles de siempre.
- `guardar`: el único camino de escritura al UPS de este laboratorio (botón explícito, procedencia simulación)."""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass
from typing import Any, List, Optional

import numpy as np
import streamlit as st

from app.instruments.base import InstrumentContext, InstrumentResult, source_control
from app.instruments.common import render_metric_explained
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas
from app.shell.tramo import TramoRow, filas_base, render_tramo, segment_by_time, tramo_control, tramo_vigente
from app.supermodules import hrv_nonlinear_panel, rsa_panel, safe_import_ecg_modules, safe_import_plotly
from app.utils.design_system import BADGES, render_error_state, render_no_data
from app.utils.patient_banner import patient_start_value
from app.utils.patient_session import get_active_patient_id, get_active_session_factory
from src.signals.ecg.rsa import HF_BAND_HZ, LF_BAND_HZ, RsaParams, band_power, detect_rsa, rr_spectrum

PLOTLY_GO, _, PLOTLY_OK = safe_import_plotly()

MANUAL_SOURCE = 'Serie RR manual'
# Rangos de los controles de la simulación con RSA (los de siempre; T4: con nombre para que una estación los lea).
HR_BASE_RANGE = (40, 140)
RESP_RATE_RANGE = (6, 30)


@dataclass
class RRSeries:
    rr_ms: np.ndarray
    source: str
    rsa_signals: Any = None
    rsa_params: Optional[RsaParams] = None
    r_peak_times_s: Optional[np.ndarray] = None


def rr_source(ctx: InstrumentContext) -> Optional[RRSeries]:
    """La serie RR del análisis, o `None` (con el motivo en pantalla) si no hay una que analizar."""
    panel = ctx.panel
    # Sub-arco RSA (2026-10-19): la fuente demo era "Demo (ECG-derived)" y no
    # derivaba de ningún ECG (`mean_rr + N(0, 3%)`, ruido blanco). Ahora los RR
    # salen de verdad de un ECG sintético con RSA, por el detector TKEO.
    # Identidad v2, fase 3 (§3.5): control segmentado nativo, con la simulación por omisión (antes `index=0`).
    source = source_control(panel, 'Origen de la HRV', [rsa_panel.RSA_SOURCE_LABEL, MANUAL_SOURCE],
                            key=ctx.auto_key('hrv_source'))
    rr_ms = None
    rsa_signals, rsa_params, r_peak_times_s = None, None, None
    if source == MANUAL_SOURCE:
        txt = st.text_area('Pega RR intervals en ms separados por comas', '800,820,790,810,805',
                           key=ctx.auto_key('hrv_manual_rr'))
        try:
            rr_ms = np.array([float(x.strip()) for x in txt.split(',') if x.strip()])
        except Exception:
            rr_ms = None
    else:
        ECGAnalyzer, _, _, _, _ = safe_import_ecg_modules()
        if ECGAnalyzer is None:
            render_error_state('Motor ECGAnalyzer (detector TKEO) no disponible en este entorno -- sin RR que derivar.')
            return None
        # Integración (2026-11-17): FC base y FR EMPIEZAN en las del paciente activo del UPS (si caben en el control).
        # La amplitud RSA no: el `hrv` del UPS no dice qué índice es, y ajustar la serie para «dar» ese número sería
        # inventar la relación entre ambos.
        hr_start, hr_note = patient_start_value('hr', *HR_BASE_RANGE, 72, 'FC base')
        rr_start, rr_note = patient_start_value('rr', *RESP_RATE_RANGE, 15, 'Frecuencia respiratoria')
        rsa_params = RsaParams(
            hr_base_bpm=float(panel.slider('FC base (lpm)', *HR_BASE_RANGE, int(hr_start), key=ctx.auto_key('hrv_hr_base'))),
            rsa_amplitude_bpm=float(panel.slider('Amplitud RSA (lpm)', 0, 15, 5,
                help='Cuánto sube la FC en inspiración y baja en espiración respecto de la FC base.',
                key=ctx.auto_key('hrv_amplitude'))),
            respiratory_rate_rpm=float(panel.slider('Frecuencia respiratoria (rpm)', *RESP_RATE_RANGE, int(rr_start),
                help='La banda HF (0.15–0.40 Hz) está influida por la respiración entre 9 y 24 respiraciones '
                     'por minuto [SG2017]; fuera de ese rango la RSA no se lee como HF.',
                key=ctx.auto_key('hrv_resp_rate'))),
        )
        for note in (hr_note, rr_note):
            if note:
                panel.caption(note)
        if hr_note or rr_note:
            panel.caption('La amplitud RSA no sale del paciente: el UPS guarda «hrv» sin decir qué índice es.')
        # 240 s (~290 latidos a 72 lpm): SampEn y DFA α1 necesitan ≥200 latidos; con 120 s
        # (~144) la fuente por defecto declinaría ambas.
        n = panel.slider('Duración (seg)', 30, 300, 240, key=ctx.auto_key('hrv_duration'))
        rsa_signals, r_peak_times_s = rsa_panel.simulate_rsa_rr(rsa_params, float(n), ECGAnalyzer)
        rr_ms = np.diff(r_peak_times_s) * 1000.0
        st.caption(
            f"Fuente: simulación -- {len(r_peak_times_s)} picos R detectados por TKEO sobre un ECG sintético "
            "(McSharry 2003) cuya FC modula la respiración. No es un registro de un paciente."
        )

    # Art. I (fase 3, tarea 6): el texto «nan» o «inf» de la serie manual se lee como número y las tarjetas mostraban
    # «nan». Se rechaza aquí, en la entrada: ni lecturas, ni espectro, ni guardado al gemelo con esa serie.
    bad = 0 if rr_ms is None else int(np.count_nonzero(~np.isfinite(rr_ms)))
    if bad:
        render_no_data("una serie RR válida", f"tiene {bad} "
                       f"{'valor que no es un número finito' if bad == 1 else 'valores que no son números finitos'} "
                       "(nan o inf): corrígela")
        return None
    # Art. I (revisión de la rama, I1): un intervalo RR de 0 ms o negativo no existe. El lienzo ya no lo dibujaba, pero
    # SDNN, RMSSD y pNN50 mostraban cifras, cinco ceros hacían reventar el guardado (60000 / media NN) y un RR negativo
    # escribía una FC negativa al gemelo. Se rechaza aquí, en la entrada, como un «nan».
    not_positive = 0 if rr_ms is None else int(np.count_nonzero(rr_ms <= 0))
    if not_positive:
        render_no_data("una serie RR válida", f"tiene {not_positive} "
                       f"{'valor que no es un número positivo' if not_positive == 1 else 'valores que no son números positivos'} "
                       "(cero o negativo) y un intervalo RR dura más de 0 ms: corrígela")
        return None

    if rr_ms is None or len(rr_ms) < 5:
        render_error_state('RR series insuficiente -- provee más latidos o usa la fuente de simulación.')
        return None
    return RRSeries(rr_ms=rr_ms, source=source, rsa_signals=rsa_signals, rsa_params=rsa_params,
                    r_peak_times_s=r_peak_times_s)


# ── Lienzo y «medir un tramo» (identidad v2, fase 3, tarea 6; docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 4 y §8.5) ────
# La serie RR no tiene muestreo uniforme: cada intervalo va en el momento en que termina. El tramo usa las MISMAS
# fórmulas que la página (`time_domain`) sobre los intervalos cuyo final cae en [a, b). Ningún número, umbral ni juicio
# nuevo.
TRAMO_HOW = (
    "**Medir un tramo.** Arrastra sobre el lienzo con el ratón o mueve el control «Tramo a medir (s)». Entran los "
    "intervalos RR que terminan dentro del tramo; de ellos se calculan la media NN, la SDNN, la RMSSD y el pNN50 con "
    "las mismas fórmulas que la serie completa. Con menos de 2 intervalos dice «sin dato»."
)
_MIN_INTERVALS = 2          # con menos, la desviación estándar y las diferencias sucesivas no están definidas
_TIME_ROWS = (("Media NN", "mean_nn", "ms"), ("SDNN", "sdnn", "ms"), ("RMSSD", "rmssd", "ms"), ("pNN50", "pnn50", "%"))


def time_domain(rr_ms: np.ndarray) -> dict:
    """Las fórmulas del dominio temporal (las de siempre de `tiempo`): sdnn, rmssd y mean_nn en ms, pnn50 en %."""
    diffs = np.diff(rr_ms)
    sdnn = float(np.std(rr_ms, ddof=1))
    rmssd = float(np.sqrt(np.mean(diffs**2))) if len(diffs) > 0 else 0.0
    pnn50 = float(np.sum(np.abs(diffs) > 50) / max(1, len(diffs)) * 100)
    mean_nn = float(np.mean(rr_ms))
    return {"sdnn": sdnn, "rmssd": rmssd, "pnn50": pnn50, "mean_nn": mean_nn}


def _end_times(rr_ms: np.ndarray) -> np.ndarray:
    """El instante (s) en que termina cada intervalo, desde el inicio de la serie."""
    return np.cumsum(np.asarray(rr_ms, dtype=float)) / 1000.0


def drawable(rr_ms: np.ndarray) -> bool:
    """Se puede ubicar en el tiempo: hay intervalos y todos son números positivos. Con uno que no lo es (cero o negativo
    en la serie manual; `rr_source` ya rechaza los no finitos y los que no son positivos, así que esto es la barandilla de
    quien llame sin pasar por ella) no se sabe cuándo termina cada intervalo siguiente."""
    rr_ms = np.asarray(rr_ms, dtype=float)
    return bool(rr_ms.size) and bool(np.isfinite(rr_ms).all()) and bool((rr_ms > 0).all())


def tramo_duration(rr_ms: np.ndarray) -> float:
    """El final del lienzo y del control: la centésima siguiente al último intervalo, para que el tramo [a, b) pueda
    incluirlo."""
    return (math.floor(float(_end_times(rr_ms)[-1]) * 100 + 1e-6) + 1) / 100.0


def canvas_spec_hrv(rr_ms: np.ndarray, tramo=None) -> dict:
    """La serie RR como un canal en ms sobre el papel neutro (regla 4), con «Corazón» escrito."""
    rr_ms = np.asarray(rr_ms, dtype=float)
    channel = CanvasChannel("Intervalo RR", rr_ms, None, "ms", times=_end_times(rr_ms), end=tramo_duration(rr_ms))
    # Título y escala cortos: a 390 px cada uno cabe en una línea y la señal aparece antes de 1.5 pantallas.
    scale = CanvasScale(None, None, "ms · escala propia · tiempo al final de cada intervalo")
    return canvas_spec([channel], system=None, scale=scale, caption="Corazón · intervalos RR", tramo=tramo,
                       min_px_per_s=HRV_MIN_PX_PER_S)


# Identidad v2, fase 3, tarea 7: a 390 px los 240 s de la serie eran una banda. Con 3 px por segundo cada ciclo de la
# respiración (4 s a 15 rpm) ocupa unos 12 px; a lo angosto el papel se desliza y lo dice. Elección de dibujo.
HRV_MIN_PX_PER_S = 3.0


def tramo_rows(rr_ms: np.ndarray, tramo) -> List[TramoRow]:
    """Las lecturas del tramo [a, b): su duración y el dominio temporal de los intervalos que terminan dentro. Con menos
    de 2 no se calcula: cada fila dice «sin dato» con su motivo."""
    trozo, _ = segment_by_time(rr_ms, _end_times(rr_ms), tramo)
    values, reason = None, None
    if trozo.size < _MIN_INTERVALS:
        reason = (f"el tramo tiene {trozo.size} intervalo{'' if trozo.size == 1 else 's'} RR y las fórmulas del "
                  f"dominio temporal necesitan al menos {_MIN_INTERVALS}")
    else:
        values = time_domain(trozo)
    # De las filas comunes solo va la duración: una serie que se dibuja no tiene valores que falten.
    return filas_base(tramo, 0)[:1] + [
        TramoRow(label, None if values is None else f"{values[key]:.1f}", unit, BADGES.MEASURED, reason)
        for label, key, unit in _TIME_ROWS
    ]


def tacograma(ctx: InstrumentContext, series: RRSeries) -> InstrumentResult:
    """Instrumento primero (2026-12-23): la señal de este laboratorio, la serie RR que ya se analiza, en el lienzo (cada
    intervalo en el momento en que termina), el tramo y sus lecturas. Un arrastre repite la ejecución desde el control
    del tramo: nada costoso ni con efecto va antes de él. `values`: n (intervalos dibujados)."""
    rr_ms = np.asarray(series.rr_ms, dtype=float)
    if not drawable(rr_ms):
        render_no_data("Trazo de la serie RR", "hay intervalos que no son números positivos: no se sabe cuándo "
                                               "termina cada intervalo siguiente.")
        return InstrumentResult(values={})
    duration = tramo_duration(rr_ms)
    # La clave lleva la fuente y la serie: otra serie no hereda el tramo.
    crc = zlib.crc32(series.source.encode("utf-8") + np.ascontiguousarray(rr_ms).tobytes())
    key = ctx.k(f"hrv_tramo_{crc:08x}")
    dragged = render_signal_canvas(canvas_spec_hrv(rr_ms, tramo_vigente(key, duration)), key=ctx.k("hrv_lienzo"))
    tramo = tramo_control(duration, key=key, canvas_tramo=dragged, ambito="la serie")
    render_tramo(tramo_rows(rr_ms, tramo), key=ctx.k("bc_hrv_tramo"))
    st.caption(TRAMO_HOW)
    return InstrumentResult(values={"n": float(rr_ms.size)})


def tiempo(ctx: InstrumentContext, series: RRSeries) -> InstrumentResult:
    """Dominio temporal. `values`: sdnn, rmssd, pnn50 y mean_nn (ms, ms, %, ms)."""
    values = time_domain(series.rr_ms)
    sdnn, rmssd, pnn50, mean_nn = values["sdnn"], values["rmssd"], values["pnn50"], values["mean_nn"]

    # Pulido profesional (2026-11-16, Art. I): las capas de «¿Qué significa…?» de SDNN/RMSSD/pNN50 no tenían fuente
    # («Indicador general de variabilidad autonómica», «Bajos valores asociados a mayor riesgo cardiovascular»...) y
    # no hay tema firmado de HRV: se retiran. Queda la definición de cada cálculo (método, no una afirmación clínica).
    # Teoría citada 2 (2026-11-17): «¿Qué significa…?» con la línea firmada de B2 de cada valor ([SG2017]).
    from app.supermodules.learn_theory import SIGNED_HRV_PNN50, SIGNED_HRV_RMSSD, SIGNED_HRV_SDNN

    # Instrumento primero (2026-12-23): las tres lecturas en una fila (se apilan a ≤ 960 px, `bc_stack_*`).
    with st.container(key=ctx.k('bc_stack_hrv_time')):
        c1, c2, c3 = st.columns(3, gap="large")
        with c1:
            render_metric_explained('SDNN', f'{sdnn:.1f}', unit='ms', topic=SIGNED_HRV_SDNN)
        with c2:
            render_metric_explained('RMSSD', f'{rmssd:.1f}', unit='ms', topic=SIGNED_HRV_RMSSD)
        with c3:
            render_metric_explained('pNN50', f'{pnn50:.1f}', unit='%', topic=SIGNED_HRV_PNN50)
    st.caption('Cómo se calcula: SDNN = desviación estándar de los intervalos NN; RMSSD = raíz cuadrática media de las '
               'diferencias sucesivas entre intervalos NN; pNN50 = porcentaje de diferencias sucesivas mayores de 50 ms.')
    return InstrumentResult(values={"sdnn": sdnn, "rmssd": rmssd, "pnn50": pnn50, "mean_nn": mean_nn})


def frecuencia(ctx: InstrumentContext, series: RRSeries) -> InstrumentResult:
    """Espectro de la serie RR. `values`: lf y hf cuando el espectro se pudo calcular; vacío si no."""
    from app.supermodules.learn_theory import LF_HF_DISCUSSED, LF_HF_LABEL

    rr_ms = series.rr_ms
    lf_power = hf_power = None
    try:
        # Sub-arco RSA: el cálculo en línea se movió a `rr_spectrum()` (compartido con
        # la RSA). Antes usaba `np.trapz`, que numpy 2.x ya no tiene -- el espectro
        # fallaba siempre y el `except` culpaba a scipy.
        f, pxx = rr_spectrum(rr_ms)
        lf_power = band_power(f, pxx, LF_BAND_HZ)
        hf_power = band_power(f, pxx, HF_BAND_HZ)
        lf_hf = lf_power / hf_power if hf_power > 0 else None
        st.markdown('### Vista Investigación — Espectro HRV')
        if PLOTLY_OK:
            fig = PLOTLY_GO.Figure()
            fig.add_trace(PLOTLY_GO.Scatter(x=f, y=pxx, mode='lines', name='PSD'))
            fig.update_layout(height=320, xaxis_title='Hz', yaxis_title='Potencia')
            st.plotly_chart(fig, use_container_width=True, key=ctx.auto_key('hrv_spectrum'))
        else:
            st.line_chart(pxx)
        # Teoría citada 2, B3 (decisión de Luis): la razón va rotulada «interpretación discutida» con [B2013].
        lf_hf_txt = f'{lf_hf:.2f}' if lf_hf is not None else 'no disponible (potencia HF nula)'
        st.write(f'LF: {lf_power:.3f} — HF: {hf_power:.3f} — {LF_HF_LABEL} [B2013]: {lf_hf_txt}')
        st.caption(LF_HF_DISCUSSED)
    except ValueError as exc:
        st.info(f'No se pudo calcular el espectro HRV con esta serie RR: {exc}')
        # Como antes de la T2: si las bandas ya estaban calculadas, siguen valiendo (el narrador las recibía).
        if lf_power is None or hf_power is None:
            return InstrumentResult()
    return InstrumentResult(values={"lf": float(lf_power), "hf": float(hf_power)})


def rsa(ctx: InstrumentContext, series: RRSeries) -> InstrumentResult:
    """RSA. Con la fuente manual no hay respiración simultánea: el panel declina con motivo."""
    r_peak_times_s = series.r_peak_times_s
    if r_peak_times_s is None:
        r_peak_times_s = np.concatenate([[0.0], np.cumsum(series.rr_ms) / 1000.0])
    rsa_signals = series.rsa_signals
    rsa_panel.render_rsa_panel(
        detect_rsa(r_peak_times_s, rsa_signals.respiration if rsa_signals is not None else None, rsa_panel.ECG_FS_HZ),
        rsa_signals, series.rsa_params, key=ctx.auto_key('hrv_rsa_chart'), decorated=not ctx.in_station,
    )
    return InstrumentResult()


def no_lineal(ctx: InstrumentContext, series: RRSeries) -> InstrumentResult:
    hrv_nonlinear_panel.render_nonlinear_panel(series.rr_ms, key=ctx.auto_key('hrv_poincare'))
    return InstrumentResult()


def guardar(ctx: InstrumentContext, series: RRSeries, sdnn: float, mean_nn: float) -> InstrumentResult:
    """Segundo lab de la integración estrecha (2026-08-24, Capa 2 Fase 2.4) --
    mismo molde que tuvo `respiratory_lab/pages.py::_render_save_to_twin()`
    (desactivada el 2026-11-05: FR/AHI no fiables), aplicado al lado cardio-únicamente. Botón explícito, nunca
    automático. Fase 3 (2026-08-30): el bootstrap manual ya no existe --
    llama a `get_active_patient_id()`/`get_active_session_factory()`
    (`app/utils/patient_session.py`), el punto único de verdad que
    reemplazó la convención de copiar `twin_shell_ups_session_factory`/
    `twin_shell_ups_patient_id` en cada lab (decisión de alcance del piloto
    de Respiratory, ahora formalizada).

    Qué escribe -- solo lo real con destino confirmado (Paso 1 del recon
    cardiovascular): `hrv` mapeado desde `sdnn`, no RMSSD -- convención YA
    documentada en el repo (el modelo de riesgo, borrado el 2026-12-02,
    decía "el UPS solo modela un 'hrv' genérico en ms -- se usa como proxy de
    SDNN"), no una decisión nueva. `heart_rate` mapeado desde `60000/mean_nn`
    -- derivado de la MISMA serie RR real, no fabricado. `rmssd`/`pnn50`/
    LF/HF no tienen slot en el schema -- no se escriben, no se fuerzan.

    Procedencia: `Provenance.SIMULACION` siempre -- ambas fuentes de este lab
    (RR manual pegado por el usuario, o RR demo generado con jitter) son
    entrada de demo/manual, nunca un sensor real verificado en el momento.
    `source_detail` incluye qué fuente (`source`) se usó.

    La raíz respiratoria (gate simétrico ya cerrado en el builder) hace su
    trabajo aquí sola: como `update_from_sensors()` solo recibe `"ecg"`, el
    dominio respiratorio del estado resultante queda vacío -- no hay pulmón
    fantasma que evitar a mano, espejo exacto de cómo Respiratory dejó
    cardiovascular vacío en su propio piloto.

    T2 (2026-11-18): antes `_render_hrv_save_to_twin()` de `app/main.py`. Con `PAGE`, la clave del botón es la de
    siempre (`hrv_lab_save_to_ups`). `saved_snapshot_id` dice qué snapshot se escribió en este rerun (o `None`)."""
    source = series.source
    st.markdown("#### Guardar estado al gemelo")
    st.caption(
        # Revisión final de la T4 (Art. I): decía «reales» con procedencia simulación, «Unified Physiological State»
        # en inglés y un botón «Sincronizar» que el gemelo ya no tiene.
        "Escribe la FC y la «hrv» (la SDNN) calculadas de la serie RR de arriba al estado fisiológico unificado (UPS) "
        "del paciente activo: el gemelo digital las mostrará con su procedencia la próxima vez que lo abras. "
        "Procedencia: simulación (serie RR simulada o pegada a mano, no un sensor real)."
    )
    if not st.button(f"{ctx.deco('💾')}Guardar estado al gemelo", key=ctx.k("hrv_lab_save_to_ups")):
        return InstrumentResult()
    from domain.physiology.state import Provenance, from_digital_twin_organism, save_state
    from app.engines.digital_twin_organism import DigitalTwinOrganism

    # Fase 3 (paciente único de sesión, 2026-08-30): ver el mismo comentario en `_render_ecg_save_to_twin()`
    # (`app/instruments/ecg_trazo.py`) -- este era el 2° de los 4 sitios que copiaban el bootstrap inline.
    session_factory = get_active_session_factory()
    patient_id = get_active_patient_id()

    heart_rate_bpm = 60000.0 / mean_nn
    organism = DigitalTwinOrganism()
    organism.update_from_sensors({
        "ecg": {
            "heart_rate": float(heart_rate_bpm),
            "hrv": float(sdnn),
        }
    })
    state = from_digital_twin_organism(
        organism, patient_id, provenance=Provenance.SIMULACION,
        source_detail=f"hrv_lab:sdnn_desde_serie_rr:fuente={source}",
    )
    with session_factory() as session:
        snapshot_id = save_state(session, state)

    st.success(f"Estado guardado al gemelo -- snapshot: {snapshot_id}")
    st.caption(
        f"cardiovascular: {len(state.cardiovascular.descriptors)} descriptores · "
        f"respiratory: {len(state.respiratory.descriptors)} descriptores "
        f"(vacío esperado -- este laboratorio no envía dato respiratorio)"
    )
    return InstrumentResult(saved_snapshot_id=snapshot_id)
