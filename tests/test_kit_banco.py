"""Herramienta de banco del kit (2026-12-23): mide la placa real sin personas conectadas.

Se prueba con capturas sintéticas de verdad conocida (frecuencia real, muestras perdidas, dispersión del instante de
muestreo, escala del ADC) y, de punta a punta, con el firmware `biocore_s3.py` corriendo en la computadora con
`machine` simulado, capturado por pyserial desde un pseudo-terminal, igual que se capturaría la placa real.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from hardware.kit import banco

FIRMWARE = Path(__file__).resolve().parents[1] / 'hardware' / 'kit' / 'firmware' / 'biocore_s3.py'
EMG_HELLO = ('@emg|BIO:HELLO,sensor=emg,fw=1.0,fs=1000,ch=EMG,unit=adc,bits=12,vref=3.3,gain=200,blk=20,sim=0,'
             'tarde=3,perdidas=0')
ECG_HELLO = '@ecg|ECG:HELLO,fw=1.0,fs=250,bits=12,vref=3.3,gain=1100,blk=10,tarde=0,perdidas=0'


def captura_sintetica(*, fs_real=1000.0, segundos=20.0, f_senal=40.0, amplitud=800.0, dispersion_s=0.0,
                      ruido=0.0, bloque=20, canal='emg', huecos=(), reinicio_en=None, seed=1, escala=1.0,
                      centro=2048.0):
    """Líneas (t_host, línea) de una placa que muestrea a `fs_real` aunque declare otra cosa.

    `huecos`: índices de bloque que la placa salta (seq avanza, el bloque no llega). `reinicio_en`: índice de bloque
    en el que la placa reinicia y seq vuelve a 0. El USB entrega cada bloque con 0 a 3 ms de retraso.
    """
    rng = np.random.default_rng(seed)
    n = int(segundos * fs_real)
    t = np.arange(n) / fs_real + rng.normal(0.0, dispersion_s, n)
    x = centro + escala * amplitud * np.sin(2 * np.pi * f_senal * t) + rng.normal(0.0, ruido, n)
    x = np.clip(np.round(x), 0, 4095).astype(int)
    lineas = [(0.0, EMG_HELLO if canal == 'emg' else ECG_HELLO)]
    seq0 = 0
    for b in range(n // bloque):
        if reinicio_en is not None and b == reinicio_en:
            seq0 = -b * bloque
            lineas.append((b * bloque / fs_real, 'rst:0x1 (POWERON),boot:0x8 (SPI_FAST_FLASH_BOOT)'))
        if b in huecos:
            continue
        i = b * bloque
        llegada = (i + bloque - 1) / fs_real + rng.uniform(0.0, 0.003)
        valores = ','.join(str(v) for v in x[i:i + bloque])
        if canal == 'emg':
            lineas.append((llegada, f'@emg|BIO:D,{i + seq0},{valores}'))
        else:
            lineas.append((llegada, f'@ecg|ECG:D,{i + seq0},0,{valores}'))
    lineas.sort(key=lambda p: p[0])
    return lineas


# ------------------------------------------------------------ lectura de la captura
def test_the_capture_file_round_trips_and_keeps_hello_errors_and_lead_off(tmp_path):
    lineas = [(0.0, 'KIT:HELLO,fw=1.0,board=esp32s3,streams=ecg;emg;ppg;temp'), (0.0, ECG_HELLO),
              (0.04, '@ecg|ECG:D,0,0,' + ','.join(['2048'] * 10)),
              (0.08, '@ecg|ECG:D,10,3,' + ','.join(['2050'] * 10)),
              (0.09, '@ppg|BIO:E,No se encontró el MAX30102 en el bus I2C'),
              (0.10, '@ppg|BIO:E,No se encontró el MAX30102 en el bus I2C'),
              (1.00, '@temp|BIO:D,0,33.3125'), (1.2, '@ppg|BIO:D,0,100;200,101;201')]
    ruta = tmp_path / 'banco.txt'
    with ruta.open('w', encoding='utf-8') as f:
        banco.escribir_encabezado(f, 'COM5')
        for t, linea in lineas:
            banco.escribir_linea(f, t, linea)
    canales = banco.leer_canales(banco.leer_captura(ruta))
    assert canales['ecg'].hello['gain'] == '1100' and canales['ecg'].hello['fs'] == '250'
    assert [b.seq for b in canales['ecg'].bloques] == [0, 10]
    assert canales['ecg'].bloques_electrodo_suelto == 1
    assert canales['ppg'].errores == {'No se encontró el MAX30102 en el bus I2C': 2}
    assert canales['ppg'].bloques[0].valores.tolist() == [200, 201]          # el pulso se mide en el infrarrojo
    assert canales['temp'].bloques[0].valores.tolist() == [33.3125]


# ------------------------------------------------------------ temporización
def test_silently_lost_timer_ticks_show_up_as_a_slower_real_rate_with_no_seq_gaps():
    """El caso que el firmware no delata: la placa dice 1000 y muestrea a 950, seq sigue seguido."""
    canales = banco.leer_canales(captura_sintetica(fs_real=950.0))
    r = banco.analizar_canal(canales['emg'], f_senal_hz=40.0, ventana_s=5.0)
    assert r.fs_declarada == 1000.0 and r.muestras_perdidas == 0
    assert r.fs_por_reloj == pytest.approx(950.0, rel=2e-3)
    assert r.fs_por_senal == pytest.approx(950.0, rel=1e-4)
    assert r.diferencia_por_senal_pct == pytest.approx(-5.0, abs=0.01)


def test_seq_gaps_are_counted_as_lost_samples_and_do_not_lower_the_rate():
    canales = banco.leer_canales(captura_sintetica(huecos=(100, 101, 500)))
    r = banco.analizar_canal(canales['emg'], f_senal_hz=40.0, ventana_s=5.0)
    assert r.muestras_perdidas == 60 and r.bloques_recibidos == 1000 - 3
    assert r.fs_por_reloj == pytest.approx(1000.0, rel=2e-3)
    assert r.fs_por_senal == pytest.approx(1000.0, rel=1e-4)


def test_the_rate_stays_within_its_windows_and_a_reboot_is_reported():
    canales = banco.leer_canales(captura_sintetica(reinicio_en=400))
    r = banco.analizar_canal(canales['emg'], ventana_s=5.0)
    assert r.reinicios == 1 and r.fs_por_senal is None          # sin generador no hay estimación por la señal
    assert 990.0 < r.fs_ventana_min <= r.fs_ventana_max < 1010.0


@pytest.mark.parametrize('dispersion_us', [0.0, 40.0, 120.0])
def test_the_sampling_instant_spread_is_recovered_from_a_known_sine(dispersion_us):
    canales = banco.leer_canales(captura_sintetica(dispersion_s=dispersion_us * 1e-6, ruido=1.0))
    r = banco.analizar_canal(canales['emg'], f_senal_hz=40.0, ventana_s=5.0)
    if dispersion_us == 0.0:
        assert r.dispersion_us < 8.0
    else:
        assert r.dispersion_us == pytest.approx(dispersion_us, rel=0.2)
    assert r.ruido_cuentas_rms == pytest.approx(1.0, rel=0.3)


def test_a_sine_outside_the_search_band_is_declined_not_guessed():
    canales = banco.leer_canales(captura_sintetica(f_senal=40.0))
    r = banco.analizar_canal(canales['emg'], f_senal_hz=200.0, ventana_s=5.0)
    assert r.fs_por_senal is None and r.dispersion_us is None
    assert any('200' in a for a in r.avisos)


# ------------------------------------------------------------ calibración de amplitud
def test_calibration_compares_measured_mv_per_count_against_the_conversion_in_use():
    """1 mVpp a 10 Hz en el ECG. La placa convierte con 3.3 V y ganancia 1100; la escala real es 0.9 de eso."""
    supuesto = 3.3 / 4095 / 1100 * 1000                     # mV de entrada por cuenta, como hoy la computadora
    real = supuesto * 0.9
    amplitud_cuentas = 0.5 / real                           # 1 mVpp → 0.5 mV de amplitud
    lineas = captura_sintetica(fs_real=250.0, f_senal=10.0, amplitud=amplitud_cuentas, bloque=10, canal='ecg',
                               ruido=1.0)
    canales = banco.leer_canales(lineas)
    c = banco.calibrar(canales['ecg'], amplitud_pp_mv=1.0, f_senal_hz=10.0)
    assert c.mv_por_cuenta_supuesto == pytest.approx(supuesto)
    assert c.mv_por_cuenta_medido == pytest.approx(real, rel=0.01)
    assert c.factor == pytest.approx(0.9, rel=0.01)


def test_calibration_with_a_square_wave_uses_its_two_levels():
    supuesto = 3.3 / 4095 / 1100 * 1000
    n = 2500
    x = np.where((np.arange(n) // 125) % 2 == 0, 2048 + 600, 2048 - 600)
    lineas = [(0.0, ECG_HELLO)] + [((i + 9) / 250, '@ecg|ECG:D,%d,0,%s' % (i, ','.join(map(str, x[i:i + 10]))))
                                   for i in range(0, n, 10)]
    c = banco.calibrar(banco.leer_canales(lineas)['ecg'], amplitud_pp_mv=1.0, forma='cuadrada')
    assert c.mv_por_cuenta_medido == pytest.approx(1.0 / 1200)
    assert c.factor == pytest.approx((1.0 / 1200) / supuesto)


# ------------------------------------------------------------ línea de comandos
def test_the_command_line_reports_each_channel_and_writes_json(tmp_path, capsys):
    ruta = tmp_path / 'banco.txt'
    with ruta.open('w', encoding='utf-8') as f:
        banco.escribir_encabezado(f, 'COM5')
        for t, linea in captura_sintetica(fs_real=950.0):
            banco.escribir_linea(f, t, linea)
    salida_json = tmp_path / 'r.json'
    assert banco.main(['analizar', str(ruta), '--senal', 'emg:40', '--ventana', '5', '--json',
                       str(salida_json)]) == 0
    texto = capsys.readouterr().out
    assert 'emg' in texto and '1000' in texto and '950' in texto and 'latencia' in texto.lower()
    datos = json.loads(salida_json.read_text(encoding='utf-8'))
    assert datos['canales']['emg']['fs_por_senal'] == pytest.approx(950.0, rel=1e-4)


def test_the_command_line_rejects_a_malformed_signal_argument(tmp_path):
    ruta = tmp_path / 'vacio.txt'
    ruta.write_text('# biocore-banco v1\n', encoding='utf-8')
    with pytest.raises(SystemExit):
        banco.main(['analizar', str(ruta), '--senal', 'emg'])


# ------------------------------------------------------------ de punta a punta con el firmware
def test_capture_of_the_running_firmware_measures_its_declared_rates(tmp_path):
    pytest.importorskip('termios')                             # el pseudo-terminal no existe en Windows
    from biosensor_testkit import firmware_running

    import time as _time

    t0 = _time.monotonic()

    def preparar():
        import machine
        f = 37.0                                             # «generador» en el EMG, por el reloj de la pared
        machine.ADC.fuentes[8] = lambda: 2048 + 700 * math.sin(2 * math.pi * f * (_time.monotonic() - t0))
        machine.ADC.fuentes[6] = lambda: 2048

    ruta = tmp_path / 'banco.txt'
    try:
        with firmware_running(FIRMWARE, preparar) as (_fw, puerto):
            n = banco.capturar(puerto, segundos=4.0, salida=ruta)
    finally:
        import sys
        maquina = sys.modules.get('machine')
        if maquina is not None:
            maquina.ADC.fuentes.clear()
    assert n > 100
    canales = banco.leer_canales(banco.leer_captura(ruta))
    assert canales['ecg'].hello['fs'] == '250' and canales['emg'].hello['fs'] == '1000'
    emg = banco.analizar_canal(canales['emg'], f_senal_hz=37.0, ventana_s=2.0)
    ecg = banco.analizar_canal(canales['ecg'], ventana_s=2.0)
    assert emg.fs_por_reloj == pytest.approx(1000.0, rel=0.1)
    assert emg.fs_por_senal == pytest.approx(1000.0, rel=0.1)
    assert ecg.fs_por_reloj == pytest.approx(250.0, rel=0.1)
