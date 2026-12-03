"""
«Sano» desde una sola fuente (Unificación 4, 2026-11-05) y, desde el 2026-12-02, con cifras citadas (escenarios
citados, Art. I): el estado basal en normoxia de Halliwill 2003 (FC 61.2, FR 12.9, SpO₂ 98.8; 12 adultos sanos).
La variabilidad por semilla se retiró con los rangos sin cita: una media publicada no es una distribución que se
pueda muestrear sin inventarla. El motor, el banco de casos y el preset del organismo leen la misma fuente.
"""

import random
from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

from app.engines.simulation_engine import SimulationEngine, SimulationScenario
from src.clinical import healthy_baseline as hb
from src.signals.ecg.arrhythmia_types import SINUS_NORMAL_RANGE_BPM

CITED = {"hr": 61.2, "respiratory_rate": 12.9, "spo2": 98.8}


def _healthy(seed=0):
    return SimulationEngine(seed=seed).simulate_scenario(SimulationScenario.HEALTHY)


def test_healthy_is_the_cited_state_whatever_the_seed_and_the_global_numpy_state():
    for seed in (0, 5, 40):
        np.random.seed(seed)
        (t,) = _healthy(seed)
        assert {"hr": t.hr, "respiratory_rate": t.respiratory_rate, "spo2": t.spo2} == CITED
    assert hb.HEALTHY_VARIABLES == CITED and hb.instance(9) == CITED


def test_no_random_is_left_in_the_healthy_path():
    assert "random" not in Path("app/engines/simulation_engine.py").read_text(encoding="utf-8")
    assert "random" not in Path("src/clinical/healthy_baseline.py").read_text(encoding="utf-8")


def test_healthy_heart_rate_lives_inside_the_canonical_normal_sinus_range():
    lo, hi = SINUS_NORMAL_RANGE_BPM
    assert lo <= CITED["hr"] <= hi


def test_the_declaration_names_the_source_and_says_it_does_not_vary():
    text = hb.declare_instance()
    assert "Halliwill" in text and "PMID 12897165" in text and "No varía con la semilla" in text


def test_scenario_simulator_ui_declares_the_cited_healthy_state(tmp_path):
    from app.utils import patient_session
    from domain.physiology.state import create_patient, init_db, make_engine, make_session_factory

    engine = make_engine(tmp_path / "healthy_ui.db")
    init_db(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        patient_id = create_patient(session, display_name="Paciente prueba sano")

    def _script():
        from app.engines.digital_twin_organism import DigitalTwinOrganism
        from app.supermodules.twin_shell.pages import render_ups_scenario_simulator

        render_ups_scenario_simulator(DigitalTwinOrganism())

    at = AppTest.from_function(_script)
    at.session_state[patient_session._SESSION_FACTORY_KEY] = factory
    at.session_state[patient_session._PATIENT_ID_KEY] = patient_id
    at.run(timeout=60)
    assert at.exception == [], at.exception
    at.selectbox(key="twin_shell_rich_scenario_select").set_value(SimulationScenario.HEALTHY)
    at.run(timeout=60)
    assert any("61.2 lpm" in i.value and "Halliwill" in i.value for i in at.info)
    assert not [n for n in at.number_input if n.key == "twin_shell_rich_arrhythmia_seed"]   # sin semilla en «sano»


def test_the_organism_healthy_preset_uses_the_cited_values():
    from app.engines.digital_twin_organism import DigitalTwinOrganism

    organism = DigitalTwinOrganism()
    organism.create_patient_scenario("healthy")
    heart, lungs = organism.organs["heart"].metrics.signals, organism.organs["lungs"].metrics.signals
    assert heart["heart_rate"] == CITED["hr"] and "hrv" not in heart
    assert lungs["respiratory_rate"] == CITED["respiratory_rate"] and lungs["spo2"] == CITED["spo2"]


def test_a_healthy_case_shows_the_cited_state(tmp_path):
    from domain.physiology.scenarios.case_bank import generate_case
    from domain.physiology.state import init_db, make_engine, make_session_factory

    engine = make_engine(tmp_path / "healthy_case.db")
    init_db(engine)
    with make_session_factory(engine)() as session:
        case = generate_case(session, scenario=SimulationScenario.HEALTHY, rng=random.Random(40))
    assert case.state.cardiovascular.get("heart_rate").value == CITED["hr"]
    assert case.parametros["estado_elegido"] == "normoxia" and "semilla_instancia" not in case.parametros
