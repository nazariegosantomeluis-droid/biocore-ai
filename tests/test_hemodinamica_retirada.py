"""Tanda R11 (2026-12-03; Art. I): la presión arterial y el gasto cardiaco del lazo cerrado propio se retiraron de la app.

Decisión firmada por Luis («resuelve las abiertas (firmo todo)», sobre `docs/evolution/04_INVENTARIO_VALIDACION.md`): el
lazo cerrado de `domain/physiology/hemodynamics/` es propio y no está validado; lo reemplazará Ursino 1998 (PMID 9815081).
Ninguna página lo corre, ninguna escribe su PA al UPS y el narrador recibe el motivo en lugar de una cifra. Reemplaza a
`test_academia_case_hemodynamics.py`, `test_twin_shell_case_hemodynamics.py`, `test_what_if.py` y
`test_baroreflex_visible.py`, que fijaban el comportamiento anterior.
"""

import random
import re
import subprocess
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.engines.digital_twin_organism import NOT_MODELED, DigitalTwinOrganism
from app.engines.simulation_engine import SimulationScenario
from app.utils.hemodynamics_retired import RETIRED_REASON, URSINO_1998
from domain.physiology.scenarios.case_bank import generate_case
from domain.physiology.state import init_db, make_engine, make_session_factory

PA_NAMES = ("systolic_bp_modelo", "diastolic_bp_modelo", "map_modelo")


def _factory(path):
    engine = make_engine(path)
    init_db(engine)
    return make_session_factory(engine)


def test_the_reason_names_the_replacement_with_its_pubmed_record():
    assert "Ursino 1998" in RETIRED_REASON and "PMID 9815081" in RETIRED_REASON
    assert "doi:10.1152/ajpheart.1998.275.5.H1733" in URSINO_1998 and "H1733-47" in URSINO_1998


def test_no_app_module_runs_the_closed_loop():
    """La app no importa el motor: lo que no corre no puede mostrarse ni guardarse."""
    out = subprocess.run(["git", "grep", "-l", "-E", r"physiology\.hemodynamics|run_closed_loop|"
                          r"compute_and_attach_closed_loop_pressure", "--", "app", "educational"],
                         capture_output=True, text=True).stdout.split()
    assert out == [], out
    assert not Path("app/supermodules/twin_shell/baroreflex_panel.py").exists()


@pytest.mark.parametrize("scenario", list(SimulationScenario))
def test_every_case_has_no_calculated_pa_and_the_narrator_gets_the_reason(tmp_path, scenario):
    from app.supermodules.twin_shell.pages import (
        PA_RETIRED_FINDING_NAME, _build_pa_findings, _cited_references_for_case,
    )

    with _factory(tmp_path / "caso.db")() as session:
        case = generate_case(session, scenario=scenario, rng=random.Random(0))
        refs = _cited_references_for_case(session, case.patient_id, case.state)
    assert all(case.state.cardiovascular.get(n) is None for n in PA_NAMES)
    findings = _build_pa_findings(case.state, refs, scenario.value)
    assert findings[0].name == PA_RETIRED_FINDING_NAME and findings[0].value == "no disponible"
    assert RETIRED_REASON in findings[0].meaning and "NO inventes" in findings[0].meaning
    assert not re.search(r"\d+\s*/\s*\d+|PAM\s*\d", findings[0].value)
    assert [f.name for f in findings[1:]] == (["PA de referencia clínica (guía citada)"]
                                               if any(r.descriptor == "map" for r in refs) else [])


@pytest.mark.parametrize("scenario,source", [("sepsis", "Sepsis-3"), ("hypertension", "ACC/AHA"),
                                             ("healthy", "ACC/AHA")])
def test_the_cited_reference_still_reaches_the_narrator_with_its_own_citation(tmp_path, scenario, source):
    from app.supermodules.twin_shell.pages import _build_pa_findings, _cited_references_for_case

    with _factory(tmp_path / "ref.db")() as session:
        case = generate_case(session, scenario=SimulationScenario(scenario), rng=random.Random(0))
        refs = _cited_references_for_case(session, case.patient_id, case.state)
    ref_map = next(r for r in refs if r.descriptor == "map")
    finding = _build_pa_findings(case.state, refs, scenario)[1]
    assert finding.value == f"PAM {ref_map.value:.0f} mmHg" and ref_map.citation in finding.meaning
    assert source in ref_map.citation


