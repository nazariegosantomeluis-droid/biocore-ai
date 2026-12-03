"""
Sepsis -- FUENTE ÚNICA (Unificación 2, 2026-10-31; escenarios citados, 2026-12-02).

Desde el 2026-12-02 (tanda R6, Art. I) la sepsis son DOS estados citados de Wolfertz 2022 (EpiSEP, tabla 1, mediana
al llegar a urgencias; `cited_scenarios.py`): «sepsis» (FC 99, FR 18, SpO₂ 96; n = 133) y «choque séptico» (FC 110,
FR 20, SpO₂ 94; n = 42). Son grupos distintos del mismo estudio, no la evolución de una persona. Antes era una
trayectoria propia de 6 horizontes (FC 100 → 150, FR 22 → 32, SpO₂ 95 → 85, HRV y estrés) sin cita en el extremo.

Presión arterial y gasto cardiaco (tanda R11, 2026-12-03): ya no se calculan en ninguna fase. Los calculaba, solo en el
choque séptico, el lazo cerrado hemodinámico propio, que se retiró por no estar validado (decisión firmada por Luis);
los reemplazará el modelo de Ursino 1998 (PMID 9815081). Antes, la regla firmada del 2026-11-02 declinaba la PA fuera
de la fase de shock.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from src.clinical import cited_scenarios

VALIDATION_STATUS = "CITED"
VALIDATION_LABEL = "Validado por fuente"

_SEPSIS = cited_scenarios.get("sepsis")

# Estado citado -> (orden, fase). Antes: 6 horizontes de una trayectoria propia (now…7d).
HORIZON_PHASES: Dict[str, Tuple[int, str]] = {
    "sepsis": (0, "sepsis"),
    "choque_septico": (1, "shock"),
}

def horizon_vitals(horizon: str) -> Dict[str, Optional[float]]:
    """Los signos citados del estado: `hr`, `respiratory_rate`, `spo2` (mediana de Wolfertz 2022)."""
    st = cited_scenarios.state("sepsis", horizon)
    return {"hr": st.hr, "respiratory_rate": st.respiratory_rate, "spo2": st.spo2}


def phase_of(horizon: str) -> str:
    return HORIZON_PHASES[horizon][1]


def horizon_from_source_detail(source_detail: Optional[str]) -> Optional[str]:
    """Estado de un descriptor generado por `run_rich_scenario` (su `source_detail` termina en
    ``:horizonte:<estado>``), o `None` si no es de un estado de sepsis."""
    if not source_detail or ":horizonte:" not in source_detail:
        return None
    label = source_detail.rsplit(":horizonte:", 1)[1]
    return label if label in HORIZON_PHASES else None


PA_NOT_CALCULATED = ("Presión arterial y gasto cardiaco: no se calculan. El lazo cerrado hemodinámico propio que los "
                     "calculaba se retiró el 2026-12-03 porque no está validado; los reemplazará el modelo de Ursino "
                     "1998 (PMID 9815081).")


def declare_trajectory() -> str:
    """Texto (markdown) que la UI muestra: los dos estados citados, sus fases y su fuente."""
    return cited_scenarios.declare("sepsis") + "\n\n" + PA_NOT_CALCULATED
