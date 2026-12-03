"""
Validación de simulaciones (2026-12-02): la página de 12 derivaciones ya no genera trazados (el sintético se borró);
abre registros reales de PTB-XL. Lo que queda de aquí: la fuente de tipos de ritmo y el evento del UPS, y que el
registro real que la página abre por su nombre tenga la FC que ese nombre dice.

Unificación 3 (2026-11-05): la etiqueta de ECG-12 produce la fisiología que nombra. Antes "Taquicardia sinusal"
dibujaba el slider de FC (75 por defecto: la etiqueta no hacía nada), "Normal" aceptaba cualquier FC del slider, y
WPW / QT largo mostraban en la métrica el slider aunque el trazado salía a otra FC (74.9 y 60.0). La FC sale de
la fuente única de tipos de ritmo (`src/signals/ecg/arrhythmia_types.py`) y la métrica es la FC realmente generada.
La FC se mide sobre el trazado (picos R), no se lee del parámetro que se le dio al generador.
"""

from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from clinical.ecg_analyzer import ECGAnalyzer
from src.signals.ecg.arrhythmia_types import SINUS_NORMAL_RANGE_BPM, get_type


def _measured_hr(signal, fs=500):
    peaks = ECGAnalyzer(fs=fs).detect_r_peaks_tkeo(np.asarray(signal)) / fs
    return 60.0 / float(np.mean(np.diff(peaks)))


def _open(label_part):
    """Validación de simulaciones (2026-12-02): la página ya no genera trazados; abre el registro real de PTB-XL cuya
    declaración de cardiólogo empieza con `label_part`."""
    def _script():
        import app.supermodules.ecg_12.pages as m
        m.run()

    at = AppTest.from_function(_script)
    at.run(timeout=90)
    box = next(b for b in at.selectbox if b.key == "ecglab_12_record")
    box.set_value(next(o for o in box.options if o.startswith(label_part))).run(timeout=90)
    assert at.exception == [], (label_part, at.exception)
    return at, _measured_hr(at.session_state["ecg_data"]["II"])


# --- La fuente: taquicardia sinusal es un tipo canónico, como la bradicardia ------------------------------

def test_sinus_tachycardia_is_a_canonical_type_next_to_sinus_bradycardia():
    t = get_type("stachy")
    assert (t.hr_min_bpm, t.hr_max_bpm, t.irregular) == (101.7, 121.5, False)   # p10–p90 de PTB-XL
    assert t.nominal_hr_bpm == 108.2                     # mediana de PTB-XL (STACH), escenarios citados 2026-12-02
    assert SINUS_NORMAL_RANGE_BPM == (60.0, 100.0)
    # los rangos de bradicardia, normal y taquicardia sinusales no se solapan (solo se tocan en sus cortes clínicos)
    assert get_type("sbrady").hr_max_bpm < SINUS_NORMAL_RANGE_BPM[0] <= SINUS_NORMAL_RANGE_BPM[1] <= t.hr_min_bpm


# --- El registro real que la página abre por su nombre tiene la FC que el nombre dice ---------------------------

def test_the_three_real_records_have_the_rate_their_cardiologist_statement_names():
    rates = {p: _open(p)[1] for p in ("Taquicardia sinusal", "ECG normal", "Bradicardia sinusal")}
    lo, hi = SINUS_NORMAL_RANGE_BPM
    assert rates["Taquicardia sinusal"] > hi and lo <= rates["ECG normal"] <= hi and rates["Bradicardia sinusal"] < lo, rates


def test_no_rate_slider_or_generated_rate_is_left_on_the_page():
    at, _ = _open("Taquicardia sinusal")
    assert not [s for s in at.slider if "Frecuencia" in s.label]
    assert "heart_rate" not in at.session_state and "condition" not in at.session_state


# --- UPS: la taquicardia sinusal respeta los umbrales, sin hueco nuevo ni disparo falso -------------------

def test_ups_rate_event_follows_the_declared_thresholds_for_sinus_tachycardia():
    from app.engines.digital_twin_organism import DigitalTwinOrganism
    from domain.physiology.state import EventType, Provenance, from_digital_twin_organism

    def fires(hr):
        organism = DigitalTwinOrganism()
        organism.update_from_sensors({"ecg": {"heart_rate": hr}})
        state = from_digital_twin_organism(organism, "p", Provenance.SIMULACION)
        return any(e.event_type == EventType.PULSE_NEWS2_3_POINTS for e in state.events)

    t = get_type("stachy")
    assert not fires(t.hr_min_bpm) and not fires(t.nominal_hr_bpm) and not fires(t.hr_max_bpm) and not fires(130.0)
    assert fires(131.0), "el UPS marca solo >= 131 (3 puntos NEWS2); la taquicardia sinusal de PTB-XL llega a 121.5"
    assert t.ups_hr_event == "nunca"
    assert not fires(get_type("sbrady").hr_max_bpm), "hueco declarado: bradicardia 41-59 sin evento (solo <= 40 son 3 puntos)"
