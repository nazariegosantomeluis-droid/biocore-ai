"""Placa única de BIOCORE: ECG, EMG, pulso por luz y temperatura en una sola ESP32-S3 (2026-12-07).

Una sola placa manda los cuatro sensores por un solo cable USB. Cada línea lleva la etiqueta de su canal y, después,
la misma trama de siempre (`ECG:…` o `BIO:…`), así que la computadora reparte las líneas por canal y cada servicio
(`ECGAcquisitionService`, `SerialBioBackend`) las lee como si viniera de su propia placa, sin cambiar su código de
lectura. Protocolo: `protocol.py`; reparto: `hub.py`; firmware: `firmware/biocore_s3.py`.
"""

from .hub import KitStreamTransport, expand_ports, forget_all, is_kit_device, open_transport, remember_kit
from .protocol import KIT_QUERY, STREAMS, is_kit_line, split_tagged, tag

__all__ = ['KIT_QUERY', 'STREAMS', 'KitStreamTransport', 'expand_ports', 'forget_all', 'is_kit_device',
           'is_kit_line', 'open_transport', 'remember_kit', 'split_tagged', 'tag']
