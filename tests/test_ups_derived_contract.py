"""Frente cardiovascular, tanda C0 (2026-11-12, Art. I): contrato de escritura de derivados en la frontera del UPS.

REGLA: un valor derivado se escribe al UPS solo si TODAS las entradas de su fórmula llegaron en ese snapshot; una constante
que nadie calcula (`cardiac_output`), el eco de un default (`rhythm_stability`), un duplicado de la SpO2 con otro nombre
(`tissue_oxygenation`) y la potencia alfa fabricada desde el slider de estrés de Twin OS no se escriben nunca.
El punto único de verdad es `domain/physiology/state/derived_contract.py`, consultado solo por el builder. Todo contra
bases TEMPORALES.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.engines.digital_twin_organism import DigitalTwinOrganism
from domain.physiology.state import (
    Provenance,
    create_patient,
    from_digital_twin_organism,
    get_latest_state,
    init_db,
    make_engine,
    make_session_factory,
)
from domain.physiology.state.derived_contract import (
    DERIVED_CONTRACT,
    accepted_band_powers,
    contract_rows,
    derived_is_writable,
)

MAIN = str(Path("app/main.py").resolve())
NEVER_WRITTEN = {"cardiac_output", "rhythm_stability", "tissue_oxygenation", "perfusion_index",
                 # fase 0 (2026-11-13): sustituidos por puntos NEWS2 o copias con otro nombre de una entrada
                 "hypoxia_risk", "apnea_risk", "mental_workload", "stress_perception", "cognitive_fatigue", "attention",
                 "sleepiness", "neuromuscular_efficiency", "movement_smoothness"}


@pytest.fixture
def ups(tmp_path):
    engine = make_engine(tmp_path / "c0.db")
    init_db(engine)
    sf = make_session_factory(engine)
    with sf() as s:
        pid = create_patient(s, display_name="contrato C0")
    return sf, pid


def _fields(state):
    return {dom: set(ds.descriptors) for dom, ds in state.all_domains().items() if ds.descriptors}


def _state_from(sensors, confidence=None):
    organism = DigitalTwinOrganism()
    organism.update_from_sensors(sensors)
    return from_digital_twin_organism(organism, "p", provenance=Provenance.SIMULACION, confidence=confidence)


def _press(ups, hub, page, key, before=None):
    sf, pid = ups
    at = AppTest.from_file(MAIN, default_timeout=240)
    from app.main import LEGACY_ENTRIES

    at.session_state["biocore_start_page"] = LEGACY_ENTRIES[page][0]   # menú por intención (tanda 1 de la fase 1)
    at.session_state["twin_shell_ups_session_factory"] = sf
    at.session_state["twin_shell_ups_patient_id"] = pid
    at.run()
    if before is not None:
        before(at)
    buttons = [b for b in at.button if b.key == key]
    assert buttons, f"no hay botón {key} en {page}"
    buttons[0].click().run()
    assert at.exception == [], at.exception
    with sf() as s:
        state = get_latest_state(s, pid)
    assert state is not None, f"{page}: no persistió ningún snapshot"
    return at, state


# ------------------------------------------------------------------------------------------------ la tabla del contrato
def test_the_contract_table_declares_what_is_never_written_and_cites_the_organism_formula():
    never = {(d, f) for d, fields in DERIVED_CONTRACT.items() for f, r in fields.items() if r.never_reason}
    # Fase 1 (decisiones 1-3): health_score, myocardial_stress, rhythm_stability y cardiac_output ya no se escriben desde
    # el organismo; tissue_oxygenation (= SpO2 con otro nombre) tampoco.
    # Fase 0 (decisión 6): respiratorio solo conserva los puntos NEWS2 y el índice pulmonar (FR + SpO₂ + AHI);
    # neurológico y muscular no escriben ningún derivado.
    assert never == {
        ("cardiovascular", "health_score"), ("cardiovascular", "myocardial_stress"),
        ("cardiovascular", "rhythm_stability"), ("cardiovascular", "cardiac_output"),
        ("respiratory", "tissue_oxygenation"), ("respiratory", "risk_score"), ("respiratory", "hypoxia_risk"),
        ("respiratory", "apnea_risk"), ("respiratory", "health_score"),
    } | {("neurological", f) for f in DERIVED_CONTRACT["neurological"]} | {("muscular", f) for f in DERIVED_CONTRACT["muscular"]}
    for domain, field, needs, why in contract_rows():
        assert "digital_twin_organism.py" in why or "calculators.py" in why, (domain, field)   # fórmula o cita
        assert needs, (domain, field)
    # riesgo cardiaco = puntos NEWS2 del pulso, única entrada `heart_rate`
    assert derived_is_writable("cardiovascular", "news2_pulse_points", {"heart_rate"})
    assert not derived_is_writable("cardiovascular", "news2_pulse_points", {"hrv"})
    for retired in ("health_score", "myocardial_stress", "rhythm_stability", "cardiac_output"):
        assert not derived_is_writable("cardiovascular", retired, {"heart_rate", "hrv", "complexity", retired})
    assert DERIVED_CONTRACT["cardiovascular"]["cardiac_output"].only_from.startswith("motor hemodinámico")
    assert not derived_is_writable("neurological", "attention", {"attention", "relaxation_level", "alpha_power"})  # NUNCA (fase 0)
    assert derived_is_writable("respiratory", "news2_spo2_scale1_points", {"spo2"})
    with pytest.raises(KeyError):                                   # un derivado sin contrato no se escribe
        derived_is_writable("cardiovascular", "inventado", {"heart_rate"})


def test_every_derived_descriptor_the_builder_can_emit_is_in_the_contract_and_never_a_never_field():
    full = {
        "ecg": {"heart_rate": 72, "hrv": 40, "complexity": 60},
        "respiratory": {"respiratory_rate": 16, "spo2": 97, "ahi": 2},
        "eeg": {"delta_power": 1, "theta_power": 2, "alpha_power": 10, "beta_power": 5, "gamma_power": 1,
                "stress_level": 30, "relaxation_level": 60},
        "emg": {"activation": 30, "efficiency": 80, "fatigue_index": 10},
    }
    state = _state_from(full)
    seen = 0
    for domain, ds in state.all_domains().items():
        for name, d in ds.descriptors.items():
            if d.provenance == Provenance.DERIVADO:
                seen += 1
                assert name in DERIVED_CONTRACT[domain], (domain, name)
                assert not DERIVED_CONTRACT[domain][name].never_reason, (domain, name)
    assert seen == 3                                                # news2 pulso, news2 FR, news2 SpO₂ (índice pulmonar retirado, tanda 0.1)
    assert not (NEVER_WRITTEN & {n for ds in state.all_domains().values() for n in ds.descriptors})


def test_presence_is_decided_by_what_arrived_not_by_the_resulting_value():
    # FC = 70 enviada de verdad (una medición puede valer 70): el derivado NEWS2 SÍ se escribe...
    sent = _state_from({"ecg": {"heart_rate": 70, "hrv": 50}})
    assert set(sent.cardiovascular.descriptors) == {"heart_rate", "hrv", "news2_pulse_points"}
    assert sent.cardiovascular.get("news2_pulse_points").value == 0
    # ...y sin FC (solo HRV) no hay derivado: el organismo ya no inventa un hr = 70.
    only_hrv = _state_from({"ecg": {"hrv": 50}})
    assert set(only_hrv.cardiovascular.descriptors) == {"hrv"}


def test_an_organism_fed_only_with_heart_rate_writes_heart_rate_and_its_news2_points_and_nothing_else():
    state = _state_from({"ecg": {"heart_rate": 72.0}})
    assert _fields(state) == {"cardiovascular": {"heart_rate", "news2_pulse_points"}}


def test_an_isolated_band_power_is_not_a_spectrum_and_a_real_spectrum_is_accepted():
    assert accepted_band_powers({"alpha_power": 52.5}) == {}
    assert set(accepted_band_powers({"alpha_power": 10.0, "beta_power": 4.0})) == {"alpha_power", "beta_power"}
    # el payload de los sliders de Twin OS: estrés + alpha fabricada sola -> el dominio neuro queda vacío
    twin_os = _state_from({"eeg": {"stress_level": 35, "alpha_power": max(0, 70 - 35 * 0.5)}})
    assert twin_os.neurological.descriptors == {}


# ------------------------------------------------------------------------------------------- ruta -> campos (exactos)
def test_route_hrv_lab_writes_heart_rate_hrv_and_news2_points_but_no_health_score_nor_rhythm_stability(ups):
    _, state = _press(ups, "Clinical Hub", "📈 HRV Analysis", "hrv_lab_save_to_ups")
    assert _fields(state) == {"cardiovascular": {"heart_rate", "hrv", "news2_pulse_points"}}
    assert state.cardiovascular.get("news2_pulse_points").provenance == Provenance.DERIVADO


def test_route_patient_pipeline_without_ahi_has_no_apnea_risk_and_no_cardiac_derivatives(ups):
    _, state = _press(ups, "Clinical Hub", "👥 Patient Pipeline", "patient_pipeline_save_state")
    # Fase 0: los puntos NEWS2 de FR y SpO₂ salen de su única entrada; sin AHI no hay índice pulmonar.
    assert _fields(state) == {
        "cardiovascular": {"heart_rate", "news2_pulse_points"},
        "respiratory": {"respiratory_rate", "spo2", "news2_respiratory_rate_points", "news2_spo2_scale1_points"},
    }
    resp = state.respiratory.descriptors
    assert "apnea_risk" not in resp and "health_score" not in resp and "risk_score" not in resp and "hypoxia_risk" not in resp


def test_route_twin_os_checkpoint_writes_no_fabricated_alpha_and_no_neurological_domain(ups):
    _, state = _press(ups, "Digital Twin OS", "🧬 Digital Twin OS", "twin_shell_body_sync")
    assert _fields(state) == {
        "cardiovascular": {"heart_rate", "hrv", "news2_pulse_points"},
        "respiratory": {"respiratory_rate", "spo2", "news2_respiratory_rate_points", "news2_spo2_scale1_points"},
    }
    assert state.neurological.descriptors == {} and state.muscular.descriptors == {}


def _eeg_live(monkeypatch):
    """Validación de simulaciones (2026-12-02): solo un equipo en vivo guarda el EEG; la prueba usa el falso."""
    from tests import eeg_live_fake as F

    F.patch(monkeypatch, F.alpha_signal)
    return lambda at: F.choose_live(at, duration=90)


def test_route_eeg_lab_writes_the_real_spectrum_and_only_derivatives_whose_inputs_arrived(ups, monkeypatch):
    _, state = _press(ups, "Clinical Hub", "🧠 EEG Neuro Lab", "eeg_lab_save_to_ups", before=_eeg_live(monkeypatch))
    neuro = set(state.neurological.descriptors)
    assert neuro - {"chi_aperiodic"} == {
        "delta_power", "theta_power", "alpha_power", "beta_power", "gamma_power", "bar", "dar", "tbr",
    }                                                               # fase 0: sin mental_workload (= beta_power con otro nombre)
    assert set(_fields(state)) == {"neurological"}


def _emg_live(monkeypatch):
    """Validación de simulaciones (2026-12-02): sin señal EMG demo; una placa en vivo falsa."""
    from tests import emg_live_fake as F

    F.patch(monkeypatch)
    return F.choose_live


def test_route_emg_lab_writes_activation_and_median_frequency_only(ups, monkeypatch):
    _, state = _press(ups, "Clinical Hub", "🦾 EMG Muscle Lab", "emg_lab_save_to_ups", before=_emg_live(monkeypatch))
    assert _fields(state) == {"muscular": {"activation", "median_frequency"}}


def test_route_respiratory_lab_no_longer_exists():
    """Validación de simulaciones (2026-12-02): el laboratorio respiratorio muestra un registro real de otra persona y
    ya no escribe al UPS (antes guardaba la FR y la SpO₂ del generador, borrado)."""
    for path in [*Path("app/supermodules/respiratory_lab").glob("*.py"), Path("app/instruments/respiracion.py")]:
        assert "save_state" not in path.read_text(encoding="utf-8"), path


def test_route_ecg_lab_writes_only_heart_rate_with_the_confidence_the_detector_computed(ups):
    # Validación de simulaciones (2026-12-02): los 61 casos sintéticos se borraron; el registro real que se guarda es uno
    # de MIT-BIH, que se descarga de PhysioNet (sin red, la prueba se omite como las de PTB-XL).
    def choose_mitbih(at):
        [r for r in at.sidebar.radio if r.label == "Origen del ECG"][0].set_value("Base de datos MIT-BIH").run()
        next(b for b in at.sidebar.button if b.label == "Cargar registro MIT-BIH").click().run()
        if not [b for b in at.button if b.key == "ecg_lab_save_to_ups"]:
            pytest.skip("omitida: requiere red a PhysioNet (no se pudo cargar el registro MIT-BIH)")

    at, state = _press(ups, "Clinical Hub", "🫀 ECG Lab", "ecg_lab_save_to_ups", before=choose_mitbih)
    assert _fields(state) == {"cardiovascular": {"heart_rate", "news2_pulse_points"}}
    hr = state.cardiovascular.get("heart_rate")
    shown = re.search(r"confianza=([0-9.]+)", " ".join(s.value for s in at.success))
    assert shown, [s.value for s in at.success]
    assert hr.confidence == pytest.approx(float(shown.group(1)), abs=0.006)     # la calculada (p. ej. 0.84)...
    assert hr.confidence != pytest.approx(0.75)                                  # ...no el punto medio fijo de la banda
    assert state.cardiovascular.get("news2_pulse_points").confidence == pytest.approx(hr.confidence)   # derivado: la MENOR


def test_all_routes_together_never_write_the_never_fields(ups, monkeypatch):
    seen = set()
    eeg_live, emg_live = _eeg_live(monkeypatch), _emg_live(monkeypatch)
    for hub, page, key in (
        ("Clinical Hub", "📈 HRV Analysis", "hrv_lab_save_to_ups"),
        ("Clinical Hub", "👥 Patient Pipeline", "patient_pipeline_save_state"),
        ("Digital Twin OS", "🧬 Digital Twin OS", "twin_shell_body_sync"),
        ("Clinical Hub", "🧠 EEG Neuro Lab", "eeg_lab_save_to_ups"),
        ("Clinical Hub", "🦾 EMG Muscle Lab", "emg_lab_save_to_ups"),
    ):
        _, state = _press(ups, hub, page, key,
                          before=eeg_live if "EEG" in page else (emg_live if "EMG" in page else None))
        seen |= {n for ds in state.all_domains().values() for n in ds.descriptors}
    assert not (seen & NEVER_WRITTEN)


# ------------------------------------------------------------------------------------ escenarios, casos y simulador
def test_sepsis_simulator_does_not_write_cardiac_output_nor_a_derived_value_with_default_inputs(ups):
    from app.engines.simulation_engine import SimulationEngine, SimulationScenario
    from domain.physiology.scenarios.rich_engine import run_rich_scenario

    sf, pid = ups
    engine_co = [s.cardiac_output for s in SimulationEngine(seed=0).simulate_scenario(SimulationScenario.SEPSIS)]
    assert min(engine_co) < 5.0                                      # el motor SÍ baja el gasto (4.0 -> 2.0)
    with sf() as session:
        steps = list(run_rich_scenario(session, pid, SimulationScenario.SEPSIS, DigitalTwinOrganism(), False, seed=0))
    assert len(steps) == 6
    for step in steps:
        cardio = step.state.cardiovascular.descriptors
        assert set(cardio) == {"heart_rate", "hrv", "news2_pulse_points"}
        assert "cardiac_output" not in cardio and "rhythm_stability" not in cardio
        # ahi SÍ llega en el simulador rico -> el índice pulmonar (FR + SpO₂ + AHI) y los puntos NEWS2 se escriben
        assert {"respiratory_rate", "spo2", "ahi", "news2_respiratory_rate_points",
                "news2_spo2_scale1_points"} == set(step.state.respiratory.descriptors)
        assert step.state.neurological.descriptors == {}


def test_clinical_case_bank_writes_no_default_derived_values(ups):
    import random

    from domain.physiology.scenarios.case_bank import generate_case

    sf, _ = ups
    with sf() as session:
        case = generate_case(session, rng=random.Random(7))
        state = get_latest_state(session, case.patient_id)
    assert not (NEVER_WRITTEN & {n for ds in state.all_domains().values() for n in ds.descriptors})
    assert set(state.cardiovascular.descriptors) <= {"heart_rate", "hrv", "news2_pulse_points"}


def test_legacy_scenario_with_complexity_no_longer_writes_health_score_or_myocardial_stress(ups):
    from domain.physiology.scenarios import run_scenario

    sf, pid = ups
    with sf() as session:
        steps = list(run_scenario(session, pid, "taquicardia_estres", steps=3, organism=DigitalTwinOrganism()))
    cardio = set(steps[0].state.cardiovascular.descriptors)
    # Fase 1: aunque `complexity` llegue, health_score/myocardial_stress/rhythm_stability se retiraron (decisiones 1-2)
    assert {"heart_rate", "hrv", "news2_pulse_points"} == cardio
    assert not ({"health_score", "myocardial_stress", "rhythm_stability", "cardiac_output"} & cardio)


# ----------------------------------------------------------------------------------------------------------- narrador
def test_narrator_context_has_no_cardiac_output_nor_rhythm_stability_in_sepsis_and_for_an_ecg_only_patient(ups):
    from app.engines.simulation_engine import SimulationScenario
    from domain.physiology.narrator.context import build_context
    from domain.physiology.scenarios.rich_engine import run_rich_scenario
    from domain.physiology.state import save_state

    sf, pid = ups
    with sf() as session:
        for _ in run_rich_scenario(session, pid, SimulationScenario.SEPSIS, DigitalTwinOrganism(), False, seed=0):
            pass
        sepsis_ctx = build_context(session, pid)
        ecg_pid = create_patient(session, display_name="solo ECG")
        organism = DigitalTwinOrganism()
        organism.update_from_sensors({"ecg": {"heart_rate": 72.0}})
        save_state(session, from_digital_twin_organism(organism, ecg_pid, provenance=Provenance.SIMULACION))
        organism.update_from_sensors({"ecg": {"heart_rate": 74.0}})
        save_state(session, from_digital_twin_organism(organism, ecg_pid, provenance=Provenance.SIMULACION))
        ecg_ctx = build_context(session, ecg_pid)
    sepsis_names = {d.name for d in sepsis_ctx.descriptors}
    assert "heart_rate" in sepsis_names and not (NEVER_WRITTEN & sepsis_names)
    sepsis_cardio = {d.name for d in sepsis_ctx.descriptors if d.domain == "cardiovascular"}
    assert sepsis_cardio == {"heart_rate", "hrv", "news2_pulse_points"}   # sin health_score cardiaco (retirado)
    ecg_names = {d.name for d in ecg_ctx.descriptors}
    assert ecg_names == {"heart_rate", "news2_pulse_points"}        # solo ECG: la FC y sus puntos NEWS2, nada más




def test_twin_os_risk_panel_says_not_evaluable_for_a_respiratory_only_patient(ups):
    from domain.physiology.state import save_state

    sf, pid = ups
    organism = DigitalTwinOrganism()
    organism.update_from_sensors({"respiratory": {"respiratory_rate": 14, "spo2": 97}})
    with sf() as session:
        save_state(session, from_digital_twin_organism(organism, pid, provenance=Provenance.SIMULACION))

    def _script():
        import app.supermodules.twin_shell.pages as m
        m.run()

    at = AppTest.from_function(_script, default_timeout=180)
    at.session_state["twin_shell_ups_session_factory"] = sf
    at.session_state["twin_shell_ups_patient_id"] = pid
    at.run()
    assert at.exception == []
    warnings = " ".join(w.value for w in at.warning)
    text = " ".join(" ".join(m.value.split()) for m in at.markdown)
    # Tanda de heurísticas (2026-11-19): el panel de riesgo se retiró; no hay «No evaluable» que decir.
    assert "Índice de riesgo" not in warnings + text
    assert "RIESGO CARDIOVASCULAR" not in text                       # ni «0 %» ni «Bajo riesgo»
    assert "ecg_pattern" not in text


# -------------------------------------------------------------------------------------------------------------- grep
def test_no_code_path_creates_a_cardiac_output_descriptor():
    pattern = re.compile(r"""(PhysiologicalDescriptor\(\s*|descriptors\[\s*)["']cardiac_output["']""")
    offenders = []
    for root in ("app", "domain", "src", "clinical", "visualization"):
        for path in Path(root).rglob("*.py"):
            if pattern.search(path.read_text(encoding="utf-8")):
                offenders.append(str(path))
    assert offenders == []
