"""Control nulo de la RSA (2026-12-23, fase 2): ¿la FC sigue a la respiración más de lo que lo haría por azar?

Latidos con verdad conocida, sin ECG de por medio: la FC instantánea se integra y cada latido cae cuando la fase del
corazón completa una vuelta (frecuencia de pulso integrada). Así se controla exactamente si la FC sigue a la
respiración que se le entrega al detector, a otra respiración de la misma frecuencia media o a una perfectamente
regular.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.signals.ecg.rsa import MIN_RSA_DURATION_S
from src.signals.ecg.rsa_control_nulo import RSA_NULL_METHOD, rsa_null_test

FS = 25.0


def fase_respiratoria(segundos, rpm_medio=15.0, variacion_rpm=3.0, seed=0):
    """Fase de una respiración cuya frecuencia deambula lentamente alrededor de `rpm_medio` (0 = regular)."""
    rng = np.random.default_rng(seed)
    n = int(segundos * FS)
    memoria = int(20 * FS)                                                            # ~20 s de memoria
    paso = rng.normal(0.0, 1.0, n + memoria - 1)
    # `valid` y no `same`: con `same` los bordes se promedian con ceros y dos respiraciones «independientes» quedarían
    # las dos a rpm_medio justo al principio, en fase por construcción.
    lenta = np.convolve(paso, np.ones(memoria) / memoria, mode='valid')
    lenta = lenta / (np.std(lenta) or 1.0)
    rpm = rpm_medio + variacion_rpm * lenta
    return 2 * np.pi * np.cumsum(rpm / 60.0) / FS


def latidos(fc_bpm):
    """Instantes de los latidos de una FC muestra a muestra (frecuencia de pulso integrada)."""
    vueltas = np.cumsum(fc_bpm / 60.0) / FS
    cruces = np.nonzero(np.diff(np.floor(vueltas)) > 0)[0]
    return (cruces + 1) / FS


def caso(segundos=300.0, acoplado=True, variacion_rpm=3.0, seed=0, amplitud=5.0):
    fase = fase_respiratoria(segundos, variacion_rpm=variacion_rpm, seed=seed)
    respiracion = -np.cos(fase)
    fase_corazon = fase if acoplado else fase_respiratoria(segundos, variacion_rpm=variacion_rpm, seed=seed + 1000)
    fc = 72.0 + amplitud * -np.cos(fase_corazon)
    return latidos(fc), respiracion


SEMILLAS = range(30)


def test_a_heart_rate_that_follows_a_variable_breathing_exceeds_the_null_every_time():
    for seed in SEMILLAS:
        picos, resp = caso(acoplado=True, seed=seed)
        r = rsa_null_test(picos, resp, FS, seed=seed)
        assert r.available and r.exceeds_null, seed
        assert r.p_value <= 0.05 and r.coherence > r.null_p95
        assert 0.15 <= r.respiratory_freq_hz <= 0.40                 # la frecuencia deambula ±3 rpm alrededor de 15
        assert r.method == RSA_NULL_METHOD


def test_another_breathing_of_the_same_mean_rate_passes_only_at_about_the_rate_alpha_allows():
    """Con α = 0.05, un 5 % de falsos positivos es lo que el contraste promete, no un error. En 30 casos se esperan
    1.5; más de 5 tendría una probabilidad menor de 2 % si el contraste estuviera bien calibrado."""
    positivos = 0
    for seed in SEMILLAS:
        picos, resp = caso(acoplado=False, seed=seed)
        r = rsa_null_test(picos, resp, FS, seed=seed)
        assert r.available
        positivos += r.exceeds_null
    assert positivos <= 5


def test_a_perfectly_regular_breathing_cannot_tell_coupling_from_coincidence():
    """Limitación medida: con la respiración estrictamente periódica (como el generador sintético de hoy), desplazarla
    no rompe la coherencia, así que el control nulo no puede separar el acoplamiento de una coincidencia de
    frecuencia. No se declara acoplamiento: el resultado lo dice."""
    picos, resp = caso(acoplado=True, variacion_rpm=0.0)
    r = rsa_null_test(picos, resp, FS)
    assert r.available and not r.exceeds_null
    assert r.null_median > 0.8 and r.coherence > 0.8
    assert 'regular' in r.note


def test_the_result_is_reproducible_with_its_seed():
    picos, resp = caso(seed=4)
    a, b = rsa_null_test(picos, resp, FS, seed=7), rsa_null_test(picos, resp, FS, seed=7)
    assert a.p_value == b.p_value and a.null_p95 == b.null_p95


def test_it_declines_with_a_reason_like_detect_rsa():
    picos, resp = caso(segundos=MIN_RSA_DURATION_S - 10)
    corto = rsa_null_test(picos, resp, FS)
    assert not corto.available and 'al menos' in corto.reason
    sin_resp = rsa_null_test(picos, None, FS)
    assert not sin_resp.available and 'respiratoria' in sin_resp.reason
    picos, _ = caso()
    lenta = -np.cos(2 * np.pi * (6 / 60.0) * np.arange(int(300 * FS)) / FS)          # 6 rpm, fuera de la banda HF
    fuera = rsa_null_test(picos, lenta, FS)
    assert not fuera.available and 'banda HF' in fuera.reason
