"""Reparto de las líneas de la placa única entre los lectores de cada sensor (2026-12-07).

Un puerto serial solo se puede abrir una vez, pero cada sensor tiene su propio lector (el servicio del ECG y un
`SerialBioBackend` por sensor), cada uno en su hilo. El concentrador (`KitHub`) abre el puerto real una sola vez,
arma las líneas, quita la etiqueta de canal y guarda cada trama en el búfer de su canal. Cada lector recibe un
transporte virtual (`KitStreamTransport`) con la misma interfaz de siempre (read / write / close) y un puerto virtual
`<puerto>#<canal>` (`expand_ports`), así que no cambia nada de cómo lee, verifica el HELLO o cuenta las pérdidas.

Cómo se descubre una placa única: los sondeos de siempre mandan 'ECG?' o 'BIO?'; la placa única contesta con líneas
etiquetadas, el sondeo lo nota (`protocol.is_kit_line`), llama a `remember_kit(puerto)` y, desde ese momento, ese
puerto se lista como sus cuatro puertos virtuales. Si en ese puerto aparece después una placa de un solo sensor
(tramas sin etiqueta), se olvida y vuelve a listarse como puerto normal.

Si un lector no lee su canal, su búfer se recorta por el principio (`MAX_BUFFER_BYTES`): se pierden tramas enteras y el
salto de `seq` lo delata, como en el cable.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Sequence, Tuple

from hardware.ecg_plugplay.ports import PortInfo
from hardware.ecg_plugplay.protocol import LineReader
from hardware.ecg_plugplay.transport import Transport, TransportClosed

from .protocol import STREAMS, kit_streams, parse_kit_hello, split_tagged

VIRTUAL_SEP = '#'
ESPRESSIF_VID = 0x303A          # el USB nativo de la ESP32-S3 (lo reconoce `KNOWN_USB_IDS`)
MAX_BUFFER_BYTES = 256 * 1024   # ~20 s del EMG a 1000 muestras/s
PUMP_SLICE_S = 0.01

# Dos candados que nunca se toman uno dentro del otro en orden inverso: `_HUBS_LOCK` puede tomarse antes del candado de
# un concentrador; `_KITS_LOCK` se toma solo, sin otro dentro (lo usa `_pump`, que corre con el candado del concentrador).
_HUBS_LOCK = threading.Lock()
_KITS_LOCK = threading.Lock()
_KITS: Dict[str, Tuple[str, ...]] = {}       # puerto real → canales que anunció
_HUBS: Dict[str, 'KitHub'] = {}


class KitHub:
    """El puerto real de una placa única, repartido por canal."""

    def __init__(self, device: str, raw: Transport) -> None:
        self.device = device
        self._raw = raw
        self._lock = threading.Lock()
        self._reader = LineReader()
        self._buffers: Dict[str, bytearray] = {s: bytearray() for s in STREAMS}
        self._users = 0
        self.closed: Optional[str] = None
        self.dropped_bytes: Dict[str, int] = {s: 0 for s in STREAMS}
        self.other: Deque[str] = deque(maxlen=20)       # líneas sin etiqueta (arranque, avisos de MicroPython)
        self.single_sensor_seen = False

    # ------------------------------------------------------------ uso
    def acquire(self) -> None:
        with self._lock:
            self._users += 1

    def release(self) -> int:
        with self._lock:
            self._users -= 1
            users = self._users
            if users <= 0:
                try:
                    self._raw.close()
                except Exception:
                    pass
                self.closed = self.closed or 'cerrado'
        return users

    # ------------------------------------------------------------ lectura
    def _store(self, stream: str, inner: str) -> None:
        buf = self._buffers.setdefault(stream, bytearray())
        self.dropped_bytes.setdefault(stream, 0)
        buf += (inner + '\n').encode('utf-8', 'replace')
        if len(buf) > MAX_BUFFER_BYTES:
            cut = buf.find(b'\n', len(buf) - MAX_BUFFER_BYTES)
            cut = len(buf) if cut < 0 else cut + 1
            self.dropped_bytes[stream] += cut
            del buf[:cut]

    def _pump(self, timeout: float) -> None:
        data = self._raw.read(timeout)
        for line in self._reader.feed(data):
            parts = split_tagged(line)
            if parts is not None:
                self._store(*parts)
                continue
            params = parse_kit_hello(line)
            if params is not None:
                streams = kit_streams(params)
                if streams:
                    remember_kit(self.device, streams)
                continue
            s = line.strip()
            if s.startswith(('BIO:', 'ECG:')):
                # Tramas sin etiqueta: en este puerto hay ahora una placa de un solo sensor.
                self.single_sensor_seen = True
                forget_kit(self.device)
            elif s:
                self.other.append(s)

    def read_stream(self, stream: str, timeout: float) -> bytes:
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            with self._lock:
                if self.closed:
                    raise TransportClosed(f'{self.device}: {self.closed}')
                buf = self._buffers.setdefault(stream, bytearray())
                if not buf:
                    remaining = max(0.0, deadline - time.monotonic())
                    try:
                        self._pump(min(remaining, PUMP_SLICE_S))
                    except TransportClosed as exc:
                        self.closed = str(exc)
                        raise
                if buf:
                    out = bytes(buf)
                    buf.clear()
                    return out
            if time.monotonic() >= deadline:
                return b''

    def write(self, data: bytes) -> None:
        with self._lock:
            if self.closed:
                raise TransportClosed(f'{self.device}: {self.closed}')
            self._raw.write(data)


class KitStreamTransport(Transport):
    """El canal de un sensor dentro de la placa única, con la interfaz de un puerto propio."""

    provenance = 'SENSOR_REAL'

    def __init__(self, hub: KitHub, stream: str, port: PortInfo) -> None:
        self.hub, self.stream, self.port = hub, stream, port
        self.name = port.device
        self.label = f'placa única ({stream})'
        self._open = True

    def read(self, timeout: float) -> bytes:
        if not self._open:
            raise TransportClosed(f'{self.name} está cerrado')
        return self.hub.read_stream(self.stream, timeout)

    def write(self, data: bytes) -> None:
        if not self._open:
            raise TransportClosed(f'{self.name} está cerrado')
        self.hub.write(data)

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        if self.hub.release() <= 0:
            with _HUBS_LOCK:
                if _HUBS.get(self.hub.device) is self.hub:
                    _HUBS.pop(self.hub.device, None)


# ------------------------------------------------------------ registro de placas únicas
def remember_kit(device: str, streams: Sequence[str] = STREAMS) -> None:
    with _KITS_LOCK:
        _KITS[device] = tuple(streams) or STREAMS


def forget_kit(device: str) -> None:
    with _KITS_LOCK:
        _KITS.pop(device, None)


def forget_all() -> None:
    """Olvida todas las placas únicas y sus concentradores (para las pruebas)."""
    with _KITS_LOCK:
        _KITS.clear()
    with _HUBS_LOCK:
        hubs = list(_HUBS.values())
        _HUBS.clear()
    for hub in hubs:
        try:
            hub._raw.close()
        except Exception:
            pass


def is_kit_device(device: str) -> bool:
    with _KITS_LOCK:
        return device in _KITS


def virtual_device(device: str, stream: str) -> str:
    return f'{device}{VIRTUAL_SEP}{stream}'


def split_virtual(device: str) -> Optional[Tuple[str, str]]:
    real, sep, stream = device.rpartition(VIRTUAL_SEP)
    if not sep or stream not in STREAMS or not real:
        return None
    return real, stream


def expand_ports(ports: Sequence[PortInfo]) -> List[PortInfo]:
    """Los puertos de una placa única se listan como sus canales (`<puerto>#ecg`, `<puerto>#emg`, …)."""
    with _KITS_LOCK:
        kits = dict(_KITS)
    out: List[PortInfo] = []
    for p in ports:
        streams = kits.get(p.device)
        if not streams:
            out.append(p)
            continue
        for s in streams:
            out.append(PortInfo(virtual_device(p.device, s), f'Placa única BIOCORE (ESP32-S3) · {s}',
                                vid=p.vid if p.vid is not None else ESPRESSIF_VID, pid=p.pid, hwid=p.hwid,
                                manufacturer=p.manufacturer, serial_number=p.serial_number))
    return out


def open_transport(port: PortInfo, open_raw: Callable[[PortInfo], Transport]) -> Transport:
    """Abre un puerto: el real con `open_raw`, o un canal de una placa única a través de su concentrador."""
    parsed = split_virtual(port.device)
    if parsed is None:
        return open_raw(port)
    real, stream = parsed
    with _HUBS_LOCK:
        hub = _HUBS.get(real)
        if hub is None or hub.closed:
            raw = open_raw(PortInfo(real, port.description, port.vid, port.pid, port.hwid, port.manufacturer,
                                    port.serial_number))
            hub = KitHub(real, raw)
            _HUBS[real] = hub
        hub.acquire()
    return KitStreamTransport(hub, stream, port)
