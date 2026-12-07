"""Pestaña «Sincronizados» de Fusión de sensores: varias placas a la vez, en la hora de la computadora (2026-12-03).

Diseño aprobado por Luis: `docs/evolution/06_LABORATORIO_MULTISENSOR.md`. La placa de ECG (AD8232) y las placas de
sensores (EMG, pulso por luz y temperatura, protocolo `BIO:`) corren cada una con su servicio y su reloj; aquí cada
señal se lleva a la hora de la computadora con la recta de su reloj (`hardware/sync/`, Moon 1999) y se dibujan juntas,
con los avisos de sincronía y los de calidad que ya tiene cada sensor. Nada se guarda al gemelo desde esta pestaña.

Lo que esta pestaña NO afirma (Art. I): una exactitud de alineación. La dispersión de llegada es la parte variable del
retardo; un retardo fijo distinto entre dos placas no se puede medir con el reloj de la computadora, y se dice.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional

import numpy as np
import pandas as pd
import streamlit as st

from app.utils.design_system import PALETTE, render_no_data
from app.utils.legal import own_signals_consent
from clinical.calculators import news2_reading_note
from hardware.sync.clock import CITATION as CLOCK_CITATION
from hardware.sync.timeline import AlignedStream, SyncHeuristics, align_stream

VIEW = 'Sincronizados'
PREFIX = 'msl_sync_'
SERVICES_KEY = PREFIX + 'services'          # las pruebas ponen aquí sus servicios con placas falsas
ECG_ASKED = PREFIX + 'ecg_asked'
WINDOWS_S = (5, 10, 30)
MAINS_OPTIONS = {'60 Hz (México)': 60.0, '50 Hz (Europa)': 50.0, 'Sin filtro': None}
HEURISTICS = SyncHeuristics()               # umbrales de ingeniería de la sincronía (internos; ver `timeline.py`)


@dataclass(frozen=True)
class Board:
    key: str
    name: str
    unit: str


BOARDS = (
    Board('ecg', 'ECG (AD8232)', 'mV'),
    Board('emg', 'EMG (MyoWare 2.0)', 'mV'),
    Board('ppg', 'Pulso por luz (MAX30102, infrarrojo filtrado)', 'cuentas'),
    Board('temp', 'Temperatura (DS18B20)', '°C'),
)
BOARD_BY_KEY = {b.key: b for b in BOARDS}

LIMIT_NOTE = ("Cada placa tiene su propio reloj. Aquí se alinean con el de la computadora: para cada placa se ajusta la "
              "recta que queda por debajo de todas las llegadas (" + CLOCK_CITATION + "). Eso mide su frecuencia real "
              "y la dispersión de su retardo, pero **no** un retardo fijo: si una placa tarda siempre unos "
              "milisegundos más que otra en llegar por USB, esa diferencia no se ve y no se corrige. Por eso no se "
              "da una exactitud de alineación.")
NO_SAVE_NOTE = "Esta pestaña no guarda nada al gemelo: cada sensor guarda desde su propia vista."


@dataclass
class StreamRow:
    board: Board
    state: str
    provenance: Optional[str]
    aligned: Optional[AlignedStream] = None
    quality: List[str] = field(default_factory=list)
    reading: str = ''


# ---------------------------------------------------------------- servicios
def _service(key: str, create: bool = False):
    """El servicio de una placa. El del ECG empieza a buscar su placa en cuanto se crea (`get_live_service`), así que
    solo se crea al pulsar «Buscar» (`create=True`); antes, esta pestaña no lo toca."""
    injected = st.session_state.get(SERVICES_KEY)
    if injected is not None:
        return injected.get(key)
    if key == 'ecg':
        if not create and ECG_ASKED not in st.session_state:
            return None
        st.session_state[ECG_ASKED] = True
        from app.supermodules.ecg_live.service import get_live_service

        return get_live_service()
    from app.supermodules.biosensors import live_service

    return live_service.get_board_service(key)


def _running(service) -> bool:
    return bool(service is not None and service.is_running)


# ---------------------------------------------------------------- lectura de cada placa
def _ecg_row(snap: dict, now: float, window_s: float) -> StreamRow:
    from hardware.ecg_plugplay.preprocessing import FLAG_LEADOFF, FLAG_MISSING, FLAG_SATURATED

    board = BOARD_BY_KEY['ecg']
    row = StreamRow(board, snap['state'], snap.get('provenance'))
    mv = np.asarray(snap['signal_mv'], dtype=float).copy()
    flags = np.asarray(snap['signal_flags'])
    mv[(flags & FLAG_MISSING) > 0] = np.nan
    fs = float(snap['fs'])
    tail = slice(-int(window_s * fs), None)
    if np.any(flags[tail] & FLAG_LEADOFF):
        row.quality.append(f"electrodo suelto en {np.mean((flags[tail] & FLAG_LEADOFF) > 0):.0%} de la ventana "
                           "(aviso del AD8232)")
    if np.any(flags[tail] & FLAG_SATURATED):
        row.quality.append('la señal toca el límite del ADC')
    row.aligned = align_stream('ecg', board.name, board.unit, mv, snap['signal_seq'], snap['clock_points'], fs,
                               now=now, window_s=window_s, last_data_age_s=snap.get('last_data_age_s'),
                               lost=int((snap.get('stats') or {}).get('perdidas', 0)), heuristics=HEURISTICS)
    result = snap.get('last_result')
    bpm = getattr(result, 'bpm', None) if result is not None and getattr(result, 'valid', False) else None
    if bpm is not None:
        note = news2_reading_note(pulse=bpm)
        row.reading = f"FC {bpm:.0f} lpm (última ventana válida del analizador de la placa)" + (f" · {note}" if note else "")
    return row


def _bio_row(key: str, snap: dict, now: float, window_s: float, mains_hz: Optional[float]) -> StreamRow:
    from hardware.biosensors import quality as Q

    board = BOARD_BY_KEY[key]
    row = StreamRow(board, snap['state'], snap.get('provenance'))
    data = np.asarray(snap['data'], dtype=float)
    fs = snap.get('fs')
    if fs is None or data.size == 0:
        row.aligned = None
        return row
    fs = float(fs)
    if key == 'emg':
        raw = data[0]
        values = Q.prepare(raw, fs, mains_hz) if raw.size > 15 else raw
        row.quality += [Q.ISSUE_TEXT[i] for i in Q.emg_quality(raw, fs, mains_hz)]
        rms = Q.rms_mv(raw, fs)
        if rms is not None:
            row.reading = f"RMS {rms * 1000:.0f} µV (20–450 Hz, toda la ventana)"
    elif key == 'ppg':
        from src.signals.ppg.analysis import analyze_ppg

        channels = list(snap.get('channels') or ())
        red, ir = data[channels.index('ROJO')], data[channels.index('IR')]
        analysis = analyze_ppg(red, ir, fs)
        issues = Q.ppg_quality(analysis)
        row.quality += [Q.PPG_ISSUE_TEXT[i] for i in issues]
        values = analysis.wave if analysis.wave.size == ir.size else ir
        usable = 'sin dedo' not in issues and 'saturada' not in issues
        if usable and analysis.pulse_rate_bpm is not None:
            note = news2_reading_note(pulse=analysis.pulse_rate_bpm)
            row.reading = (f"Frecuencia de pulso {analysis.pulse_rate_bpm:.0f} lpm (Elgendi 2013)"
                           + (f" · {note}" if note else ""))
    else:
        values = data[0]
        row.quality += [Q.TEMP_ISSUE_TEXT[i] for i in Q.temp_quality(values)]
        valid = Q.valid_temperatures(values)
        if valid.size:
            row.reading = f"{valid[-1]:.2f} °C (última lectura)"
    status = snap.get('backend_status') or {}
    row.aligned = align_stream(key, board.name, board.unit, values, snap['indices'], snap['clock_points'], fs,
                               now=now, window_s=window_s, last_data_age_s=snap.get('last_data_age_s'),
                               lost=int(status.get('perdidas', 0)), heuristics=HEURISTICS)
    return row


# ---------------------------------------------------------------- pantalla
def _figure(rows: List[StreamRow], window_s: float):
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    shown = [r for r in rows if r.aligned is not None and r.aligned.t_rel_s.size]
    fig = make_subplots(rows=len(shown), cols=1, shared_xaxes=True, vertical_spacing=0.04,
                        subplot_titles=[f"{r.board.name} ({r.board.unit})" for r in shown])
    for i, r in enumerate(shown, start=1):
        fig.add_trace(go.Scatter(x=r.aligned.t_rel_s, y=r.aligned.values, mode='lines', connectgaps=False,
                                 line=dict(width=1, color=PALETTE.ACCENT_ON_DARK), name=r.board.name), row=i, col=1)
    fig.update_xaxes(range=[-window_s, 0])
    fig.update_xaxes(title_text='segundos (0 = ahora, reloj de la computadora)', row=len(shown), col=1)
    fig.update_layout(template='plotly_dark', height=170 * len(shown) + 60, showlegend=False,
                      margin=dict(l=60, r=10, t=30, b=40))
    return fig


def _table(rows: List[StreamRow]) -> pd.DataFrame:
    def fmt(value, spec):
        return '—' if value is None else format(value, spec)

    out = []
    for r in rows:
        fit = r.aligned.fit if r.aligned is not None else None
        ok = fit is not None and fit.ok
        out.append({
            'Placa': r.board.name,
            'Estado': r.state,
            'Procedencia': {'SENSOR_REAL': 'Sensor real', 'SIMULACION': 'Simulación'}.get(r.provenance or '', 'sin dato'),
            'Muestras/s declaradas': fmt(fit.fs_nominal if ok else None, '.4g'),
            'Muestras/s medidas': fmt(fit.fs if ok else None, '.6g'),
            'Deriva (ppm)': fmt(fit.drift_ppm if ok else None, '+.0f'),
            'Dispersión de llegada, mediana / p95 (ms)': (f"{fit.spread_ms_median:.1f} / {fit.spread_ms_p95:.1f}"
                                                          if ok else '—'),
        })
    return pd.DataFrame(out)


def render_sync_view(now_fn: Callable[[], float] = time.monotonic) -> None:
    st.markdown('### Placas sincronizadas')
    st.caption('ECG, EMG, pulso por luz y temperatura dibujados en la misma línea de tiempo: con la placa única '
               '(los cuatro sensores en una ESP32-S3, por un solo cable) o con una placa ESP32 por sensor. La app '
               'encuentra sola cualquiera de las dos. ' + NO_SAVE_NOTE)
    if not own_signals_consent(st):
        return
    names = {b.key: b.name for b in BOARDS}
    chosen = st.multiselect('Placas', list(names), default=list(names), format_func=names.get, key=PREFIX + 'boards')
    c1, c2, c3 = st.columns(3)
    if c1.button('▶ Buscar las placas elegidas', key=PREFIX + 'start'):
        for key in chosen:
            service = _service(key, create=True)
            if service is not None and not service.is_running:
                service.start()
        st.rerun()
    if c2.button('⏹ Soltar los puertos', key=PREFIX + 'stop'):
        for key in chosen:
            service = _service(key)
            if _running(service):
                service.stop()
        st.rerun()
    c3.button('🔄 Leer los últimos segundos', key=PREFIX + 'refresh')
    window_s = float(st.select_slider('Ventana (s)', WINDOWS_S, value=10, key=PREFIX + 'window'))
    mains_hz = MAINS_OPTIONS[st.radio('Filtro de la red eléctrica (EMG)', list(MAINS_OPTIONS), horizontal=True,
                                      key=PREFIX + 'mains')]

    running = {}
    for key in chosen:
        service = _service(key)
        if _running(service):
            running[key] = service
    if not running:
        st.info('Pulsa «▶ Buscar las placas elegidas». Sin placas no hay señal: no se usa ninguna señal de respaldo.')
        return

    now = now_fn()
    rows: List[StreamRow] = []
    for key, service in running.items():
        if key == 'ecg':
            rows.append(_ecg_row(service.snapshot(), now, window_s))
        else:
            rows.append(_bio_row(key, service.snapshot(seconds=window_s + 5.0), now, window_s, mains_hz))

    if any(r.aligned is not None and r.aligned.t_rel_s.size for r in rows):
        st.plotly_chart(_figure(rows, window_s), use_container_width=True)
    else:
        render_no_data('señales alineadas', 'ninguna placa tiene todavía suficientes llegadas para ajustar su reloj')
    st.dataframe(_table(rows), use_container_width=True, hide_index=True)
    for r in rows:
        issues = list(r.aligned.issues if r.aligned is not None else ('sin alinear: todavía no llegan muestras',))
        issues += r.quality
        line = f"**{r.board.name}**" + (f" — {r.reading}" if r.reading else '')
        st.markdown(line)
        for issue in issues:
            st.warning(issue)
    st.caption(LIMIT_NOTE)
