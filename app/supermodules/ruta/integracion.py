"""Unidad Integración: el sistema autónomo (T4 de la ruta integrada, 2026-11-18; decisión 6 firmada).

La variabilidad cardiaca une corazón, respiración y cerebro. Las estaciones usan solo lo que ya existe y está firmado:
- los temas B1–B9 de `teoria_citada_2.md` (`HRV_TOPICS`);
- los instrumentos de HRV de la T2 en modo estación;
- los bancos HRV H1–H8 y Hemodinámica G1–G10;
- el cierre con el resumen de la unidad. Hasta el 2026-12-03 mostraba la PA del lazo cerrado hemodinámico propio; ese
  lazo se retiró (tanda R11, `app/utils/hemodynamics_retired.py`) y la PA queda como pendiente de la unidad hasta el
  modelo de Ursino 1998.
"""

from __future__ import annotations

import streamlit as st

from app.supermodules.ruta import common
from app.supermodules.ruta import model as M

UNIT_KEY = "integracion"
UNIT_TITLE = "Unidad Integración"
PREFIX = "ruta_integracion_"

MIDE_NOTE = ("La serie RR es una simulación con arritmia sinusal respiratoria (RSA) que empieza en la FC y la FR de tu "
             "paciente. Al guardar, su FC y su «hrv» (desde la SDNN) pasan a tu paciente como simulación.")
MANUAL_NOTE = "Serie RR pegada a mano: al guardar, su FC y su «hrv» (desde la SDNN) pasan a tu paciente como simulación."


def station_patient() -> None:
    common.render_patient_station(UNIT_KEY, UNIT_TITLE, PREFIX)


def station_concept() -> None:
    from app.supermodules import learn_theory as LT

    common.render_theory(*LT.HRV_TOPICS)


def station_measure() -> None:
    from app.instruments import hrv
    from app.instruments.base import station_context

    from app.utils.patient_banner import read_active_vitals

    ctx = station_context(f"{PREFIX}mide")
    out_of_range = _out_of_simulation_range(read_active_vitals())
    series = hrv.rr_source(ctx)
    if series is None:
        return
    if series.source == hrv.MANUAL_SOURCE:
        st.caption(MANUAL_NOTE)
        out_of_range = []
    elif out_of_range:
        # Revisión final de la T4: la serie no empezó en el paciente (p. ej. la FC de la sepsis, 150, no cabe en 40–140).
        common.render_out_of_range(out_of_range)
    else:
        st.caption(MIDE_NOTE)
    temporal = hrv.tiempo(ctx, series).values
    hrv.frecuencia(ctx, series)
    hrv.rsa(ctx, series)
    if out_of_range:
        return
    saved = hrv.guardar(ctx, series, temporal["sdnn"], temporal["mean_nn"])
    common.saved_now(saved.saved_snapshot_id)


def _out_of_simulation_range(vitals) -> list:
    """Qué valor del paciente no cabe en los controles de la simulación con RSA (entonces la serie no empieza en él)."""
    from app.instruments import hrv

    return common.out_of_control_range(vitals, (("hr", "FC", "lpm", hrv.HR_BASE_RANGE),
                                                ("rr", "FR", "rpm", hrv.RESP_RATE_RANGE)))


def station_practice_hrv() -> None:
    from educational.quiz_bank import HRV_QUESTIONS

    st.markdown("#### Preguntas · Variabilidad cardiaca (H1–H8)")
    common.render_bank_practice(HRV_QUESTIONS, "hrv", f"{PREFIX}hrv_", UNIT_KEY)


def station_practice_hemo() -> None:
    from educational.quiz_bank import HEMO_QUESTIONS

    st.markdown("#### Preguntas · Hemodinámica (G1–G10)")
    common.render_bank_practice(HEMO_QUESTIONS, "hemodinamica", f"{PREFIX}hemo_", UNIT_KEY)


def station_closing() -> None:
    from app.utils import navigation as nav

    common.render_closing_summary(UNIT_KEY, UNIT_TITLE)
    st.markdown("#### Caso de cierre")
    st.caption("El Detective usa sus propios casos del banco (los escenarios citados), no a tu paciente.")
    nav.link("detective", "Detective fisiológico")


UNIT = M.Unit(UNIT_KEY, UNIT_TITLE, organ="autonomo", stations=(
    M.Station("paciente", "paciente", "Tu paciente", station_patient, needs_patient=False),
    M.Station("concepto", "concepto", "La variabilidad cardiaca", station_concept, needs_patient=False),
    M.Station("mide", "mide", "La variabilidad de tu paciente", station_measure),
    M.Station("practica_hrv", "practica", "Preguntas de variabilidad cardiaca", station_practice_hrv,
              needs_patient=False),
    M.Station("practica_hemo", "practica", "Preguntas de hemodinámica", station_practice_hemo, needs_patient=False),
    M.Station("cierre", "cierre", "Tu paciente al final", station_closing),
), pending=(
    ("La presión arterial de tu paciente", "el modelo de Ursino 1998 (PMID 9815081): el lazo cerrado propio se "
                                           "retiró el 2026-12-03 porque no está validado"),
))
