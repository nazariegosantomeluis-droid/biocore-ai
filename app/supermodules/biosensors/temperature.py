"""Temperatura con la placa ESP32 + DS18B20, en la vista «Sensores en vivo» del Multisensor Fusion Lab (2026-11-16).

- `render_temp_measure()`: la placa real o la práctica en la barra lateral; la curva de los últimos minutos, la última
  lectura con su exactitud (±0.5 °C, hoja de datos), la tendencia del último minuto y si ya se estabilizó.
- `render_temp_tutorial()`: el tutorial del sensor, con una práctica por el mismo camino que la placa real.

No hay ninguna lectura de fiebre: la sonda mide piel, no temperatura central (Taylor 2014), y no es un termómetro
clínico. Nada se guarda al gemelo: el gemelo no tiene un campo de temperatura.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import streamlit as st

from app.supermodules.biosensors.source import BoardSignal, render_board_source
from app.supermodules.biosensors.tutorial import render_sensor_tutorial
from app.utils.design_system import render_metric_card
from hardware.biosensors import TEMP
from hardware.biosensors.quality import (MARUI_2017, STABLE_BAND_C, STABLE_WINDOW_S, TEMP_ISSUE_TEXT, TREND_WINDOW_S,
                                         is_stable, temp_quality, temp_trend, valid_temperatures)

TITLE = 'Temperatura (DS18B20)'
TUTORIAL_TITLE = 'Temperatura (DS18B20): tutorial'
WINDOW_S = 600.0                 # la curva muestra hasta 10 minutos
MIN_SECONDS = 5.0
ACCURACY = '±0.5 °C entre −10 y +85 °C (hoja de datos del DS18B20), sin calibrar contra un termómetro clínico'
NOT_SAVED = 'No se guarda al gemelo: el gemelo no tiene un campo de temperatura.'

ORIGIN_TABLE = [
    ('Temperatura', 'La última lectura del DS18B20 (12 bits: pasos de 0.0625 °C)', '±0.5 °C según la hoja de datos; '
                                                                                  'sin calibrar aquí'),
    ('Tendencia', 'Pendiente de una recta por mínimos cuadrados sobre el último minuto, en °C por minuto',
     'Cálculo estándar'),
    ('«Estable»', f'Las lecturas de los últimos {STABLE_WINDOW_S / 60:.0f} minutos caben en ±{STABLE_BAND_C:g} °C',
     'Criterio publicado de Marui et al. 2017 (para su termómetro timpánico), aplicado a la sonda'),
    ('Fiebre', 'No se evalúa', 'La sonda mide piel, no temperatura central (Taylor 2014)'),
]
INTRO = (
    'Con un DS18B20 y una ESP32 puedes ver cómo una sonda se iguala con tu piel: sube rápido al principio y cada vez '
    'más despacio. Esa espera es la primera lección de cualquier termómetro. Sigue los pasos en orden.'
)


# ---------------------------------------------------------------- curva y tarjetas
def temperature_figure(x_c: np.ndarray, fs: float, height: int = 260):
    """La curva sin forzar el eje en cero: así se ve cómo la sonda se acerca a la temperatura de la piel."""
    import plotly.graph_objects as go

    minutes = (np.arange(x_c.size) - x_c.size + 1) / fs / 60.0
    fig = go.Figure(go.Scatter(x=minutes, y=x_c, mode='lines', name='Temperatura', line=dict(width=2)))
    fig.update_layout(template='plotly_dark', height=height, showlegend=False, margin=dict(l=50, r=10, t=10, b=40),
                      xaxis_title='minutos (0 = ahora)', yaxis_title='°C, sonda')
    return fig


def render_temp_view(x_c: np.ndarray, fs: float, height: int = 260) -> None:
    issues = temp_quality(x_c)
    for issue in issues:
        st.warning(TEMP_ISSUE_TEXT[issue])
    x = valid_temperatures(x_c)
    if x.size == 0:
        st.info('Todavía no llega ninguna lectura válida.')
        return
    st.plotly_chart(temperature_figure(x, fs, height), use_container_width=True)
    trend = temp_trend(x, fs)
    cols = st.columns(3)
    with cols[0]:
        render_metric_card('Última lectura', f'{x[-1]:.2f} °C', citation=ACCURACY)
    with cols[1]:
        render_metric_card('Tendencia (último minuto)', None if trend is None else f'{trend:+.2f} °C/min',
                           unavailable_reason=f'No disponible todavía: hacen falta {TREND_WINDOW_S:.0f} s de lecturas.')
    with cols[2]:
        stable = is_stable(x, fs)
        if stable is None:
            state = f'Juntando {STABLE_WINDOW_S / 60:.0f} minutos de lecturas'
        elif stable:
            state = 'Estable'
        else:
            state = 'Todavía cambia: espera'
        # Revisión de la tanda: sin «Validado por fuente»: Marui lo usó para un termómetro timpánico, no para esta sonda.
        render_metric_card('¿Ya se puede leer?', state,
                           citation=f'±{STABLE_BAND_C:g} °C durante {STABLE_WINDOW_S / 60:.0f} min, el criterio de '
                                    f'estabilidad de un termómetro timpánico en {MARUI_2017}; aquí se aplica a la sonda '
                                    'DS18B20, que no se validó con él')


# ---------------------------------------------------------------- medición
def render_temp_measure() -> Optional[BoardSignal]:
    board = render_board_source(TEMP, WINDOW_S, 'msl_temp', MIN_SECONDS,
                                tutorial_hint='¿Primera vez? Elige «Tutorial».', mains_filter=False)
    if board is None:
        return None
    st.markdown(f'#### Últimos {board.data.shape[1] / board.fs / 60.0:.1f} min')
    render_temp_view(board.data[0], board.fs)
    st.caption('La sonda mide la temperatura de la piel donde la pongas, no la temperatura central: no la uses para '
               'decir si alguien tiene fiebre. ' + NOT_SAVED)
    return board


def render_temp_tutorial() -> None:
    render_sensor_tutorial(TEMP, TUTORIAL_TITLE, 'msl_temp_tutorial', INTRO, ORIGIN_TABLE, 'DS18B20')

