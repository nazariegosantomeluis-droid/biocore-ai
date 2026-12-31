"""Fuente «sensor en vivo» genérica de la barra lateral, para cualquier sensor de la placa ESP32 (2026-11-14).

La placa real por USB (la busca sola en los puertos). La práctica con una placa simulada se retiró el 2026-12-03
(validación de simulaciones: imitaba un flujo de datos, no fisiología, y guardaba al gemelo como simulación). Muestra el
estado, el motivo cuando no hay señal, la procedencia y las muestras perdidas. Sin señal en vivo devuelve None y la
página lo dice: no hay señal de respaldo (Art. I).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import numpy as np
import streamlit as st

from app.utils.legal import own_signals_consent

from app.supermodules.biosensors import live_service
from hardware.biosensors import BioSensor
from hardware.eeg_live.devices import SENSOR_REAL, SIMULACION

MAINS_OPTIONS = {'60 Hz (México)': 60.0, '50 Hz (Europa)': 50.0, 'Sin filtro': None}
STATE_ICONS = {'transmitiendo': '🟢', 'conectando': '🟡', 'sin datos': '🟠', 'sin conexión': '🔴', 'detenido': '⚪'}
PROVENANCE_TEXT = {
    SENSOR_REAL: 'PROCEDENCIA: SENSOR_REAL — {detail}, mandando datos ahora mismo.',
    SIMULACION: 'PROCEDENCIA: SIMULACIÓN — {detail}; no es un sensor.',
}
LOSS_WARNING_FRACTION = 0.9


@dataclass
class BoardSignal:
    """Los últimos segundos de la placa, en unidades físicas, y de dónde salen."""

    data: np.ndarray                 # (canales, muestras)
    fs: float
    label: str
    provenance: str
    detail: str
    mains_hz: Optional[float]
    status: Dict[str, object] = field(default_factory=dict)
    # Los avisos de muestras perdidas de ESTA lectura, cuando quien llama los dibuja con su ventana (`defer_notices`).
    notices: Tuple[str, ...] = ()


def state_line(snap) -> str:
    return f"{STATE_ICONS.get(snap['state'], '⚪')} **{snap['state'].capitalize()}** — {snap['message']}"


def render_board_source(sensor: BioSensor, duration_s: float, prefix: str, min_seconds: float, tutorial_hint: str = '',
                        mains_filter: bool = True, panel=None, defer_notices: bool = False) -> Optional[BoardSignal]:
    """Controles en `panel` (desde el 2026-12-09, en la página junto a la señal; sin él, un contenedor donde se llama).
    Devuelve los últimos `duration_s` (desde `min_seconds`) o None.

    `mains_filter=False` quita el control del filtro de la red: el pulso por luz (100 Hz, por debajo de la red) y la
    temperatura (1 Hz) no lo usan.

    `defer_notices=True` (revisión de la rama de la fase 3, I3): los avisos de muestras perdidas no se dibujan aquí,
    van en `BoardSignal.notices`. El EMG deja fija la ventana que analiza y los dibuja con ella."""
    sb = panel if panel is not None else st.container()
    sb.markdown('### Sensor en vivo')
    sb.caption(sensor.connection + (f' {tutorial_hint}' if tutorial_hint else ''))
    # D1 (2026-11-17): el consentimiento para medir las propias señales (`app/utils/legal.py`).
    if not own_signals_consent(sb):
        return None
    service = live_service.get_board_service(sensor.key)
    mains_hz = None
    if mains_filter:
        mains_hz = MAINS_OPTIONS[sb.radio('Filtro de la red eléctrica', list(MAINS_OPTIONS), key=f'{prefix}_mains',
                                          help='Quita el zumbido de los aparatos y contactos cercanos (filtro notch).')]
    if service.is_running:
        if sb.button('⏹ Soltar el puerto', key=f'{prefix}_stop'):
            service.stop()
            st.rerun()
    elif sb.button('▶ Buscar la placa', key=f'{prefix}_start'):
        service.start()
        st.rerun()
    sb.button('🔄 Leer los últimos segundos', key=f'{prefix}_refresh')

    snap = service.snapshot(seconds=duration_s)
    if not service.is_running and snap['state'] == 'detenido':
        st.info('Sensor en vivo: pulsa «▶ Buscar la placa» en la barra lateral. Sin placa no hay '
                'señal que analizar: no se usa una señal de respaldo.')
        return None
    sb.markdown(state_line(snap))
    if snap['state'] != 'transmitiendo':
        if snap['warnings']:
            sb.warning('Último aviso: ' + snap['warnings'][-1])
        st.info(f"Sin señal en vivo ({snap['state']}): {snap['message']} No se analiza nada mientras tanto.")
        return None
    if snap['seconds_available'] < min_seconds:
        st.info(f"Juntando señal: {snap['seconds_available']:.0f} de {min_seconds:.0f} s. Pulsa «🔄 Leer los últimos "
                "segundos» en un momento.")
        return None
    fs = float(snap['fs'])
    status = snap.get('backend_status') or {}
    notices = []
    lost = int(status.get('perdidas', 0))
    if lost:
        notices.append(f'Se han perdido {lost} muestras en esta conexión (porque la placa se atrasó o en el cable). El '
                       'análisis trata la señal como continua.')
    eff = snap['effective_fs']
    if eff is not None and eff < LOSS_WARNING_FRACTION * fs:
        notices.append(f'Llegan {eff:.0f} muestras por segundo de {fs:.0f}.')
    if not defer_notices:
        for text in notices:
            sb.warning(text)
    for aviso in status.get('avisos', []):
        sb.caption(f'La placa dice: {aviso}')
    provenance = snap['provenance']
    (sb.success if provenance == SENSOR_REAL else sb.warning)(PROVENANCE_TEXT[provenance].format(detail=snap['detail']))
    sb.caption('Unidades: ' + snap['unit_note'])
    label = f"{snap['detail']} ({'SENSOR_REAL' if provenance == SENSOR_REAL else 'SIMULACIÓN'})"
    return BoardSignal(snap['data'], fs, label, provenance, snap['detail'], mains_hz, status,
                       tuple(notices) if defer_notices else ())
