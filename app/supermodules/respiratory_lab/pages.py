"""Laboratorio respiratorio: la respiración de un registro real, con su FR contada por un método publicado.

Validación de simulaciones (2026-12-02, Art. I): el laboratorio era el generador respiratorio de BIOCORE (patrones,
SpO₂ del modelo, apneas detectadas y «Guardar al gemelo»). Ningún modelo publicado y validado lo sostenía, así que se
borró con su detector y con `page_content.py`, y la página pasó a ser la composición del instrumento
(`app/instruments/respiracion.py`) sobre un registro real de PhysioNet. No escribe al gemelo: el registro es de otra
persona. Las referencias clínicas, el cuestionario y la información educativa siguen (`views.py`).
"""

import streamlit as st

from app.instruments import respiracion as R
from app.instruments.base import PAGE, page_context
from app.supermodules.respiratory_lab import views
from app.utils.design_system import SYSTEM_OF_PAGE, render_error_state, render_module_header, render_section_header

RESPIRATORY_STATUS_SUMMARY = "Estado del módulo: respiración de un registro real; cada valor lleva su procedencia"
RESPIRATORY_STATUS_NOTICE = (
    "**Estado del módulo (2026-12-02).** La señal es un **registro real** de PhysioNet (licencia ODC-By 1.0), no una "
    "simulación ni tu paciente. **[Cálculo directo]:** la FR contada con Count-orig (Schäfer y Kratky 2008, como lo "
    "implementó Charlton 2016) y la duración de las respiraciones. **[Validado por fuente]:** la banda NEWS2 de esa FR "
    "(RCP 2017). **Sin dato:** la SpO₂ (el registro no trae oximetría) y las apneas (Berry 2012 las puntúa con un "
    "sensor de flujo oronasal que el registro no tiene). El generador respiratorio de BIOCORE y su modelo de SpO₂ se "
    "borraron: no implementaban un modelo publicado y validado. Nada de esta página se guarda en el gemelo."
)


def render_views():
    render_module_header("Laboratorio respiratorio", validation=None, system=SYSTEM_OF_PAGE["respiratorio"])
    with st.expander(RESPIRATORY_STATUS_SUMMARY, expanded=False):
        st.info(RESPIRATORY_STATUS_NOTICE)

    render_section_header("Vista Clínica")
    run = R.registro(page_context("respiracion"))     # 2026-12-09: el registro arriba de la señal
    # Instrumento primero (2026-12-23): la señal antes que las lecturas (antes iba en la pestaña «La señal», debajo de
    # las tres lecturas y de la procedencia).
    if run is None:
        st.caption("Sin registro no hay señal que mostrar.")
    else:
        R.encabezado(PAGE, run)
        R.senales(PAGE, run)
        R.lecturas(PAGE, run)
    tab_refs, tab_quiz = st.tabs(["Referencias clínicas", "Cuestionario"])
    with tab_refs:
        views.render_clinical_references()
    with tab_quiz:
        views.render_quiz(run)

    from app.utils import navigation as nav
    from app.utils.design_system import LAB_SECTION_HOW, LAB_SECTION_THEORY
    from src.signals.respiration.breath_count import CITATION, METHOD_LABEL

    with st.expander(LAB_SECTION_HOW, expanded=False):
        st.markdown(f"**{METHOD_LABEL}.** 1) Filtro pasabanda de 4 a 60 respiraciones por minuto. 2) Se buscan los "
                    "picos y los valles de la señal filtrada. 3) Se ignoran los picos por debajo de 0.2 × el percentil "
                    "75 de los picos. 4) Una respiración válida va de un pico al siguiente con un solo valle entre "
                    "ellos, y ese valle por debajo de cero. 5) FR = 60 / la duración media de las respiraciones; con "
                    "menos de 3, «no disponible».")
        st.caption(f"Fuente: {CITATION}. Schäfer y Kratky 2008 lo aplicaron a señales de respiración de PhysioNet; "
                   "Charlton 2016 lo evaluó sobre señales respiratorias sacadas del ECG y del pulso, contra un sensor de "
                   "presión oronasal, en personas sanas en reposo. En otras poblaciones o con artefacto puede rendir "
                   "distinto.")
        st.markdown(R.TRAMO_HOW)
    with st.expander(LAB_SECTION_THEORY, expanded=False):
        nav.link("referencias", "Referencias de los laboratorios en la Biblioteca: NEWS2, cómo se mide la respiración, "
                                "patrones, Cheyne-Stokes, Biot y apnea (con sus fuentes)")
    views.render_calculator_link()
    # 2026-12-09: los temas educativos van en la página (el menú lateral es solo navegación).
    views.render_education_topics()


def main():
    render_views()


def run():
    """Punto de entrada único de la página (`app/main.py::render_respiratory_lab_page`)."""
    try:
        main()
    except Exception as e:
        render_error_state("No se pudo cargar el Laboratorio respiratorio.", exception=e)
