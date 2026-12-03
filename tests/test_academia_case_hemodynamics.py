"""
Learning Hub — Conexión de la PA calculada del motor hemodinámico al modo
caso clínico de Academia (2026-08-06).

Cubre la lógica exacta que vive en
`app/supermodules/academia/pages.py::render_synthetic_case_section()` (el
manejador de "🆕 Nuevo caso sintético"), replicada aquí sin Streamlit:
para los 3 escenarios de `HEMODYNAMIC_MODEL_ENABLED_SCENARIOS` (healthy,
hypertension, sepsis), el caso generado por `case_bank.generate_case()`
recibe la PA calculada del lazo cerrado, adjuntada al snapshot EXACTO del
estado mostrado -- para los demás, el caso queda igual.

Escenarios citados (2026-12-02): el caso muestra siempre el último estado citado (en la sepsis, el choque séptico) y
la hipertensión no tiene una FC citada, así que no recibe PA calculada: solo su referencia de presión.

2026-08-06 (réplica a Twin OS): `_attach_calculated_pa_to_case()` y
`_build_pa_findings()` ya NO se replican a mano en este archivo -- se
importan directo de `app.supermodules.twin_shell.pages`, donde se
extrajeron para que Academia y Twin OS (`tests/test_twin_shell_case_hemodynamics.py`)
compartan exactamente la misma función, no una copia que pueda divergir."""

import pytest

from src.clinical import sepsis_trajectory
from app.engines.simulation_engine import SimulationScenario
from app.supermodules.twin_shell.pages import (
    _attach_calculated_pa_to_case,
    _build_pa_findings,
)
from domain.physiology.hemodynamics import (
    HEMODYNAMIC_MODEL_ENABLED_SCENARIOS,
    HEMODYNAMIC_MODEL_VALIDATED_CONFIDENCE,
    compute_and_attach_closed_loop_pressure,
)
from domain.physiology.scenarios.case_bank import generate_case
from domain.physiology.state import (
    Provenance,
    get_snapshot_id_at,
    get_state_by_snapshot_id,
    init_db,
    make_engine,
    make_session_factory,
)


def _session_factory(path):
    engine = make_engine(path)
    init_db(engine)
    return make_session_factory(engine)


def _generate_case_with_calculated_pa(session, scenario, rng):
    """Réplica exacta de la lógica del manejador "Nuevo caso sintético" en
    `academia/pages.py` -- llama a la MISMA función compartida que usa el
    código real, no una copia."""
    case = generate_case(session, scenario=scenario, rng=rng)
    case_state, case_references = _attach_calculated_pa_to_case(
        session, case.patient_id, case.scenario.value, case.state, source_detail="test:academia_synthetic_case",
    )
    return case, case_state, case_references


import random


def test_healthy_receives_calculated_pa_labeled_with_provenance(tmp_path):
    SessionLocal = _session_factory(tmp_path / "academia_case_healthy.db")
    with SessionLocal() as session:
        _, case_state, _ = _generate_case_with_calculated_pa(session, SimulationScenario.HEALTHY, rng=random.Random(0))
    for name in ("systolic_bp_modelo", "diastolic_bp_modelo", "map_modelo"):
        descriptor = case_state.cardiovascular.get(name)
        assert descriptor is not None, name
        assert descriptor.provenance == Provenance.MODELO_HEMODINAMICO
        assert descriptor.confidence == pytest.approx(HEMODYNAMIC_MODEL_VALIDATED_CONFIDENCE)


def test_hypertension_without_a_cited_heart_rate_keeps_only_its_reference(tmp_path):
    SessionLocal = _session_factory(tmp_path / "academia_case_hypertension.db")
    with SessionLocal() as session:
        _, case_state, references = _generate_case_with_calculated_pa(
            session, SimulationScenario.HYPERTENSION, rng=random.Random(0))
    assert case_state.cardiovascular.get("heart_rate") is None and case_state.cardiovascular.get("map_modelo") is None
    assert {r.descriptor for r in references} == {"systolic_bp", "diastolic_bp", "map"}


