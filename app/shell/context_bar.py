"""Barra de contexto: arriba de cada página, el paciente activo y el estado de la IA (Foundation Release, 2026-12-07).

Reemplaza al banner que iba al inicio de las 11 páginas de instrumentos (I2, 2026-11-17) y lo lleva a todas las páginas
menos Hoy, que ya es el contexto, y la Ruta, que tiene su franja fija abajo. Dice lo mismo que el banner, con la misma lectura (`read_active_vitals()`, el paciente
compuesto del UPS): FC, FR y SpO₂ con su procedencia y sus puntos NEWS2, o «Sin dato» si el UPS no tiene ese valor;
nunca rellena. Al cambiar de paciente se lee todo de nuevo: no queda ningún valor del anterior.

El pasaporte de evidencia de cada valor queda en el desplegable «Evidencia» de la barra.
"""

from __future__ import annotations

import html

import streamlit as st

from app.utils.design_system import PALETTE
from app.utils.evidence_passport import passport_view, render_passport_body

CONTEXT_KEY = "bc_context"          # `st.container(key=...)`: el CSS lo encuentra por `.st-key-bc_context`
CONTEXT_CLASS = "bc-context"
CONTEXT_NOTE = ("Últimos valores guardados en el UPS de esta sesión, cada uno con su procedencia; un laboratorio los "
                "actualiza con «Guardar estado al gemelo». Valores simulados no son mediciones de un paciente.")
# Páginas que no llevan barra: Hoy es el contexto (su monitoreo dice lo mismo, con más detalle) y la Ruta tiene su
# propia franja fija abajo («Tu paciente ahora: …», con lo que guardaste en la unidad).
WITHOUT_BAR = frozenset({"inicio", "ruta"})


def ai_state_text() -> str:
    """El estado real de la IA en esta sesión, en palabras (el mismo criterio que el menú lateral)."""
    from app.utils import ai_session

    if ai_session.session_gemini_key():
        return "IA activa con Gemini, nivel gratuito"
    if ai_session.session_api_key():
        return "IA activa con tu clave"
    if ai_session.env_key_configured():
        return "IA activa con la clave del servidor"
    return "IA apagada"


def context_html() -> str:
    """El HTML de la barra (una sola pieza: las pruebas la leen entera)."""
    from app.utils.patient_banner import (
        NO_PATIENT_TEXT, VITALS, _value_html, active_source_label, read_active_vitals,
    )
    from clinical.calculators import news2_partial

    vitals = read_active_vitals()
    quiet = f"color:{PALETTE.NEUTRAL};"
    ai = f"<span style='{quiet}'>{html.escape(ai_state_text())}</span>"
    if vitals.patient_id is None:
        body = (f"<span style='{quiet}'>○ <b>{NO_PATIENT_TEXT}</b> — abre el Gemelo digital o guarda un estado desde "
                f"un laboratorio para crear el paciente que comparten todas las páginas.</span>")
        return f"<div class='{CONTEXT_CLASS}'>{body}<span class='bc-context-sep'>·</span>{ai}</div>"
    raw = {key: (d.value if d is not None else None) for key, d in vitals.values.items()}
    components = news2_partial(pulse=raw["hr"], respiratory_rate=raw["rr"], spo2=raw["spo2"]).components
    values = " &nbsp;·&nbsp; ".join(
        _value_html(label, vitals.values[key], components.get(component), vitals.origins.get(key))
        for key, label, _domain, _name, component in VITALS
    )
    head = (f"<b>Paciente activo</b> <code>{html.escape(vitals.short_id)}</code> &nbsp;·&nbsp; "
            f"Fuente activa: {html.escape(active_source_label())} &nbsp;·&nbsp; {ai}")
    return f"<div class='{CONTEXT_CLASS}'>{head}<br>{values}</div>"


def _render_evidence() -> None:
    from app.utils.patient_banner import PASSPORT_FIELDS, VITALS, passport_args, read_active_vitals

    vitals = read_active_vitals()
    if vitals.patient_id is None:
        return
    with st.popover("Evidencia", help="De dónde sale cada valor de la barra: tipo de dato, regla y fuente."):
        st.caption(CONTEXT_NOTE)
        for key, label, *_rest in VITALS:
            valor, procedencia = passport_args(vitals, key)
            view = passport_view(PASSPORT_FIELDS[key], valor, procedencia)
            if view is None:
                continue
            with st.expander(label):
                render_passport_body(view)


def open_slot(url: str):
    """El lugar de la barra, arriba de la página `url` (None en Hoy). Se abre ANTES de dibujar la página y se llena
    después con `fill`: así la barra queda arriba y dice el paciente tal como quedó (el gemelo lo crea al abrirse)."""
    if url in WITHOUT_BAR:
        return None
    return st.container(key=CONTEXT_KEY)


def fill(slot) -> None:
    with slot:
        left, right = st.columns([6, 1], vertical_alignment="center")
        with left:
            st.markdown(context_html(), unsafe_allow_html=True)
        with right:
            _render_evidence()
