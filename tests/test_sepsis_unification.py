"""
Escenarios citados (2026-12-02): la sepsis son dos estados citados (Wolfertz 2022, mediana al llegar a urgencias):
«sepsis» (FC 99) y «choque séptico» (FC 110). Antes, Unificación 2 (2026-10-31): sepsis desde UNA trayectoria canónica (`src/clinical/sepsis_trajectory.py`). Cubre la
no-divergencia entre los lugares que simulan sepsis (simulador, punto aplicado al organismo, estado persistido en
el UPS). La cadena FC -> lazo cerrado -> PA se retiró el 2026-12-03 (tanda R11: el lazo propio no está validado); lo
fija `tests/test_hemodinamica_retirada.py`.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.engines.digital_twin_organism import DigitalTwinOrganism
from app.engines.simulation_engine import SimulationEngine, SimulationScenario
from domain.physiology.scenarios import SCENARIOS
from domain.physiology.state import init_db, make_engine, make_session_factory
from src.clinical import sepsis_trajectory as sepsis

_STATES = list(sepsis.HORIZON_PHASES)            # ["sepsis", "choque_septico"]
_VITALS = ("hr", "respiratory_rate", "spo2")


def _session_factory(tmp_path):
    engine = make_engine(Path(str(tmp_path / "sepsis.db")))
    init_db(engine)
    return make_session_factory(engine)


# --- Una sola fuente ------------------------------------------------------------------

def test_the_engine_timeline_is_exactly_the_cited_states():
    timeline = SimulationEngine().simulate_scenario(SimulationScenario.SEPSIS)
    assert [t.time_point for t in timeline] == _STATES
    for step in timeline:
        cited = sepsis.horizon_vitals(step.time_point)
        for name in _VITALS:
            assert getattr(step, name) == pytest.approx(cited[name]), (step.time_point, name)


def test_the_states_are_deterministic_and_cited():
    first = [(t.hr, t.spo2) for t in SimulationEngine(seed=0).simulate_scenario(SimulationScenario.SEPSIS)]
    again = [(t.hr, t.spo2) for t in SimulationEngine(seed=99).simulate_scenario(SimulationScenario.SEPSIS)]
    assert first == again == [(99.0, 96.0), (110.0, 94.0)]
    assert "Wolfertz" in sepsis.declare_trajectory() and "PMID 36325382" in sepsis.declare_trajectory()
    assert [sepsis.phase_of(h) for h in _STATES] == ["sepsis", "shock"]


@pytest.mark.parametrize("horizon", _STATES)
def test_the_applied_state_and_the_simulator_give_the_same_values(horizon):
    organism = DigitalTwinOrganism()
    organism.apply_sepsis(horizon)
    heart, lungs = (organism.organs[o].metrics.signals for o in ("heart", "lungs"))
    cited = sepsis.horizon_vitals(horizon)
    assert heart["heart_rate"] == pytest.approx(cited["hr"]) and "hrv" not in heart
    assert lungs["respiratory_rate"] == pytest.approx(cited["respiratory_rate"])
    assert lungs["spo2"] == pytest.approx(cited["spo2"])


def test_the_old_sepsis_tables_are_retired_not_silently_ignored():
    with pytest.raises(ValueError, match="apply_sepsis"):
        DigitalTwinOrganism().create_patient_scenario("sepsis")
    assert "sepsis_temprana" not in SCENARIOS and not any("sepsis" in name for name in SCENARIOS)
    organism_source = Path("app/engines/digital_twin_organism.py").read_text(encoding="utf-8")
    assert "'respiratory_rate': 28, 'spo2': 92" not in organism_source


# --- La UI declara los estados ------------------------------------------------------------------

def test_quick_apply_panel_applies_a_state_and_declares_its_phase():
    def _script():
        import streamlit as st
        from app.engines.digital_twin_organism import DigitalTwinOrganism
        from app.supermodules.twin_shell.pages import render_scenario_and_interventions

        if "org" not in st.session_state:
            st.session_state.org = DigitalTwinOrganism()
        render_scenario_and_interventions(st.session_state.org)

    at = AppTest.from_function(_script)
    at.run(timeout=60)
    assert at.exception == []
    assert not any(b.key == "twin_shell_scenario_sepsis" for b in at.button), "el preset de sepsis ya no existe"
    at.selectbox(key="twin_shell_sepsis_horizon").set_value("choque_septico")
    at.button(key="twin_shell_sepsis_apply").click()
    at.run(timeout=60)
    text = " ".join(i.value for i in at.info)
    assert "estado choque_septico" in text and "fase shock" in text
    assert at.session_state["org"].organs["heart"].metrics.signals["heart_rate"] == pytest.approx(110.0)


def test_scenario_simulator_declares_the_cited_states_only_for_sepsis(tmp_path):
    from app.utils import patient_session
    from domain.physiology.state import create_patient

    factory = _session_factory(tmp_path)
    with factory() as session:
        patient_id = create_patient(session, display_name="Paciente prueba sepsis")

    def _script():
        from app.engines.digital_twin_organism import DigitalTwinOrganism
        from app.supermodules.twin_shell.pages import render_ups_scenario_simulator

        render_ups_scenario_simulator(DigitalTwinOrganism())

    at = AppTest.from_function(_script)
    at.session_state[patient_session._SESSION_FACTORY_KEY] = factory
    at.session_state[patient_session._PATIENT_ID_KEY] = patient_id
    at.run(timeout=60)
    assert at.exception == [], at.exception
    assert not any("Dos grupos distintos" in i.value for i in at.info)

    at.selectbox(key="twin_shell_rich_scenario_select").set_value(SimulationScenario.SEPSIS)
    at.run(timeout=60)
    text = " ".join(i.value for i in at.info)
    assert "Dos grupos distintos" in text and "Wolfertz" in text
    assert "| Choque séptico, al llegar a urgencias | 42 pacientes | 110 lpm | 20 rpm | 94 % | sin dato |" in text
    assert "Presión arterial y gasto cardiaco: no se calculan" in text and "Ursino 1998" in text