def test_sepsis_case_is_the_septic_shock_state_with_calculated_pa(tmp_path):
    """El caso de sepsis es el estado «choque séptico» (FC 110, Wolfertz 2022): la PA calculada existe (regla firmada:
    solo en shock), cae por debajo de PAM 65 y coexiste con la referencia Sepsis-3."""
    SessionLocal = _session_factory(tmp_path / "academia_case_sepsis.db")
    with SessionLocal() as session:
        case, case_state, references = _generate_case_with_calculated_pa(
            session, SimulationScenario.SEPSIS, rng=random.Random(3))
    hr = case_state.cardiovascular.get("heart_rate")
    assert sepsis_trajectory.horizon_from_source_detail(hr.source_detail) == "choque_septico"
    map_modelo = case_state.cardiovascular.get("map_modelo")
    assert map_modelo.provenance == Provenance.MODELO_HEMODINAMICO and map_modelo.value < 65.0
    pa_findings = _build_pa_findings(case_state, references, "sepsis")
    assert [f.name for f in pa_findings] == [
        "PA calculada por el modelo hemodinámico",
        "PA de referencia clínica (guía citada)",
        "Nota sobre la posible divergencia entre las dos PA",
    ]
    divergence = pa_findings[2]
    assert "no como una contradicción" in divergence.meaning
    assert "NUNCA declares una 'correcta' y la otra 'incorrecta'" in divergence.meaning
    assert "NUNCA ajustes ninguna de las dos" in divergence.meaning
    assert "Sepsis-3" in divergence.meaning and "PARA ESTE paciente concreto" in divergence.meaning


def test_the_calculated_pa_is_attached_to_the_snapshot_of_the_shown_state(tmp_path):
    SessionLocal = _session_factory(tmp_path / "academia_case_exact_state.db")
    with SessionLocal() as session:
        case, _, _ = _generate_case_with_calculated_pa(session, SimulationScenario.HEALTHY, rng=random.Random(1))
        snapshot_id = get_snapshot_id_at(session, case.patient_id, case.state.timestamp)
        assert get_state_by_snapshot_id(session, snapshot_id).cardiovascular.get("map_modelo") is not None


@pytest.mark.parametrize(
    "scenario",
    [s for s in SimulationScenario if s.value not in HEMODYNAMIC_MODEL_ENABLED_SCENARIOS],
)
def test_the_non_enabled_scenarios_get_no_calculated_pa_nor_divergence_and_no_exception(tmp_path, scenario):
    SessionLocal = _session_factory(tmp_path / f"academia_case_{scenario.value}.db")
    with SessionLocal() as session:
        _, case_state, references = _generate_case_with_calculated_pa(session, scenario, rng=random.Random(0))
    for name in ("systolic_bp_modelo", "diastolic_bp_modelo", "map_modelo"):
        assert case_state.cardiovascular.get(name) is None
    assert case_state.cardiovascular.descriptors or case_state.respiratory.descriptors   # el caso sigue intacto
    assert _build_pa_findings(case_state, references, scenario.value) == []


def test_divergence_citation_is_correct_per_scenario_not_hardcoded_to_sepsis(tmp_path):
    expectations = {
        "sepsis": {"must_contain": ["Sepsis-3", "shock"], "must_not_contain": ["ACC/AHA"]},
        "healthy": {
            "must_contain": ["ACC/AHA", "no un umbral de ninguna categoría patológica"],
            "must_not_contain": ["Sepsis-3"],
        },
    }
    SessionLocal = _session_factory(tmp_path / "academia_case_divergence_citation.db")
    with SessionLocal() as session:
        for scenario_value, expectation in expectations.items():
            _, case_state, references = _generate_case_with_calculated_pa(
                session, SimulationScenario(scenario_value), rng=random.Random(0))
            pa_findings = _build_pa_findings(case_state, references, scenario_value)
            divergence = next(f for f in pa_findings if f.name == "Nota sobre la posible divergencia entre las dos PA")
            ref_map = next(r for r in references if r.descriptor == "map")
            assert ref_map.citation in divergence.meaning
            for phrase in expectation["must_contain"]:
                assert phrase in divergence.meaning, f"{scenario_value}: falta {phrase!r}"
            for phrase in expectation["must_not_contain"]:
                assert phrase not in divergence.meaning, f"{scenario_value}: no debería contener {phrase!r}"
