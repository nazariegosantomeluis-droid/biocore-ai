"""Placa única de BIOCORE (2026-12-07): los cuatro sensores en una ESP32-S3, por un solo cable.

Se prueba el protocolo (etiqueta de canal + trama de siempre), el reparto por canal (`hardware/kit/hub.py`) y, de punta
a punta, el firmware `hardware/kit/firmware/biocore_s3.py` corriendo en la computadora con `machine` simulado, conectado
por un pseudo-terminal que se lee con pyserial: el servicio del ECG y los lectores de EMG, pulso y temperatura lo
encuentran solos, cada uno por su canal, sin cambiar cómo leen.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pytest

from biosensor_testkit import Max30102Double, firmware_running, wait  # noqa: E402
from hardware import kit
from hardware.biosensors import EMG, PPG, TEMP, SerialBioBackend
from hardware.ecg_plugplay.ports import PortInfo
from hardware.ecg_plugplay.transport import Transport, TransportClosed
from hardware.eeg_live.devices import SENSOR_REAL
from hardware.kit.hub import MAX_BUFFER_BYTES, KitHub, split_virtual, virtual_device
from src.signals.ppg import analyze_ppg

FIRMWARE = Path(__file__).resolve().parents[1] / 'hardware' / 'kit' / 'firmware' / 'biocore_s3.py'


@pytest.fixture(autouse=True)
def _clean_registry():
    kit.forget_all()
    yield
    kit.forget_all()


class ChunkTransport(Transport):
    """Entrega bytes en los trozos que se le den y registra lo que se le escribe."""

    def __init__(self, chunks, name='COM7'):
        self.chunks, self.written, self.closed = list(chunks), [], False
        self.name = name

    def read(self, timeout):
        if self.closed:
            raise TransportClosed('cerrado')
        return self.chunks.pop(0) if self.chunks else b''

    def write(self, data):
        self.written.append(data)

    def close(self):
        self.closed = True


# ------------------------------------------------------------ protocolo
def test_a_tagged_line_carries_the_usual_frame_untouched():
    line = kit.tag('emg', 'BIO:D,40,2048,2051')
    assert line == '@emg|BIO:D,40,2048,2051'
    assert kit.split_tagged(line) == ('emg', 'BIO:D,40,2048,2051')
    assert kit.is_kit_line(line) and kit.is_kit_line('KIT:HELLO,fw=1.0,streams=ecg;emg')
    for plain in ('BIO:D,0,1', 'ECG:HELLO,fs=250', '>>>', '@|x', 'hola'):
        assert not kit.is_kit_line(plain)


# ------------------------------------------------------------ reparto por canal
def test_the_hub_gives_each_reader_only_its_channel_even_across_broken_reads():
    stream = (b'KIT:HELLO,fw=1.0,board=esp32s3,streams=ecg;emg;ppg;temp\n@ecg|ECG:D,0,0,1,2\n@emg|BIO:D,0,5'
              b'00,501\n@ppg|BIO:D,0,1;2\nrst:0x1 (arranque)\n@temp|BIO:D,0,33.3125\n')
    raw = ChunkTransport([stream[:37], stream[37:90], stream[90:]])
    hub = KitHub('COM7', raw)
    got = {s: b'' for s in kit.STREAMS}
    for _ in range(6):
        for s in kit.STREAMS:
            got[s] += hub.read_stream(s, 0.0)
    assert got == {'ecg': b'ECG:D,0,0,1,2\n', 'emg': b'BIO:D,0,500,501\n', 'ppg': b'BIO:D,0,1;2\n',
                   'temp': b'BIO:D,0,33.3125\n'}
    assert list(hub.other) == ['rst:0x1 (arranque)'] and kit.is_kit_device('COM7')
    hub.write(b'BIO?\n')
    assert raw.written == [b'BIO?\n']


def test_a_reader_that_falls_behind_loses_whole_frames_not_half_lines():
    line = b'@emg|BIO:D,0,' + b','.join([b'2048'] * 20) + b'\n'
    raw = ChunkTransport([line * (2 * MAX_BUFFER_BYTES // len(line))])     # el doble de lo que cabe
    hub = KitHub('COM7', raw)
    hub.read_stream('ecg', 0.0)                       # alguien más bombea; el EMG no lee
    data = hub.read_stream('emg', 0.0)
    assert len(data) <= MAX_BUFFER_BYTES and data.startswith(b'BIO:D,') and data.endswith(b'\n')
    assert hub.dropped_bytes['emg'] > 0


def test_untagged_frames_mean_a_single_sensor_board_and_the_port_is_forgotten():
    kit.remember_kit('COM7')
    hub = KitHub('COM7', ChunkTransport([b'BIO:HELLO,sensor=emg,fs=1000\n']))
    hub.read_stream('emg', 0.0)
    assert hub.single_sensor_seen and not kit.is_kit_device('COM7')


def test_a_remembered_kit_is_listed_as_its_channels_and_shares_one_port():
    real = PortInfo('/dev/ttyACM0', 'USB JTAG/serial', vid=0x303A, pid=0x1001)
    other = PortInfo('/dev/ttyUSB0', 'CP2102', vid=0x10C4, pid=0xEA60)
    assert kit.expand_ports([real, other]) == [real, other]
    kit.remember_kit(real.device)
    ports = kit.expand_ports([real, other])
    assert [p.device for p in ports] == [virtual_device(real.device, s) for s in kit.STREAMS] + [other.device]
    assert all(p.known_chip for p in ports)
    assert split_virtual(ports[0].device) == (real.device, 'ecg') and split_virtual(other.device) is None
    opened = []

    def open_raw(port):
        opened.append(port.device)
        return ChunkTransport([], name=port.device)

    t_emg = kit.open_transport(ports[1], open_raw)
    t_ppg = kit.open_transport(ports[2], open_raw)
    assert opened == [real.device] and t_emg.hub is t_ppg.hub          # un solo puerto real para los dos
    raw = t_emg.hub._raw
    t_emg.close()
    assert not raw.closed
    t_ppg.close()
    assert raw.closed                                                 # el último en salir cierra el puerto
    assert kit.open_transport(other, open_raw).name == other.device and opened[-1] == other.device


# ------------------------------------------------------------ de punta a punta, con el firmware real
def _ppg_light(t):
    phase = (72.0 / 60.0 * t) % 1.0
    pulse = np.exp(-0.5 * ((phase - 0.22) / 0.07) ** 2) + 0.45 * np.exp(-0.5 * ((phase - 0.5) / 0.11) ** 2)
    return int(95000 * (1 - 0.011 * pulse)), int(120000 * (1 - 0.02 * pulse))


@pytest.mark.skipif(sys.platform.startswith('win'), reason='usa un pseudo-terminal')
def test_the_single_board_firmware_feeds_all_four_readers_through_one_port():
    from hardware.ecg_plugplay import AcquisitionConfig, ConnectionState, ECGAcquisitionService

    t0 = time.monotonic()
    double = Max30102Double(_ppg_light)

    def prepare():
        import ds18x20
        import machine
        machine.ADC.fuentes = {6: lambda: 2048 + int(400 * np.sin(2 * np.pi * 1.2 * (time.monotonic() - t0))),
                               8: lambda: 2048 + int(np.random.default_rng().normal(0, 60))}
        machine.Pin.valores = {4: 0, 5: 0}
        machine.I2C.dispositivos = {0x57: double}
        ds18x20.DS18X20.sondas, ds18x20.DS18X20.falla = [bytearray(b'\x28' + bytes(7))], None
        ds18x20.DS18X20.fuente = lambda: 33.31

    with firmware_running(FIRMWARE, prepare) as (fw, device):
        port = lambda: [PortInfo(device, 'USB JTAG/serial', vid=0x303A, pid=0x1001)]
        backends = {s.key: SerialBioBackend(s, list_ports=port, probe_timeout_s=2.0) for s in (EMG, PPG, TEMP)}
        ecg = ECGAcquisitionService(AcquisitionConfig(), None, list_ports_fn=port)
        try:
            descs = {k: b.open() for k, b in backends.items()}      # el primero descubre la placa única
            ecg.start()
            got = {k: [] for k in backends}
            assert wait(lambda: [got[k].append(b.read()) for k, b in backends.items()] and
                        sum(g.shape[1] for g in got['ppg']) >= 600 and sum(g.shape[1] for g in got['temp']) >= 2,
                        15.0)
            assert ecg.wait_for(ConnectionState.CONNECTED, 15.0)
            assert wait(lambda: ecg.snapshot()['signal_seq'].size >= 500, 10.0)
            snap = ecg.snapshot()
        finally:
            ecg.stop()
            for b in backends.values():
                b.close()
    assert kit.is_kit_device(device)                                          # se recordó como placa única
    assert {d.provenance for d in descs.values()} == {SENSOR_REAL}
    assert (descs['emg'].fs, descs['ppg'].fs, descs['temp'].fs) == (1000.0, 100.0, 1.0)
    assert all('#' in backends[k]._port for k in backends)                  # cada uno leyó por su canal
    assert snap['device']['fs'] == '250' and snap['provenance'] == 'SENSOR_REAL' and '#ecg' in str(snap.get('port'))
    emg = np.concatenate(got['emg'], axis=1)
    assert emg.shape[1] >= 1000 and np.std(emg) > 0
    ppg = np.concatenate(got['ppg'], axis=1)
    assert analyze_ppg(ppg[0], ppg[1], 100.0).pulse_rate_bpm == pytest.approx(72.0, abs=2.0)
    assert np.allclose(np.concatenate(got['temp'], axis=1), 33.3125)


def test_the_firmware_declares_its_pins_and_frames():
    text = FIRMWARE.read_text(encoding='utf-8')
    # Cada módulo queda bajo sus pines de J1 (LO+, LO− y OUTPUT del AD8232 en 4, 5 y 6; SCL y SDA del MAX30102 en 11
    # y 12) y cada señal sube recta a su pin: el diagrama de conexiones no tiene cruces.
    for piece in ('PIN_ECG, PIN_LO_MAS, PIN_LO_MENOS = 6, 4, 5', 'PIN_EMG = 8', 'PIN_SDA, PIN_SCL = 12, 11',
                  'PIN_TEMP = 1', "streams=%s", 'sensor=emg', 'sensor=ppg', 'sensor=temp', 'ECG:HELLO',
                  "'KIT?' in pedido", 'CADA_ECG = 4', 'FS_EMG = 1000', 'FS_ECG = 250'):
        assert piece in text, piece
