"""Servicio de adquisición que comparte el ECG Lab.

`get_live_service()`: la placa real. Un solo servicio por proceso, porque un puerto serial no se puede abrir dos veces.
Arranca la primera vez que alguien elige la fuente «Hardware ESP32 en vivo»; después solo lo detienen o lo reanudan los
botones de la barra lateral. Es `st.cache_resource`: BIOCORE corre en la computadora de cada quien, así que «uno por
proceso» es uno por persona.

La práctica del tutorial con una placa simulada se retiró el 2026-12-03 (validación de simulaciones: su morfología era
una suma de gaussianas propia, sin validar). Las pruebas usan `tests/fake_ecg_board.py`.
"""

from __future__ import annotations

import streamlit as st

from hardware.ecg_plugplay import AcquisitionConfig, BiocoreAnalyzer, ECGAcquisitionService

FS = 250.0


@st.cache_resource
def get_live_service() -> ECGAcquisitionService:
    """Servicio de la placa real, ya buscando la placa en segundo plano."""
    return ECGAcquisitionService(AcquisitionConfig(), BiocoreAnalyzer(fs=FS)).start()
