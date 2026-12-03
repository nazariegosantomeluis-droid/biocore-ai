"""Servicio de la placa de sensores ESP32 (2026-11-14), uno por sensor.

Es `st.cache_resource` (uno por proceso, es decir, por persona: BIOCORE corre en la computadora de cada quien), como
`app/supermodules/ecg_live/service.py`. La práctica con una placa simulada se retiró el 2026-12-03 (validación de
simulaciones); las pruebas usan una placa falsa (`tests/fake_bio_board.py`) por el mismo camino que la real.
"""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from hardware.biosensors import SerialBioBackend, get_sensor
from hardware.eeg_live import EegLiveService, LiveConfig

# La temperatura llega una vez por segundo y se mira en minutos: búfer de 15 min y ventana de 30 s para estimar cuántas
# muestras llegan por segundo (con 5 s, una lectura de más o de menos parecería una pérdida de 20 %).
SENSOR_CONFIG = {'temp': dict(buffer_seconds=900.0, rate_window_s=30.0)}


def live_config(sensor_key: str) -> LiveConfig:
    return replace(LiveConfig(), **SENSOR_CONFIG.get(sensor_key, {}))


def make_board_service(sensor_key: str, **backend_kwargs) -> EegLiveService:
    """El servicio de un sensor. `backend_kwargs` pasa `list_ports`/`open_transport` al backend (las pruebas)."""
    sensor = get_sensor(sensor_key)
    return EegLiveService(sensor, lambda: SerialBioBackend(sensor, **backend_kwargs), live_config(sensor_key),
                          key=f'placa:{sensor_key}')


@st.cache_resource
def get_board_service(sensor_key: str) -> EegLiveService:
    return make_board_service(sensor_key)
