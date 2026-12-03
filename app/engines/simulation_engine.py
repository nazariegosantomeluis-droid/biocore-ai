"""
BIOCORE AI — Simulation Engine

Escenarios citados (tanda R6 de la validación de simulaciones, 2026-12-02, Art. I; decisión de Luis: «Estados
citados»). Cada escenario es uno o dos estados publicados, sin trayectoria inventada:

- los clínicos salen de `src/clinical/cited_scenarios.py` (cada valor con su fuente; lo que la fuente no mide es None);
- los de arritmia, de `src/signals/ecg/arrhythmia_types.py` (FC medida en registros de PTB-XL con esa declaración).

Antes eran 15 trayectorias de 6 horizontes (ahora, 5 min, 30 min, 2 h, 24 h, 7 d) con cifras propias y 13 campos que
nadie leía fuera del motor (gasto cardiaco, estrés, cognición, «salud global», «riesgo»…). Se retiraron ejercicio,
estrés, ansiedad, fatiga y convulsión (sin fuente con cifras) y el «HRV» (un número sin índice definido).
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional

from src.clinical import cited_scenarios
from src.signals.ecg.arrhythmia_types import ARRHYTHMIA_TYPES, declare_instance, instance_hr


class SimulationScenario(Enum):
    """Escenarios con fuente (ver `cited_scenarios.py` y `arrhythmia_types.py`)."""
    HEALTHY = "healthy"  # Sano (Halliwill 2003)
    # Arritmia genérico retirado (Unificación 1): no es un diagnóstico. Cada tipo sale de la
    # fuente única `src/signals/ecg/arrhythmia_types.py`; el valor es "arrhythmia_" + la clave del tipo.
    ARRHYTHMIA_AFIB = "arrhythmia_afib"  # Fibrilación auricular
    ARRHYTHMIA_AFLUTTER = "arrhythmia_aflutter"  # Flutter auricular
    ARRHYTHMIA_SVT = "arrhythmia_svt"  # Taquicardia supraventricular
    ARRHYTHMIA_SBRADY = "arrhythmia_sbrady"  # Bradicardia sinusal
    HYPOXIA = "hypoxia"  # Hipoxia isocápnica (Halliwill 2003)
    APNEA = "apnea"  # Apnea obstructiva grave (Bouloukaki 2025)
    INFECTION = "infection"  # Infección sin sepsis (Wolfertz 2022)
    SEPSIS = "sepsis"  # Sepsis y choque séptico (Wolfertz 2022)
    COPD = "copd"  # Exacerbación de EPOC (Flattet 2017)
    HYPERTENSION = "hypertension"  # Hipertensión: solo referencias de presión


ARRHYTHMIA_SCENARIO_TYPE: Dict[SimulationScenario, str] = {
    s: s.value.removeprefix("arrhythmia_") for s in SimulationScenario if s.value.startswith("arrhythmia_")
}
assert set(ARRHYTHMIA_SCENARIO_TYPE.values()) == set(ARRHYTHMIA_TYPES), "enum y arrhythmia_types.py desalineados"
assert {s.value for s in SimulationScenario} - {f"arrhythmia_{k}" for k in ARRHYTHMIA_TYPES} == set(
    cited_scenarios.SCENARIOS), "enum y cited_scenarios.py desalineados"

ARRHYTHMIA_STATE = "registro_de_reposo"   # el único estado de un escenario de arritmia


def _arrhythmia_description(type_key: str) -> str:
    t = ARRHYTHMIA_TYPES[type_key]
    return (f"{t.label}. FC {t.nominal_hr_bpm:.0f} lpm (mediana; p10–p90 {t.hr_min_bpm:.0f}–{t.hr_max_bpm:.0f}) en "
            f"{t.n_records} ECG de reposo de PTB-XL con esa declaración de cardiólogo; {t.morphology}.")


@dataclass
class SimulationTimestep:
    """Un estado citado. `time_point` es la clave del estado (el «horizonte» que lleva el UPS); `minutes_elapsed` es
    su orden (0, 1…), no un tiempo: las fuentes dan estados, no una evolución en minutos. None = la fuente no lo da."""
    time_point: str
    minutes_elapsed: int
    hr: Optional[float]
    respiratory_rate: Optional[float]
    spo2: Optional[float]
    ahi: Optional[float]
    label: str = ""
    population: str = ""
    note: str = ""


class SimulationEngine:
    """Devuelve los estados citados de un escenario."""

    def __init__(self, seed: int = 0):
        # `seed` fija la instancia de los escenarios de arritmia dentro de su rango p10–p90 citado (semilla 0 = la
        # mediana). Los escenarios clínicos no la usan: cada estado es una cifra publicada.
        self.seed = seed
        self.current_scenario: Optional[SimulationScenario] = None
        self.timeline: List[SimulationTimestep] = []

    def simulate_scenario(self, scenario: SimulationScenario, initial_state: Optional[Dict] = None,
                          ) -> List[SimulationTimestep]:
        """Los estados citados del escenario, en orden. `initial_state` ya no se usa (se conserva la firma): un
        estado publicado no parte del paciente actual."""
        self.current_scenario = scenario
        type_key = ARRHYTHMIA_SCENARIO_TYPE.get(scenario)
        if type_key is not None:
            t = ARRHYTHMIA_TYPES[type_key]
            self.timeline = [SimulationTimestep(
                ARRHYTHMIA_STATE, 0, instance_hr(type_key, self.seed), None, None, None,
                label=f"{t.label}, registro de reposo", population=f"{t.n_records} registros de PTB-XL",
            )]
        else:
            self.timeline = [
                SimulationTimestep(st.key, i, st.hr, st.respiratory_rate, st.spo2, st.ahi, label=st.label,
                                   population=st.population, note=st.note)
                for i, st in enumerate(cited_scenarios.get(scenario.value).states)
            ]
        return self.timeline

    def instance_declaration(self, scenario: SimulationScenario) -> str:
        """Lo que la UI muestra antes de correr: en una arritmia, la variabilidad declarada (rango p10–p90, semilla,
        valor de esta instancia); en los demás, la tabla de sus estados citados con su fuente."""
        type_key = ARRHYTHMIA_SCENARIO_TYPE.get(scenario)
        if type_key is None:
            return cited_scenarios.declare(scenario.value)
        return declare_instance(type_key, self.seed, (0,))

    def get_scenario_description(self, scenario: SimulationScenario) -> str:
        """Descripción del escenario para educación: qué representa y de dónde salen sus cifras."""
        type_key = ARRHYTHMIA_SCENARIO_TYPE.get(scenario)
        if type_key is not None:
            return _arrhythmia_description(type_key)
        s = cited_scenarios.get(scenario.value)
        return f"{s.title}. {s.reading}"