def test_academia_and_twin_share_the_same_functions():
    from app.supermodules.academia import pages as academia
    from app.supermodules.twin_shell import pages as twin

    assert academia._build_pa_findings is twin._build_pa_findings
    assert academia._cited_references_for_case is twin._cited_references_for_case


def test_the_cardiac_output_is_not_modeled_in_any_sepsis_state():
    for horizon in ("sepsis", "choque_septico"):
        organism = DigitalTwinOrganism()
        declaration = organism.apply_sepsis(horizon)
        assert organism.cardiac_output_label() == NOT_MODELED
        assert "Presión arterial y gasto cardiaco: no se calculan" in declaration
        assert "Gasto Cardíaco: no modelado" in organism.generate_clinical_summary()


def test_the_detective_offers_no_pressure_clue():
    from app.supermodules.detective import pages as D

    assert [c for c, _ in D.CLUES] == [D.CLUE_VITALS, D.CLUE_HRV, D.CLUE_EVENTS]
    assert not hasattr(D, "CLUE_PA")


def test_the_heart_unit_has_no_what_if_station():
    from app.supermodules.ruta import corazon

    assert [s.key for s in corazon.UNIT.stations] == ["paciente", "concepto", "observa", "mide", "practica",
                                                      "concepto_12", "cierre"]


def test_the_integration_unit_declares_the_pressure_as_pending():
    from app.supermodules.ruta import integracion

    assert any("Ursino 1998" in why for _, why in integracion.UNIT.pending)


def _app_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
    return " ".join(str(p) for p in parts)


def test_the_what_if_page_says_why_it_is_empty_and_grades_nothing():
    at = AppTest.from_file(str(Path("app/main.py").resolve()))
    at.session_state["biocore_start_page"] = "what-if"
    at.run(timeout=120)
    assert at.exception == []
    text = _app_text(at)
    assert "Volverá con el modelo de Ursino 1998" in text and RETIRED_REASON in text
    assert not at.selectbox and not at.slider and [r.key for r in at.radio] == ["biocore_lang"]


def test_the_twin_page_has_no_baroreflex_panel_and_no_calculated_pa():
    at = AppTest.from_file(str(Path("app/main.py").resolve()))
    at.session_state["biocore_start_page"] = "gemelo"
    at.run(timeout=180)
    assert at.exception == []
    assert not any("Barorreflejo" in e.label for e in at.expander)
    assert "PA calculada" not in _app_text(at)


def test_the_scenario_simulator_writes_no_calculated_pa(tmp_path):
    from app.utils import patient_session
    from domain.physiology.state import create_patient, get_latest_state

    factory = _factory(tmp_path / "sim.db")
    with factory() as session:
        patient_id = create_patient(session, display_name="Paciente prueba R11")

    def _script():
        from app.engines.digital_twin_organism import DigitalTwinOrganism
        from app.supermodules.twin_shell.pages import render_ups_scenario_simulator

        render_ups_scenario_simulator(DigitalTwinOrganism())

    at = AppTest.from_function(_script)
    at.session_state[patient_session._SESSION_FACTORY_KEY] = factory
    at.session_state[patient_session._PATIENT_ID_KEY] = patient_id
    at.run(timeout=60)
    at.selectbox(key="twin_shell_rich_scenario_select").set_value(SimulationScenario.HEALTHY)
    at.run(timeout=60)
    run_button = next(b for b in at.button if b.key and "run" in b.key)
    run_button.click()
    at.run(timeout=120)
    assert at.exception == []
    with factory() as session:
        pid = at.session_state[patient_session._PATIENT_ID_KEY]
        state = get_latest_state(session, pid)
    assert state is not None and state.cardiovascular.get("heart_rate") is not None
    assert all(state.cardiovascular.get(n) is None for n in PA_NAMES)
