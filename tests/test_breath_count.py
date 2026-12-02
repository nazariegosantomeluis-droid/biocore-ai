"""Count-orig (Schäfer y Kratky 2008, como lo implementó Charlton 2016) y el registro real drive02.

Validación de simulaciones (2026-12-02): el laboratorio de Respiración pasó del generador de BIOCORE a un registro real;
la FR sale de un método publicado y evaluado. Las señales de prueba se construyen aquí dentro: no son parte de la app.
"""

import numpy as np
import pytest
from scipy.signal import welch

from src.signals import reference_recordings as RR
from src.signals.respiration.breath_count import BAND_BPM, MIN_BREATHS, count_orig, round_half_up


def _sine(rate_bpm, seconds=120.0, fs=31.0, phase=0.3):
    t = np.arange(int(seconds * fs)) / fs
    return np.sin(2 * np.pi * rate_bpm / 60.0 * t + phase), fs


@pytest.mark.parametrize("rate", [6.0, 12.0, 18.0, 30.0, 45.0])
def test_a_clean_rhythm_gives_its_rate(rate):
    x, fs = _sine(rate)
    res = count_orig(x, fs)
    assert res.rate_bpm == pytest.approx(rate, abs=0.1)
    assert res.duration_sd_s < 0.1         # el borde del filtro deja una variación pequeña a 6/min


def test_small_ripples_below_the_threshold_do_not_count_as_breaths():
    # una onda de 18/min con un rizo de 40/min de 10 % de amplitud: el umbral de 0.2 × p75 ignora los picos del rizo
    x, fs = _sine(18.0)
    t = np.arange(len(x)) / fs
    res = count_orig(x + 0.1 * np.sin(2 * np.pi * 40 / 60 * t), fs)
    assert res.rate_bpm == pytest.approx(18.0, abs=0.3)


def test_fewer_than_three_breaths_is_unavailable_never_zero():
    x, fs = _sine(6.0, seconds=25.0)        # 2.5 ciclos: como mucho 2 respiraciones válidas
    res = count_orig(x, fs)
    assert res.rate_bpm is None and str(MIN_BREATHS) in res.reason


def test_a_flat_signal_has_no_rate():
    res = count_orig(np.zeros(31 * 60), 31.0)
    assert res.rate_bpm is None


def test_the_band_is_the_one_charlton_used_and_needs_enough_sampling():
    assert BAND_BPM == (4.0, 60.0)
    with pytest.raises(ValueError):
        count_orig(np.zeros(100), 1.5)       # 60 resp/min = 1 Hz no cabe bajo Nyquist de 0.75 Hz


def test_round_half_up_is_not_bankers_rounding():
    assert round_half_up(12.5) == 13 and round(12.5) == 12
    assert round_half_up(20.49) == 20


# ── el registro real ────────────────────────────────────────────────────────────────────────────────────────────────
def test_drive02_is_a_licensed_real_record_with_its_source():
    rec = RR.load("drive02_resp")
    assert rec.license == "ODC-By 1.0"
    assert "Healey JA, Picard RW" in rec.citation and "2005;6(2):156-166" in rec.citation
    assert "sin mirar su frecuencia" in rec.meta["detail"]
    d = RR.drive02_resp()
    assert d["fs"] == 31.0 and len(d["resp"]) == int(300 * 31.0) and d["segment_s"] == (1200, 1500)


def test_count_orig_on_drive02_agrees_with_the_spectral_peak():
    d = RR.drive02_resp()
    res = count_orig(d["resp"], d["fs"])
    f, p = welch(res.filtered, d["fs"], nperseg=int(60 * d["fs"]))
    band = (f >= BAND_BPM[0] / 60) & (f <= BAND_BPM[1] / 60)
    spectral = 60 * f[band][np.argmax(p[band])]
    assert res.rate_bpm == pytest.approx(spectral, abs=1.0)
    assert 12 <= res.rate_bpm <= 30 and res.n_breaths > 50
