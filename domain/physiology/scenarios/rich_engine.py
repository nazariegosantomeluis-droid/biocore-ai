"""
Tanda 3 (2026-07-03) — Puente entre el motor rico de 12 escenarios
(`app.engines.simulation_engine.SimulationEngine`) y el pipeline del UPS
que ya usan los 3 escenarios de la Fase 1.2 (`engine.py` / `definitions.py`
— sin tocar, siguen existiendo y probados por `tests/test_scenario_simulator.py`).

No reescribe el núcleo verificado: reutiliza exactamente las mismas
funciones ya probadas — `organism.update_from_sensors()`,
`from_digital_twin_organism()`, `save_state()`, `create_patient()` — para
persistir cada paso. Lo único nuevo es de dónde vienen los valores de
entrada (`SimulationEngine` en vez de interpolación de waypoints) y el
mapeo de sus 6 horizontes temporales al mismo shape de estado que el
organismo ya entiende.

`SimulationEngine.simulate_scenario()` reutiliza `self.timeline` /
`self.current_scenario` internamente entre llamadas al mismo objeto — se
instancia un `SimulationEngine()` nuevo en cada corrida para no arrastrar
estado residual entre escenarios (cautela señalada por la auditoría).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterator, List, Optional

from sqlalchemy.orm import Session

from app.engines.simulation_engine import SimulationEngine, SimulationScenario
from app.utils.physiological_state import persist_current_state
from domain.physiology.state import (
    BLOOD_PRESSURE_REFERENCES,
    create_clinical_reference,
    create_patient,
)

from .engine import ScenarioStep

if TYPE_CHECKING:
    from app.engines.digital_twin_organism import DigitalTwinOrganism

__all__ = [
    "available_rich_scenarios",
    "run_rich_scenario",
    "create_ephemeral_basal_patient",
    "create_ephemeral_case_patient",
]


def available_rich_scenarios() -> List[SimulationScenario]:
    """Los escenarios reales del SimulationEngine, en el orden del enum."""
    return list(SimulationScenario)


def run_rich_scenario(
    session: Session,
    patient_id: str,
    scenario: SimulationScenario,
    organism: "DigitalTwinOrganism",
    start_from_current_state: bool,
    seed: int = 0,
) -> Iterator[ScenarioStep]:
    """Persiste en el UPS los estados citados de un escenario del SimulationEngine (uno o dos; escenarios citados,
    2026-12-02), cada uno en su snapshot, con el nombre del estado como horizonte (`:horizonte:<estado>`). Mismo
    `ScenarioStep`, `from_digital_twin_organism()` y `save_state()` que los escenarios de la Fase 1.2.

    `start_from_current_state` ya no cambia los valores (un estado publicado no parte del paciente actual); solo se
    rotula en el `source_detail` («estado_actual» o «basal») para que el narrador sepa si hay un antes del mismo
    paciente. El llamador decide el `patient_id`.

    Presión arterial, Paso 1+2 (2026-07-18): si `scenario` tiene entrada en
    `BLOOD_PRESSURE_REFERENCES`, los valores de referencia (sistólica/
    diastólica/PAM, con su cita) se adjuntan al ÚLTIMO snapshot de esta
    corrida — no a los 6, porque es una fotografía del cuadro, no una
    trayectoria dinámica. Escenarios sin fuente transcrita (fatiga, EPOC)
    no reciben nada, honestamente.

    `seed` fija la instancia de los escenarios de arritmia (tipo, semilla) dentro del rango
    declarado del tipo; los demás escenarios no la usan."""
    engine = SimulationEngine(seed=seed)  # instancia nueva: cero estado residual entre corridas
    timeline = engine.simulate_scenario(scenario)

    total_steps = len(timeline)
    mode_label = "estado_actual" if start_from_current_state else "basal"
    last_snapshot_id: Optional[str] = None

    for i, step in enumerate(timeline):
        # Escenarios citados (2026-12-02): solo lo que la fuente da; un valor None («sin dato») no se envía.
        ecg = {k: v for k, v in (("heart_rate", step.hr),) if v is not None}
        resp = {k: v for k, v in (("respiratory_rate", step.respiratory_rate), ("spo2", step.spo2),
                                  ("ahi", step.ahi)) if v is not None}
        sensor_data = {name: d for name, d in (("ecg", ecg), ("respiratory", resp)) if d}
        organism.update_from_sensors(sensor_data)

        # Fase 5.3 (2026-08-30): helper compartido con los otros 3
        # escritores del UPS (Guardar este momento/Narrador/Razonamiento
        # causal, `twin_shell/pages.py`) -- mismo `from_digital_twin_
        # organism() + save_state()`, mismo `Provenance.SIMULACION` por
        # defecto, solo cambia `source_detail`.
        state, last_snapshot_id = persist_current_state(
            session,
            organism,
            patient_id,
            source_detail=f"escenario_rico:{scenario.value}:modo:{mode_label}:horizonte:{step.time_point}",
        )

        progress = i / (total_steps - 1) if total_steps > 1 else 1.0
        yield ScenarioStep(index=i, total_steps=total_steps, progress=progress, state=state)

    references = BLOOD_PRESSURE_REFERENCES.get(scenario.value)
    if references and last_snapshot_id is not None:
        for reference in references:
            create_clinical_reference(session, snapshot_id=last_snapshot_id, patient_id=patient_id, reference=reference)


def create_ephemeral_basal_patient(session: Session, scenario: SimulationScenario) -> str:
    """Crea un paciente nuevo y desechable para una corrida en modo 'basal'.

    Garantiza que `get_value_history`/`get_latest_state` no encuentren
    ningún snapshot previo no relacionado (de otro escenario, de otro modo,
    o del paciente continuo) — así el narrador no compara un caso
    didáctico contra un 'antes' ajeno. Antes de que este mismo escenario
    persista su segundo paso, `before_value` es `None` por construcción
    (no hay historial previo para este `patient_id`, no porque se haya
    ocultado nada)."""
    return create_patient(session, display_name=f"Caso didáctico — {scenario.value} (basal)")


def create_ephemeral_case_patient(session: Session, label: str) -> str:
    """Fase 3 (paciente único de sesión, 2026-08-30) — mismo principio que
    `create_ephemeral_basal_patient()` de arriba, generalizado: un paciente
    nuevo y desechable para un ejercicio de diagnóstico ciego, que NUNCA
    debe mezclarse con el paciente único continuo de la sesión
    (`get_active_patient_id()`, `app/utils/patient_session.py`) -- si se
    mezclara, el estudiante vería la trayectoria real de otra parte de su
    propia sesión colándose en un caso que se supone aislado.

    Antes de esta tanda, dos módulos creaban este mismo tipo de paciente
    cada uno con su `create_patient()` inline, sin ningún nombre que
    declarara la intención: `case_bank.py::generate_case()` (el quiz de
    Academia) y `twin_shell/pages.py::render_clinical_case_mode()` (el
    "Modo caso clínico interactivo" de Twin OS) -- confirmado por grep que
    eran, byte a byte, el mismo patrón (crear paciente -> correr
    escenario -> diagnóstico ciego) repetido dos veces. `label` es el
    `display_name` -- cada llamador conserva su propio texto."""
    return create_patient(session, display_name=label)
