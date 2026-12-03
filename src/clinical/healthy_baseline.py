"""
Persona sana en reposo -- FUENTE ÚNICA de "sano" (Unificación 4, 2026-11-05; escenarios citados, 2026-12-02).

Desde el 2026-12-02 (tanda R6, Art. I) «sano» es el estado basal en normoxia de Halliwill 2003 (`cited_scenarios.py`):
FC 61.2 lpm, FR 12.9 rpm y SpO₂ 98.8 %, la media de 12 adultos sanos en un laboratorio. Antes eran rangos propuestos
sin cita (FC 60-85, HRV 35-65, FR 12-18, SpO₂ 96-99, estrés, cognición y fatiga) con una semilla que elegía una
persona dentro de ellos; se retiraron el HRV (un número sin índice definido), el estrés, la cognición y la fatiga.

Ya no hay variabilidad entre instancias: la fuente da una media, no una distribución que se pueda muestrear sin
inventarla. La semilla se acepta para no romper a quien la pasa, y no cambia nada.
"""

from __future__ import annotations

from typing import Dict

from src.clinical import cited_scenarios

VALIDATION_STATUS = "CITED"
VALIDATION_LABEL = "Validado por fuente"
REFERENCE_SEED = 0

_STATE = cited_scenarios.get("healthy").states[0]

# nombre del campo de `SimulationTimestep` -> valor citado
HEALTHY_VARIABLES: Dict[str, float] = {
    "hr": _STATE.hr,
    "respiratory_rate": _STATE.respiratory_rate,
    "spo2": _STATE.spo2,
}


def instance(seed: int = REFERENCE_SEED) -> Dict[str, float]:
    """Los valores citados de «sano» (la semilla no cambia nada: ver el docstring del módulo)."""
    return dict(HEALTHY_VARIABLES)


def declare_instance(seed: int = REFERENCE_SEED) -> str:
    """Texto que la UI muestra: los valores citados y su fuente."""
    src = cited_scenarios.HALLIWILL_2003
    return (f"Sano: FC {_STATE.hr:.1f} lpm, FR {_STATE.respiratory_rate:.1f} rpm, SpO₂ {_STATE.spo2:.1f} % — "
            f"{_STATE.population}, {src.statistic} ({src.citation.split('.')[0]} 2003, PMID {src.pmid}). "
            f"No varía con la semilla: es una media publicada. [{VALIDATION_LABEL}]")
