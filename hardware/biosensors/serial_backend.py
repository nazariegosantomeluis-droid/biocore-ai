"""Conexión con una placa de sensores ESP32 por USB: busca el puerto, verifica el `BIO:HELLO` y lee bloques.

Cumple el contrato de `hardware/eeg_live/backends.py` (open / read / close), así que la placa entra al mismo
servicio que el EEG en vivo: estados, búfer, procedencia y reconexión automática.

- `open()` revisa los puertos USB (primero los chips conocidos; se salta los Bluetooth), manda 'BIO?' y espera el
  handshake del sensor que se pidió. Si en un puerto hay otra cosa, dice qué: la placa de ECG, otra placa de
  sensores, MicroPython esperando órdenes (Thonny abierto) o un programa que se detuvo con un error.
- `read()` arma líneas, cuenta las muestras perdidas (saltos en `seq`: las que la placa se saltó y las del cable) y
  convierte a unidades físicas con la función del sensor (`sensors.py`). Guarda los avisos `BIO:E` de la placa.
- La procedencia es SENSOR_REAL salvo que el HELLO diga `sim=1` (una placa que se declara simulada,
  como la placa falsa de las pruebas).

Puertos y errores: los mismos ayudantes que la placa de ECG (`hardware/ecg_plugplay/ports.py`, `transport.py`).

Placa única (2026-12-07, `hardware/kit/`): si un puerto contesta con líneas etiquetadas, es la placa única de BIOCORE
(los cuatro sensores en una ESP32-S3). Se recuerda y se vuelve a listar como sus canales (`<puerto>#emg`…); cada canal
se abre con un transporte virtual que entrega las mismas tramas `BIO:` de siempre, así que la lectura no cambia.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple

import numpy as np

from hardware.ecg_plugplay.config import AcquisitionConfig
from hardware.ecg_plugplay.ports import PortError, PortInfo, candidate_ports, system_ports
from hardware.ecg_plugplay.transport import SerialTransport, Transport, TransportClosed
from hardware.eeg_live.backends import Backend, BackendError, StreamDescription
from hardware.eeg_live.devices import SENSOR_REAL, SIMULACION
from hardware.kit import expand_ports, is_kit_line, remember_kit
from hardware.kit import open_transport as kit_open_transport

from .protocol import QUERY, DataBlock, DeviceMessage, Hello, LineReader, Other, parse_line
from .sensors import BioSensor, find_sensor

PROBE_TIMEOUT_S = 2.5
READ_TIMEOUT_S = 0.01


def usb_ports() -> List[PortInfo]:
    """Puertos USB a revisar, primero los chips conocidos (CP210x, CH340, FTDI…)."""
    try:
        return candidate_ports(system_ports(), AcquisitionConfig())
    except ImportError as exc:
        raise BackendError(f'pyserial no está instalado ({exc}). Instálalo con «pip install pyserial».') from exc


def open_serial_transport(port: PortInfo) -> Transport:
    return SerialTransport(port, AcquisitionConfig())       # 115200 baudios, sin reiniciar la placa


def explain_probe(port: str, seen: set, sensor: BioSensor, timeout_s: float) -> str:
    """Por qué un puerto no resultó ser la placa del sensor pedido."""
    if 'ecg' in seen:
        return f'{port} es la placa de ECG de BIOCORE: úsala en el Laboratorio de ECG.'
    if 'repl' in seen or 'banner' in seen:
        return (f'En {port} hay MicroPython esperando órdenes («>>>»): el firmware no está corriendo. Guarda el '
                'archivo como main.py en la placa, cierra Thonny y presiona EN.')
    if 'traceback' in seen:
        return f'El programa de la placa en {port} se detuvo con un error: ábrela en Thonny para leerlo.'
    return f'{port} no respondió como una placa de {sensor.key.upper()} de BIOCORE en {timeout_s:.1f} s.'


class SerialBioBackend(Backend):
    """Una placa ESP32 de BIOCORE con el sensor `sensor`, por USB (o por el simulador, con los mismos pasos)."""

    def __init__(self, sensor: BioSensor, list_ports: Optional[Callable[[], List[PortInfo]]] = None,
                 open_transport: Optional[Callable[[PortInfo], Transport]] = None,
                 probe_timeout_s: float = PROBE_TIMEOUT_S, clock: Callable[[], float] = time.monotonic) -> None:
        self.sensor = sensor
        self._list_ports = list_ports or usb_ports
        self._open_transport = open_transport or open_serial_transport
        self.probe_timeout_s = probe_timeout_s
        self._clock = clock
        self._transport: Optional[Transport] = None
        self._reader = LineReader()
        self._hello: Optional[Hello] = None
        self._next_seq: Optional[int] = None
        self._next_index = 0
        # Índice de placa de cada muestra del último `read()` (sigue a `seq`; sin `seq`, cuenta corrida). Lo usa la
        # sincronía entre placas (`hardware/sync/`, 2026-12-03): el anillo del servicio es continuo aunque se pierdan
        # muestras, y aquí queda el salto.
        self.last_indices = np.zeros(0, dtype=np.int64)
        self._port = ''
        self.lost_in_transit = 0
        self.messages: Deque[str] = deque(maxlen=5)
        self._kit_found = False

    # ------------------------------------------------------------ apertura
    def open(self) -> StreamDescription:
        self._kit_found = False
        reasons: List[str] = []
        for _ in range(2):          # la segunda vuelta solo si en la primera apareció una placa única
            ports = expand_ports(self._list_ports())
            if not ports:
                raise BackendError('No hay ninguna placa conectada por USB. Conecta la ESP32 con un cable que '
                                   'transmita datos (algunos solo cargan).')
            reasons = []
            found = self._open_first(ports, reasons)
            if found is not None:
                return found
            if not self._kit_found:
                break
            self._kit_found = False
        raise BackendError(' '.join(reasons))

    def _open_first(self, ports: List[PortInfo], reasons: List[str]) -> Optional[StreamDescription]:
        for port in ports:
            try:
                transport = kit_open_transport(port, self._open_transport)
            except PortError as exc:
                reasons.append(exc.message)
                continue
            except Exception as exc:
                reasons.append(f'No se pudo abrir {port.device}: {exc}')
                continue
            hello, why = self._probe(transport, port.device)
            if hello is None:
                try:
                    transport.close()
                except Exception:
                    pass
                reasons.append(why)
                continue
            return self._accept(transport, port.device, hello)
        return None

    def _probe(self, transport: Transport, device: str) -> Tuple[Optional[Hello], str]:
        reader = LineReader()
        seen: set = set()
        deadline = self._clock() + self.probe_timeout_s
        last_query = -1e9
        try:
            while self._clock() < deadline:
                if self._clock() - last_query >= 1.0:
                    transport.write(QUERY)
                    last_query = self._clock()
                for line in reader.feed(transport.read(0.05)):
                    if is_kit_line(line):
                        remember_kit(device)
                        self._kit_found = True
                        return None, (f'{device} es la placa única de BIOCORE (los cuatro sensores en una ESP32-S3): '
                                      'se lee por sus canales.')
                    frame = parse_line(line)
                    if isinstance(frame, Hello):
                        if frame.sensor == self.sensor.key:
                            self._reader = reader            # conserva lo que ya llegó después del HELLO
                            return frame, ''
                        other = find_sensor(frame.sensor)
                        nombre = other.name if other else f'«{frame.sensor or "?"}»'
                        return None, f'{device} es una placa de {nombre}, no de {self.sensor.key.upper()}.'
                    if isinstance(frame, Other):
                        seen.add(frame.kind)
        except TransportClosed as exc:
            return None, f'{device} se desconectó mientras se verificaba ({exc}).'
        return None, explain_probe(device, seen, self.sensor, self.probe_timeout_s)

    def _accept(self, transport: Transport, device: str, hello: Hello) -> StreamDescription:
        fs = hello.fs
        if not fs or fs <= 0:
            transport.close()
            raise BackendError(f'La placa en {device} no dice su frecuencia de muestreo (fs) en el HELLO.')
        channels = hello.channels or self.sensor.channels
        if len(channels) != len(self.sensor.channels):
            transport.close()
            raise BackendError(f'La placa en {device} manda {len(channels)} canales y el sensor '
                               f'{self.sensor.key.upper()} usa {len(self.sensor.channels)}.')
        self._transport, self._hello, self._port = transport, hello, device
        self._next_seq = None
        self._next_index = 0
        self.last_indices = np.zeros(0, dtype=np.int64)
        provenance = SIMULACION if hello.simulated else SENSOR_REAL
        unit_note = f'{self.sensor.unit_label}, convertidos de «{hello.unit or "?"}» con los datos del HELLO.'
        detail = f'placa {self.sensor.key.upper()} en {device} (firmware {hello.firmware})'
        return StreamDescription(tuple(self.sensor.channels), float(fs), detail, unit_note, provenance)

    # ------------------------------------------------------------ lectura
    def read(self) -> np.ndarray:
        if self._transport is None or self._hello is None:
            raise BackendError('La placa no está abierta.')
        try:
            data = self._transport.read(READ_TIMEOUT_S)
        except TransportClosed as exc:
            raise BackendError(str(exc)) from exc
        width = len(self.sensor.channels)
        samples: List[Tuple[float, ...]] = []
        indices: List[np.ndarray] = []
        for line in self._reader.feed(data):
            frame = parse_line(line)
            if isinstance(frame, DataBlock):
                if len(frame.samples[0]) != width:
                    continue
                if frame.seq is not None:
                    if self._next_seq is not None and frame.seq > self._next_seq:
                        self.lost_in_transit += frame.seq - self._next_seq
                    self._next_seq = frame.seq + len(frame.samples)
                start = self._next_index if frame.seq is None else frame.seq
                indices.append(np.arange(start, start + len(frame.samples), dtype=np.int64))
                self._next_index = start + len(frame.samples)
                samples.extend(frame.samples)
            elif isinstance(frame, Hello):
                if frame.sensor != self.sensor.key:
                    raise BackendError(f'La placa en {self._port} ahora dice ser de «{frame.sensor}».')
                if frame.fs and self._hello.fs and frame.fs != self._hello.fs:
                    raise BackendError(f'La placa cambió de frecuencia de muestreo ({self._hello.fs:g} → '
                                       f'{frame.fs:g} Hz); se vuelve a abrir.')
                self._hello = frame
            elif isinstance(frame, DeviceMessage):
                self.messages.append(frame.text)
        if not samples:
            self.last_indices = np.zeros(0, dtype=np.int64)
            return np.zeros((width, 0))
        self.last_indices = np.concatenate(indices)
        return self.sensor.convert(np.asarray(samples, dtype=float).T, self._hello)

    def close(self) -> None:
        transport, self._transport = self._transport, None
        if transport is not None:
            try:
                transport.close()
            except Exception:
                pass

    def status(self) -> Dict[str, object]:
        """Contadores para la interfaz.

        `perdidas` son los saltos de `seq` en esta conexión: ya incluyen las muestras que la placa se saltó por
        atrasarse y las que se perdieron en el cable. Lo que dice el HELLO (`tarde`, `perdidas`) se cuenta desde que
        arrancó la placa y llega cada 2 s, así que es informativo y no se suma (sumarlo contaba dos veces lo mismo).
        """
        hello = self._hello
        return {
            'firmware': hello.firmware if hello else None,
            'perdidas': self.lost_in_transit,
            'tarde_desde_el_arranque': int(hello.number('tarde') or 0) if hello else 0,
            'perdidas_desde_el_arranque': int(hello.number('perdidas') or 0) if hello else 0,
            'avisos': list(self.messages),
        }
