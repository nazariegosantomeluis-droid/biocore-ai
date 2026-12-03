"""
Banco de casos clínicos sintéticos — capa "casos" del módulo de aprendizaje.

Escenarios citados (tanda R6, 2026-12-02, Art. I): cada caso es el ÚLTIMO estado citado de un escenario del
`SimulationEngine` (el que define el cuadro: hipoxia, choque séptico, exacerbación…), persistido con
`run_rich_scenario` en un paciente desechable. Ningún patrón nuevo: la lista de patrones posibles es exactamente
`available_rich_scenarios()`.

Ya no hay jitter del estado inicial ni elección de horizonte (antes: un punto de partida «sano» con ruido y uno de 6
horizontes de una trayectoria propia, con una matriz de los horizontes «evaluables»): un estado publicado no parte
del paciente y no tiene horizontes. La única variabilidad es la instancia de un escenario de arritmia (semilla dentro
del rango p10–p90 de PTB-XL), que se declara en `parametros`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.engines.digital_twin_organism import DigitalTwinOrganism
from app.engines.simulation_engine import SimulationEngine, SimulationScenario
from domain.physiology.state import (
    PhysiologicalEvent,
    Provenance,
    UnifiedPhysiologicalState,
    get_events,
)

from .rich_engine import available_rich_scenarios, create_ephemeral_case_patient, run_rich_scenario

__all__ = ["ClinicalCase", "generate_case"]


@dataclass(frozen=True)
class ClinicalCase:
    """Un caso clínico sintético: el último estado citado de un escenario del
    SimulationEngine, con su fuente declarada.

    `origen`/`provenance` son campos estructurales obligatorios — un caso
    sin fuente declarada no es válido (ver `__post_init__`), igual que la
    procedencia en el UPS."""

    case_id: str
    patient_id: str
    scenario: SimulationScenario  # verdad de referencia — por código, nunca por el modelo
    state: UnifiedPhysiologicalState
    events: List[PhysiologicalEvent]
    origen: str
    parametros: Dict[str, object]
    provenance: Provenance

    def __post_init__(self) -> None:
        if self.origen != "simulador_biocore":
            raise ValueError(
                "ClinicalCase.origen debe ser 'simulador_biocore' — fuente estructural obligatoria"
            )
        if self.provenance != Provenance.SIMULACION:
            raise ValueError("ClinicalCase.provenance debe ser Provenance.SIMULACION")


def generate_case(
    session: Session,
    scenario: Optional[SimulationScenario] = None,
    rng: Optional[random.Random] = None,
) -> ClinicalCase:
    """Genera un caso clínico sintético con el último estado citado de un escenario real del `SimulationEngine`.

    `scenario=None` elige uno al azar entre `available_rich_scenarios()` (nunca un patrón inventado)."""
    rng = rng or random.Random()
    scenario = scenario or rng.choice(available_rich_scenarios())

    # Paciente efímero deliberado, nunca el paciente único continuo de la sesión (`create_ephemeral_case_patient()`).
    patient_id = create_ephemeral_case_patient(session, f"Caso sintético — {scenario.value}")
    arrhythmia_seed = rng.randrange(2**31)  # instancia reproducible desde `rng`; se declara en `parametros`
    steps = list(run_rich_scenario(session, patient_id, scenario, DigitalTwinOrganism(),
                                   start_from_current_state=False, seed=arrhythmia_seed))
    chosen_step = steps[-1]   # el estado que define el cuadro
    timeline = SimulationEngine(seed=arrhythmia_seed).simulate_scenario(scenario)
    events = get_events(session, patient_id, end=chosen_step.state.timestamp)

    parametros: Dict[str, object] = {
        "escenario": scenario.value,
        "estado_elegido": timeline[-1].time_point,
        "estado": timeline[-1].label,
    }
    parametros["fuente_declarada"] = SimulationEngine(seed=arrhythmia_seed).instance_declaration(scenario)
    if scenario.value.startswith("arrhythmia_"):
        parametros["semilla_instancia"] = arrhythmia_seed

    return ClinicalCase(
        case_id=f"{patient_id}:{chosen_step.state.timestamp.isoformat()}",
        patient_id=patient_id,
        scenario=scenario,
        state=chosen_step.state,
        events=events,
        origen="simulador_biocore",
        parametros=parametros,
        provenance=Provenance.SIMULACION,
    )
