"""Línea de tiempo común y avisos de desincronía (laboratorio multisensor, 2026-12-03)."""

import numpy as np
import pytest

from hardware.sync.timeline import SyncHeuristics, align_stream

FS = 100.0


def _board(seconds=30.0, fs_real=FS * (1 + 300e-6), t0=1000.0, block=10, lost=None, seed=1):
    rng = np.random.default_rng(seed)
    idx = np.arange(int(seconds * FS))
    if lost is not None:
        idx = np.delete(idx, np.arange(*lost))
    last = idx[block - 1::block]
    arrival = t0 + last / fs_real + 0.002 + rng.exponential(0.003, last.size)
    values = np.sin(2 * np.pi * idx / FS)
    return idx, values, list(zip(arrival.tolist(), last.tolist())), float(arrival[-1])


def _align(idx, values, points, now, **kw):
    return align_stream("emg", "EMG", "mV", values, idx, points, FS, now=now, window_s=kw.pop("window_s", 10.0),
                        last_data_age_s=kw.pop("age", 0.05), lost=kw.pop("lost", 0), **kw)


def test_samples_land_on_the_computer_clock_and_inside_the_window():
    idx, values, points, now = _board()
    s = _align(idx, values, points, now)
    assert s.fit.ok and s.issues == ()
    assert s.t_rel_s.size == s.values.size == 1000                      # 10 s a 100 muestras/s
    assert -10.0 <= s.t_rel_s[0] and s.t_rel_s[-1] <= 0.0
    assert s.t_rel_s[-1] == pytest.approx(-0.002, abs=0.01)             # la última muestra, justo antes de llegar


def test_without_enough_arrivals_nothing_is_aligned_and_it_says_why():
    idx, values, points, now = _board(seconds=3.0)
    s = _align(idx, values, points, now)
    assert not s.fit.ok and s.t_rel_s.size == 0
    assert any("sin alinear" in i for i in s.issues)


def test_a_loss_is_a_gap_and_is_announced():
    idx, values, points, now = _board(lost=(2500, 2600))
    s = _align(idx, values, points, now, lost=100)
    assert np.isnan(s.values).sum() == 1                                # un hueco, no una señal corrida
    assert any("100 muestras perdidas" in i for i in s.issues)


def test_a_board_that_stopped_sending_is_announced_and_its_data_stays_in_the_past():
    idx, values, points, now = _board()
    s = _align(idx, values, points, now + 4.0, age=4.0)
    assert any("no manda datos desde hace 4 s" in i for i in s.issues)
    assert s.t_rel_s[-1] < -3.9


def test_a_clock_jump_is_announced_as_desynchronization():
    idx, values, points, now = _board()
    arrival, last = map(np.asarray, zip(*points))
    late = last > last.max() * 0.8
    arrival = np.where(late, arrival - 0.05, arrival)                    # el último 20 %: 50 ms antes de lo posible
    s = _align(idx, values, list(zip(arrival.tolist(), last.tolist())), float(arrival[-1]))
    assert any("desincronía" in i for i in s.issues)


def test_a_rate_far_from_the_declared_one_is_announced():
    idx, values, points, now = _board(fs_real=FS * 1.03)
    s = _align(idx, values, points, now, heuristics=SyncHeuristics(rate_mismatch=0.01))
    assert any("103 muestras/s" in i and "declara 100" in i for i in s.issues)


def test_multichannel_values_are_kept_per_channel():
    idx, values, points, now = _board()
    s = _align(idx, np.vstack([values, -values]), points, now)
    assert s.values.shape == (2, 1000)
