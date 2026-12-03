"""Reloj de cada placa frente al de la computadora (laboratorio multisensor, 2026-12-03).

`hardware/sync/clock.py`: la recta que queda por debajo de todas las llegadas y minimiza la distancia total (Moon,
Skelly y Towsley 1999). Se prueba con llegadas sintéticas de deriva, desfase y retardos conocidos, y contra la
programación lineal resuelta por `scipy.optimize.linprog`.
"""

import numpy as np
import pytest
from scipy.optimize import linprog

from hardware.sync.clock import fit_lower_line, host_time


def _arrivals(fs_real=1000.0 * (1 + 200e-6), t0=5.0, n_blocks=400, block=20, seed=0):
    rng = np.random.default_rng(seed)
    index = np.arange(1, n_blocks + 1) * block - 1                       # último índice de cada bloque
    delay = 0.002 + rng.exponential(0.004, size=index.size)                # USB: un mínimo y una cola
    return index, t0 + index / fs_real + delay


def test_recovers_drift_and_offset_within_the_minimum_delay():
    index, arrival = _arrivals()
    fit = fit_lower_line(index, arrival, fs_nominal=1000.0)
    assert fit.ok
    assert fit.drift_ppm == pytest.approx(200.0, abs=20.0)
    # el desfase que se ve incluye el retardo mínimo (2 ms): no se puede separar con el reloj de la computadora
    assert fit.t0 == pytest.approx(5.002, abs=0.0015)
    assert all(arrival >= host_time(fit, index) - 1e-9)                   # la recta queda bajo todas las llegadas
    assert 1.0 < fit.spread_ms_median < 6.0 and fit.spread_ms_p95 > fit.spread_ms_median


def test_is_the_linear_program_of_moon_1999():
    index, arrival = _arrivals(n_blocks=120, seed=3)
    fit = fit_lower_line(index, arrival, fs_nominal=1000.0)
    x = index.astype(float)
    # minimizar sum(t - a - b x) con a + b x <= t  <=>  maximizar N a + b sum(x)
    lp = linprog(c=[-x.size, -x.sum()], A_ub=np.column_stack([np.ones_like(x), x]), b_ub=arrival,
                 bounds=[(None, None), (None, None)], method="highs")
    a, b = lp.x
    assert fit.t0 == pytest.approx(a, abs=1e-6)
    assert 1.0 / fit.fs == pytest.approx(b, rel=1e-6)


@pytest.mark.parametrize("index,arrival,reason", [
    ([], [], "no hay llegadas"),
    ([10, 10, 10], [1.0, 1.1, 1.2], "un solo índice"),
])
def test_without_enough_points_there_is_no_fit_and_it_says_why(index, arrival, reason):
    fit = fit_lower_line(np.array(index), np.array(arrival), fs_nominal=1000.0)
    assert not fit.ok and reason in fit.reason


def test_a_short_span_is_declared_not_fitted():
    index, arrival = _arrivals(n_blocks=10)                                 # 0.2 s de llegadas
    fit = fit_lower_line(index, arrival, fs_nominal=1000.0, min_span_s=5.0)
    assert not fit.ok and "0.2 s" in fit.reason and "5 s" in fit.reason


def test_a_lost_block_does_not_bend_the_line():
    index, arrival = _arrivals()
    keep = np.ones(index.size, bool)
    keep[100:110] = False                                                  # diez bloques perdidos: faltan, no se corren
    fit = fit_lower_line(index[keep], arrival[keep], fs_nominal=1000.0)
    assert fit.drift_ppm == pytest.approx(200.0, abs=20.0)
