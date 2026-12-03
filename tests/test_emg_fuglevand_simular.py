"""«Simular» del laboratorio de EMG: el modelo de Fuglevand, Winter y Patla 1993 (validación de simulaciones, 2026-12-02).

La sección muestra lo que el modelo calcula (unidades reclutadas, frecuencia de descarga, fuerza relativa) con su cita,
declara los parámetros que el artículo no da y dice que el EMG de superficie no está disponible y por qué. No escribe al
gemelo: es un grupo de motoneuronas genérico, no el paciente.
"""

from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

from src.signals.emg import fuglevand1993 as F


def _section():
    from app.supermodules.emg_motor_units import render_motor_unit_simulation

    render_motor_unit_simulation()


def _texts(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
                    + [w.value for w in at.warning])


def _cards(at):
    import re

    return dict(re.findall(r'data-label="([^"]+)" data-value="([^"]*)"', " ".join(m.value for m in at.markdown)))


def test_the_section_cites_the_model_and_declares_its_parameters_and_the_missing_surface_emg():
    at = AppTest.from_function(_section)
    at.run(timeout=120)
    assert at.exception == []
    text = _texts(at)
    assert "Fuglevand" in text and F.PMID in text and "Simulación" in text
    assert F.PARAMETER_NOTE in text
    assert "EMG de superficie" in text and "Fuglevand 1992" in text
    assert "heur" not in text.lower() and "demo" not in text.lower()


def test_the_numbers_are_the_model_numbers_for_the_chosen_excitation_and_pool():
    at = AppTest.from_function(_section)
    at.run(timeout=120)
    at.slider(key="emg_fuglevand_excitation").set_value(20)
    at.radio(key="emg_fuglevand_pool").set_value("broad")
    at.run(timeout=120)
    assert at.exception == []
    rates = F.firing_rates(0.20, F.BROAD)
    cards = _cards(at)
    assert cards["Unidades reclutadas"] == f"{int((rates > 0).sum())} de 120"
    assert cards["Frecuencia media de descarga"] == f"{rates[rates > 0].mean():.1f} imp/s"
    assert cards["Fuerza relativa"].endswith("% de la fuerza a la excitación máxima")


def test_force_grows_with_excitation_and_zero_excitation_recruits_nobody():
    at = AppTest.from_function(_section)
    at.run(timeout=120)
    at.slider(key="emg_fuglevand_excitation").set_value(0)
    at.run(timeout=120)
    assert _cards(at)["Unidades reclutadas"] == "0 de 120"
    from app.supermodules.emg_motor_units import relative_force_pct

    assert relative_force_pct(0.2, "narrow") < relative_force_pct(0.6, "narrow") < relative_force_pct(1.0, "narrow")
    assert np.isclose(relative_force_pct(1.0, "narrow"), 100.0)


def test_the_simulation_never_writes_to_the_twin():
    source = Path("app/supermodules/emg_motor_units.py").read_text(encoding="utf-8")
    assert "save_state" not in source and "persist" not in source and "patient_session" not in source


def test_the_emg_page_shows_the_simulation_without_a_csv():
    at = AppTest.from_file(str(Path("app/main.py").resolve()))
    at.session_state["biocore_start_page"] = "emg"
    at.run(timeout=180)
    assert at.exception == []
    assert any(e.label == "Simular" for e in at.expander)
    assert "Fuglevand" in _texts(at)
