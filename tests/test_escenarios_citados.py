"""Escenarios citados (validación de simulaciones, tanda R6, 2026-12-02, Art. I).

Decisión de Luis: «Estados citados». Cada escenario es uno o dos estados publicados, cada cifra sale de su fuente
(`src/clinical/cited_scenarios.py`, evidencia en `docs/evolution/05_ESCENARIOS_CITADOS.md`); lo que la fuente no mide
no se escribe al UPS; los escenarios sin fuente se retiraron.
"""

import json
import random
from pathlib import Path

import pytest

from app.engines.digital_twin_organism import DigitalTwinOrganism
from app.engines.simulation_engine import ARRHYTHMIA_SCENARIO_TYPE, SimulationEngine, SimulationScenario
from src.clinical import cited_scenarios as C
from src.clinical import healthy_baseline, sepsis_trajectory
from src.signals.ecg.arrhythmia_types import ARRHYTHMIA_TYPES, SINUS_RHYTHM_TYPES, instance_hr

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "docs/evolution/05_ESCENARIOS_CITADOS.md").read_text(encoding="utf-8")


def test_the_retired_scenarios_are_gone_and_the_cited_ones_are_the_enum():
    values = {s.value for s in SimulationScenario}
    for retired in C.RETIRED:
        assert retired not in values
    assert values == set(C.SCENARIOS) | {f"arrhythmia_{k}" for k in ARRHYTHMIA_TYPES}


@pytest.mark.parametrize("key, state, hr, rr, spo2, ahi", [
    ("healthy", "normoxia", 61.2, 12.9, 98.8, None),
    ("hypoxia", "hipoxia", 74.7, 14.1, 85.7, None),
    ("infection", "infeccion", 90.0, 18.0, 97.0, None),
    ("sepsis", "sepsis", 99.0, 18.0, 96.0, None),
    ("sepsis", "choque_septico", 110.0, 20.0, 94.0, None),
    ("copd", "exacerbacion", 98.0, 24.0, None, None),
    ("apnea", "aos_grave", None, None, 91.0, 55.0),
    ("hypertension", "hipertension", None, None, None, None),
])
def test_each_state_carries_exactly_the_published_figures(key, state, hr, rr, spo2, ahi):
    st = C.state(key, state)
    assert (st.hr, st.respiratory_rate, st.spo2, st.ahi) == (hr, rr, spo2, ahi)


def test_every_source_has_its_pmid_and_doi_in_the_evidence_document():
    for s in C.SCENARIOS.values():
        if s.source.pmid:
            assert f"PMID {s.source.pmid}" in DOC and s.source.doi in DOC, s.key
            assert s.source.read == "texto completo"


def test_arrhythmia_rates_are_the_ptbxl_medians_and_p10_p90():
    v = json.loads((ROOT / "data/reference_signals/ptbxl_12lead_validation.json").read_text(encoding="utf-8"))
    for t in list(ARRHYTHMIA_TYPES.values()) + list(SINUS_RHYTHM_TYPES.values()):
        p10, p50, p90, n = v["measures"][t.ptbxl_class]["hr_bpm"]
        assert (t.hr_min_bpm, t.nominal_hr_bpm, t.hr_max_bpm, t.n_records) == (p10, p50, p90, n), t.key
        assert instance_hr(t.key, 0) == t.nominal_hr_bpm
        assert t.hr_min_bpm <= instance_hr(t.key, 7) <= t.hr_max_bpm


def test_the_engine_returns_the_cited_states_in_order_and_nothing_else():
    timeline = SimulationEngine().simulate_scenario(SimulationScenario.HYPOXIA)
    assert [t.time_point for t in timeline] == ["normoxia", "hipoxia"]
    assert [t.minutes_elapsed for t in timeline] == [0, 1]
    for scenario, type_key in ARRHYTHMIA_SCENARIO_TYPE.items():
        (t,) = SimulationEngine().simulate_scenario(scenario)
        assert t.hr == ARRHYTHMIA_TYPES[type_key].nominal_hr_bpm and t.respiratory_rate is None and t.spo2 is None
    assert not hasattr(timeline[0], "hrv") and not hasattr(timeline[0], "global_health")


def test_what_the_source_does_not_measure_is_not_written_to_the_ups(tmp_path):
    from domain.physiology.scenarios.rich_engine import run_rich_scenario
    from domain.physiology.state import create_patient, init_db, make_engine, make_session_factory

    engine = make_engine(tmp_path / "ups.db")
    init_db(engine)
    with make_session_factory(engine)() as session:
        pid = create_patient(session, display_name="apnea")
        (step,) = list(run_rich_scenario(session, pid, SimulationScenario.APNEA, DigitalTwinOrganism(), False))
    resp, cv = step.state.respiratory, step.state.cardiovascular
    assert resp.get("spo2").value == 91.0 and resp.get("ahi").value == 55.0
    assert resp.get("respiratory_rate") is None and cv.get("heart_rate") is None
    assert resp.get("spo2").source_detail.endswith(":horizonte:aos_grave")


def test_the_case_bank_shows_the_state_that_defines_the_picture(tmp_path):
    from domain.physiology.scenarios.case_bank import generate_case
    from domain.physiology.state import init_db, make_engine, make_session_factory

    engine = make_engine(tmp_path / "ups.db")
    init_db(engine)
    with make_session_factory(engine)() as session:
        case = generate_case(session, SimulationScenario.SEPSIS, random.Random(1))
    assert case.parametros["estado_elegido"] == "choque_septico"
    assert case.state.cardiovascular.get("heart_rate").value == 110.0


def test_healthy_and_sepsis_sources_read_from_the_cited_table():
    assert healthy_baseline.instance(123) == {"hr": 61.2, "respiratory_rate": 12.9, "spo2": 98.8}
    assert "Halliwill" in healthy_baseline.declare_instance()
    assert sepsis_trajectory.horizon_vitals("choque_septico") == {"hr": 110.0, "respiratory_rate": 20.0, "spo2": 94.0}
    assert sepsis_trajectory.phase_of("choque_septico") in sepsis_trajectory.PA_MODEL_PHASES
    assert sepsis_trajectory.phase_of("sepsis") not in sepsis_trajectory.PA_MODEL_PHASES
    assert "Wolfertz" in sepsis_trajectory.declare_trajectory()


def test_the_organism_presets_send_only_cited_values():
    o = DigitalTwinOrganism()
    o.create_patient_scenario("copd")
    assert o.organs["heart"].metrics.signals["heart_rate"] == 98.0
    assert o.organs["lungs"].metrics.signals["respiratory_rate"] == 24.0
    assert "spo2" not in o.organs["lungs"].metrics.signals
