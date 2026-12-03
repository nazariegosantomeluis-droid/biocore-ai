"""«Simular» del laboratorio de EMG: reclutamiento, descarga y fuerza de un grupo de motoneuronas.

Validación de simulaciones (2026-12-02, Art. I; pedido de Luis: «modelo publicado y validado»). Lo calcula
`src/signals/emg/fuglevand1993.py` (Fuglevand, Winter y Patla 1993, ecuaciones 1-20, leídas del PDF que entregó Luis).
Muestra lo que el modelo da (unidades reclutadas, frecuencia de descarga y fuerza relativa) y dice lo que no da: el EMG de
superficie, que en el artículo sale de un modelo de 1992 que no está en la fuente. Es un grupo genérico de 120 unidades,
no el paciente: no escribe al gemelo.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
import streamlit as st

from app.utils.design_system import BADGES, render_metric_card
from src.signals.emg import fuglevand1993 as F

POOLS = {"narrow": F.NARROW, "broad": F.BROAD}
POOL_LABELS = {
    "narrow": "Reclutamiento estrecho (todas las unidades activas al 47 % de la excitación máxima, figura 5)",
    "broad": "Reclutamiento amplio (todas activas al 75 %, figura 6)",
}
CITATION = f"Fuglevand 1993, PMID {F.PMID}"
SURFACE_EMG_REASON = ("el artículo calcula el EMG de superficie con el modelo de potencial de unidad motora de "
                      "Fuglevand 1992, que no está en la fuente; BIOCORE no lo inventa")
_DURATION_S, _FS, _STEADY_FROM_S = 2.0, 1000.0, 1.0


@lru_cache(maxsize=64)
def _steady_force(excitation_fraction: float, pool: str) -> float:
    force = F.muscle_force(excitation_fraction, POOLS[pool], duration_s=_DURATION_S, fs=_FS, seed=0)
    return float(force[int(_STEADY_FROM_S * _FS):].mean())


def relative_force_pct(excitation_fraction: float, pool: str) -> float:
    """Fuerza media en estado estable, en % de la fuerza a la excitación máxima del mismo grupo (semilla 0)."""
    return 100.0 * _steady_force(round(float(excitation_fraction), 4), pool) / _steady_force(1.0, pool)


def render_motor_unit_simulation(key_prefix: str = "emg_fuglevand") -> None:
    st.markdown(
        "**Reclutamiento y frecuencia de descarga de un grupo de motoneuronas** — modelo de Fuglevand, Winter y Patla "
        f"1993 ({F.CITATION}; PMID {F.PMID}). Simulación: es un grupo genérico de 120 unidades motoras, no tu paciente, "
        "y no se guarda en el gemelo."
    )
    excitation = st.slider("Excitación (% de la excitación máxima)", 0, 100, 50, key=f"{key_prefix}_excitation")
    pool = st.radio("Grupo", list(POOLS), format_func=POOL_LABELS.get, key=f"{key_prefix}_pool")
    p = POOLS[pool]
    fraction = excitation / 100.0
    rates = F.firing_rates(fraction, p)
    active = rates > 0

    render_metric_card("Unidades reclutadas", f"{int(active.sum())} de {p.n}", provenance=BADGES.SIMULATION,
                       citation=CITATION)
    if active.any():
        render_metric_card("Frecuencia media de descarga", f"{rates[active].mean():.1f} imp/s",
                           provenance=BADGES.SIMULATION, citation=CITATION)
    else:
        render_metric_card("Frecuencia media de descarga", unavailable_reason="ninguna unidad reclutada")
    render_metric_card("Fuerza relativa",
                       f"{relative_force_pct(fraction, pool):.0f} % de la fuerza a la excitación máxima",
                       provenance=BADGES.SIMULATION, citation=CITATION)
    render_metric_card("EMG de superficie", unavailable_reason=SURFACE_EMG_REASON)

    st.caption("Frecuencia de descarga de cada unidad (de la 1, la más pequeña, a la 120)")
    st.line_chart(pd.DataFrame({"Frecuencia de descarga (imp/s)": rates}, index=np.arange(1, p.n + 1)))
    if active.any():
        force = F.muscle_force(fraction, p, duration_s=_DURATION_S, fs=_FS, seed=0)
        peak = _steady_force(1.0, pool)
        st.caption("Fuerza del músculo en el tiempo, en % de la fuerza media a la excitación máxima")
        st.line_chart(pd.DataFrame({"Fuerza (%)": 100.0 * force[::10] / peak},
                                   index=np.round(np.arange(0, len(force), 10) / _FS, 2)))
    st.caption(f"Parámetros: {F.PARAMETER_NOTE}")
