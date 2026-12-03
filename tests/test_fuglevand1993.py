"""Fuglevand, Winter y Patla 1993 contra las cifras del propio artículo (validación de simulaciones, 2026-12-02).

Cada número de estas pruebas está en el PDF que entregó Luis (J Neurophysiol 1993;70:2470-88): el ejemplo de la
ecuación 1, el tiempo de contracción de la unidad 60, la fuerza a una tasa normalizada de 1.0 (~85 % de la máxima),
la razón sacudida/tétanos (0.11), las frecuencias pico emparejadas (16.7 y 50 imp/s) y los límites de reclutamiento
de las figuras 5 y 6 (46.9 % y 74.6 %), con la frecuencia media a la excitación máxima de la figura 5 (31.6 imp/s).
"""

import numpy as np
import pytest

from src.signals.emg import fuglevand1993 as F


def _unit_mean_force(unit, normalized_rate, p=F.NARROW, fs=5000.0, duration=3.0):
    peak, tc = F.twitch_parameters(p)
    t_c = tc[unit]
    spikes = np.arange(0.0, duration, t_c / normalized_rate)
    force = F.unit_force(spikes, peak[unit], t_c, duration, fs)
    return force[int(1.5 * fs):].mean()


def test_recruitment_thresholds_follow_the_example_of_equation_1():
    rte = F.recruitment_thresholds(F.PoolParameters(rr=30.0))
    assert rte[0] == pytest.approx(np.exp(np.log(30) / 120)) and rte[-1] == pytest.approx(30.0)
    assert (rte < 6.0).sum() > 60          # «more than half of the pool… below 6.0»


def test_twitch_force_and_contraction_time_ranges():
    peak, tc = F.twitch_parameters()
    assert peak[-1] == pytest.approx(100.0) and tc[-1] == pytest.approx(0.030)
    assert tc[59] * 1000 == pytest.approx(52.0, abs=0.5)
    assert np.all(peak[:60] <= 10.0 + 1e-9)
    assert tc[0] * 1000 == pytest.approx(90.0, abs=1.0)


def test_gain_is_one_below_the_knee_and_follows_equation_17_above_it():
    assert F.gain(0.03, 0.03 / 0.4) == 1.0 and F.gain(0.03, 0.03 / 0.2) == 1.0
    s = lambda r: 1 - np.exp(-2 * r ** 3)
    for r in (1.0, 1.5, 3.0):
        assert F.gain(0.03, 0.03 / r) == pytest.approx((s(r) / r) / (s(0.4) / 0.4))
    assert F.gain(0.03, 0.03 / 3.0) < F.gain(0.03, 0.03 / 1.0)


@pytest.mark.parametrize("unit", [0, 119])
def test_force_at_normalized_rate_one_is_about_85_percent_and_twitch_tetanus_is_0_11(unit):
    peak, _ = F.twitch_parameters()
    tetanic = _unit_mean_force(unit, 3.0)
    assert _unit_mean_force(unit, 1.0) / tetanic == pytest.approx(0.85, abs=0.03)
    assert _unit_mean_force(unit, 1.5) / tetanic == pytest.approx(1.0, abs=0.01)   # 1.5: «just attain maximum»
    assert peak[unit] / tetanic == pytest.approx(0.11, abs=0.005)


def test_matched_peak_rates_are_16_7_and_50():
    _, tc = F.twitch_parameters()
    assert 1.5 / 0.090 == pytest.approx(16.7, abs=0.05) and 1.5 / tc[-1] == pytest.approx(50.0)


def test_recruitment_limits_of_figures_5_and_6_and_mean_rate_at_emax():
    assert F.recruitment_thresholds(F.NARROW)[-1] / F.max_excitation(F.NARROW) == pytest.approx(0.469, abs=0.001)
    assert F.recruitment_thresholds(F.BROAD)[-1] / F.max_excitation(F.BROAD) == pytest.approx(0.746, abs=0.001)
    assert F.firing_rates(1.0, F.NARROW).mean() == pytest.approx(31.6, abs=0.2)
    assert np.all(F.firing_rates(1.0) <= F.peak_firing_rates() + 1e-9)
    assert F.firing_rates(0.0).sum() == 0.0


def test_isi_variability_has_the_published_cv_and_truncation():
    rng = np.random.default_rng(1)
    isi = np.diff(F.spike_times(20.0, 200.0, 0.2, rng))
    assert isi.mean() == pytest.approx(0.05, rel=0.02) and isi.std() / isi.mean() == pytest.approx(0.2, abs=0.02)
    assert isi.min() >= 0.05 * (1 - 0.2 * F.Z_LIMIT) - 1e-12


def test_force_grows_with_excitation_and_no_surface_emg_is_offered():
    low, high = (F.muscle_force(e, duration_s=2.0, seed=3)[1000:].mean() for e in (0.2, 0.8))
    assert 0 < low < high
    assert not hasattr(F, "surface_emg") and "Fuglevand 1992" in F.__doc__
