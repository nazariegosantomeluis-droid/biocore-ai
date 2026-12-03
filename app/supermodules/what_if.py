"""«¿Qué pasa si…?» (Ruta › Práctica libre → `what-if`): retirada el 2026-12-03 (tanda R11; Art. I).

La página pedía predecir la PAM, el gasto cardiaco y el volumen sistólico ante un cambio de FC y calificaba contra el
lazo cerrado hemodinámico propio de BIOCORE. Ese lazo no tiene un modelo publicado y validado: Luis firmó su retiro
(`app/utils/hemodynamics_retired.py`). Calificar a un alumno contra un modelo sin validar le enseña el modelo, no la
fisiología, así que la página ya no califica ni registra nada. La dirección sigue registrada (ninguna dirección vieja se
rompe) y dice por qué está vacía; volverá cuando el modelo de Ursino 1998 esté implementado y probado.
"""

from __future__ import annotations

import streamlit as st

RETIRED_NOTE = ("Esta práctica calificaba tus predicciones contra el lazo cerrado hemodinámico propio de BIOCORE. Ese "
                "modelo se retiró porque no está publicado ni validado, y una práctica calificada contra él enseñaría "
                "el modelo, no la fisiología. Volverá con el modelo de Ursino 1998, cuando esté implementado con sus "
                "parámetros publicados y probado contra sus resultados.")


def render_what_if_page() -> None:
    from app.utils.hemodynamics_retired import URSINO_1998, URSINO_DOI_URL, render_retired

    st.markdown(RETIRED_NOTE)
    render_retired("la predicción calificada de PAM, gasto cardiaco y volumen sistólico")
    st.caption(f"Modelo que la reemplazará: [{URSINO_1998}]({URSINO_DOI_URL})")
