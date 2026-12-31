"""Lo propio del EMG Muscle Lab con la placa ESP32 + MyoWare 2.0 (2026-11-14).

- `render_emg_source()`: la fuente «Sensor en vivo (ESP32 + MyoWare)». Reemplaza la rama «Live Hardware», que sin
  datos de hardware caía en silencio a la señal demo («usando demo mientras se conecta») y usaba un lector
  (`hardware/emg_stream.py`) sin firmware en el repo. Aquí sin placa transmitiendo no hay análisis.
- `twin_provenance()` / `save_blocker()`: SENSOR_REAL solo con la placa real transmitiendo y sin avisos de calidad.
- `render_emg_tutorial()`: la vista «Sensor en vivo (tutorial)», con una práctica que pasa por el mismo protocolo,
  el mismo servicio y el mismo analizador que la placa real.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple

import numpy as np
import streamlit as st

from app.supermodules.biosensors.source import BoardSignal, render_board_source
from app.supermodules.biosensors.tutorial import render_sensor_tutorial
from domain.physiology.state import Provenance
from hardware.biosensors import EMG
from hardware.biosensors.quality import ISSUE_TEXT, emg_quality, prepare, rms_mv
from hardware.eeg_live.devices import SENSOR_REAL

try:
    from src.signals.emg import EmgAnalyzer
except ImportError:                       # el tutorial no depende del analizador
    EmgAnalyzer = None

SOURCE_LABEL = 'Sensor en vivo (ESP32 + MyoWare)'
TUTORIAL_VIEW = 'Sensor en vivo (tutorial)'
MIN_SECONDS = 2.0

ORIGIN_TABLE = [
    ('RMS del EMG', 'Raíz cuadrática media de la señal entre 20 y 450 Hz (la banda de `EmgAnalyzer`), en mV',
     'Cálculo estándar; los mV son aproximados (ganancia del sensor y ADC sin calibrar)'),
    ('Frecuencia mediana (MDF)', '`EmgAnalyzer`: espectro de Welch de la señal filtrada', 'Cálculo estándar; no se ha '
                                                                                          'validado con placas reales'),
    ('«Activación muscular» del laboratorio', 'Cociente entre el promedio y el pico del EMG rectificado',
     'No es %MVC: no mide cuánto contraes'),
    ('Avisos de calidad', 'Comprobaciones del equipo: señal pegada al límite, plana o con zumbido de la red',
     'Solo avisan si la señal sirve; no son un juicio clínico'),
]
INTRO = (
    'Con un MyoWare 2.0 y una ESP32 puedes ver tu propio EMG de superficie en el Laboratorio de EMG: la señal, su RMS y su '
    'frecuencia mediana. Sigue los pasos en orden.'
)


@dataclass
class EmgLive:
    signal: np.ndarray            # mV en la piel, sin media y sin red
    fs: float
    label: str
    provenance: str
    issues: Tuple[str, ...]
    rms_mv: Optional[float]
    # Revisión de la rama de la fase 3 (I3): el laboratorio deja fija la ventana que analiza; los avisos de muestras
    # perdidas al leerla (`notices`), los de calidad (`issues`) y la hora a la que la tomó (`read_at`) viajan con ella
    # y los dibuja el instrumento con la ventana que se ve.
    notices: Tuple[str, ...] = ()
    read_at: Optional[datetime] = None


# ---------------------------------------------------------------- fuente del laboratorio
def render_emg_source(duration_s: float) -> Optional[EmgLive]:
    board = render_board_source(EMG, duration_s, 'emglab_live', MIN_SECONDS,
                                tutorial_hint=f'¿Primera vez? Elige la vista «{TUTORIAL_VIEW}».', defer_notices=True)
    if board is None:
        return None
    return _emg_live(board)


def _emg_live(board: BoardSignal) -> EmgLive:
    raw = board.data[0]
    issues = emg_quality(raw, board.fs, board.mains_hz)      # los dibuja el instrumento con la ventana que se ve
    signal = prepare(raw, board.fs, board.mains_hz)
    return EmgLive(signal, board.fs, board.label, board.provenance, issues, rms_mv(signal, board.fs),
                   board.notices)


def twin_provenance(live: Optional[EmgLive]) -> Tuple[Provenance, str]:
    if live is None:
        return Provenance.SIMULACION, 'Procedencia: simulación (señal generada o archivo cargado, no un sensor en vivo).'
    if live.provenance == SENSOR_REAL:
        return Provenance.SENSOR_REAL, f'Procedencia: SENSOR_REAL ({live.label}, mandando datos en este momento).'
    return Provenance.SIMULACION, f'Procedencia: simulación ({live.label}).'


def save_blocker(live: Optional[EmgLive]) -> Optional[str]:
    if live is None or not live.issues:
        return None
    return 'la señal en vivo tiene avisos de calidad: ' + ' '.join(ISSUE_TEXT[i] for i in live.issues)


def render_emg_tutorial() -> None:
    render_sensor_tutorial(EMG, TUTORIAL_VIEW, 'emglab_tutorial', INTRO, ORIGIN_TABLE, 'MyoWare 2.0')
