"""
Sepsis -- FUENTE ÚNICA (Unificación 2, 2026-10-31; escenarios citados, 2026-12-02).

Desde el 2026-12-02 (tanda R6, Art. I) la sepsis son DOS estados citados de Wolfertz 2022 (EpiSEP, tabla 1, mediana
al llegar a urgencias; `cited_scenarios.py`): «sepsis» (FC 99, FR 18, SpO₂ 96; n = 133) y «choque séptico» (FC 110,
FR 20, SpO₂ 94; n = 42). Son grupos distintos del mismo estudio, no la evolución de una persona. Antes era una
trayectoria propia de 6 horizontes (FC 100 → 150, FR 22 → 32, SpO₂ 95 → 85, HRV y estrés) sin cita en el extremo.

REGLA FIRMADA POR EL EXPERTO (Luis, 2026-11-02): la PA se DECLINA fuera de la fase de shock. El motor hemodinámico
modela la vasoplejía del shock séptico establecido y no la sepsis sin choque, donde la PA puede ser normal. Por eso
la PA calculada solo se muestra en el estado «choque séptico»; en «sepsis» se declara el límite del modelo
(`pa_declination()`). Ver `pa_phase_note()`.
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

# Fases en las que el motor hemodinámico describe al paciente (ver docstring).
PA_MODEL_PHASES = frozenset({"shock"})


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


_PHASE_LABEL = {"sepsis": "de sepsis sin choque", "shock": "de choque séptico"}

PA_DECLINATION_REASON = (
    "el motor hemodinámico modela dinámica de shock establecido (vasoplejía completa); la PA de la sepsis sin "
    "choque requiere un modelo que la plataforma no tiene aún."
)


def pa_declination(phase: Optional[str]) -> str:
    """Texto corto de la declinación de PA en una fase que el motor no describe (`phase=None`: no se pudo
    identificar la fase del caso; sin fase no se puede afirmar que el motor aplique, así que también se declina)."""
    where = f"en fase {_PHASE_LABEL.get(phase, phase)}" if phase else "- fase de la sepsis no identificada"
    return f"PA no disponible {where} (límite del modelo)"


def pa_phase_note(phase: str) -> str:
    """Qué dice la plataforma de la PA en esta fase (para la UI y el narrador): en shock, qué representa la
    calculada; en las demás, la declinación con su motivo -- nunca un número acompañado de una nota que lo desmienta."""
    if phase in PA_MODEL_PHASES:
        return (
            "fase de shock séptico: el modelo hemodinámico (vasoplejía, retorno venoso reducido) describe a "
            "este paciente; la referencia citada (Sepsis-3, PAM 65) es el UMBRAL de shock y el cálculo cae por "
            "debajo de él."
        )
    return f"{pa_declination(phase)}: {PA_DECLINATION_REASON}"


def declare_trajectory() -> str:
    """Texto (markdown) que la UI muestra: los dos estados citados, sus fases y su fuente."""
    return (cited_scenarios.declare("sepsis") + "\n\nPresión arterial: el modelo hemodinámico solo modela el "
            "**choque séptico**; en la sepsis sin choque la PA se declina (no se muestra): " + PA_DECLINATION_REASON)
