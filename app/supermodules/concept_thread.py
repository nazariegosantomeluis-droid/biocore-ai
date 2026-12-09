"""Hilo del concepto (visión 2027, piloto C2/C3, 2026-12-09; decisión de Luis: «Hilo del concepto en el ECG»).

Un bloque compartido con cinco filas fijas, para que aprender sea el hilo de la plataforma:

- **Aprende**: el tema firmado en la página Temas.
- **Observa**: el laboratorio del tema.
- **Practica**: la lección del Quiz o los cuestionarios del laboratorio; si el tema no tiene, lo dice.
- **Pregunta**: Pregunta a Biocore con el concepto y una pregunta de partida que no afirma nada.
- **Fuente**: cada clave de la teoría firmada, que abre su referencia en la Bibliografía.

Todo sale de `ui_catalog.TOPICS` (teoría, banco, laboratorio) y de `bibliography`; este módulo no escribe texto médico.
Privacidad: lo único que viaja a Pregunta es el tema y la página de llegada, en `st.session_state` (P1 de Pregunta);
nunca un signo del paciente.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import MutableMapping, Optional, Sequence, Tuple

from app.supermodules import ui_catalog as C

STEPS = ("Aprende", "Observa", "Practica", "Pregunta", "Fuente")
TITLE = "Este concepto en Biocore"
HERE = "Aquí"
NO_PRACTICE = "Sin actividad para este tema todavía."
NO_LAB = "Sin laboratorio para este tema."
ASK_LABEL = "Preguntar sobre este concepto"     # la pregunta de partida va en el campo de Pregunta, no en el botón

# Mismas claves que leen las páginas de destino.
QUESTION_KEY = "ask_biocore_question"           # = academia.ask.QUESTION_KEY
ASK_CONTEXT_KEY = "ask_biocore_context"         # {"topic": <clave del tema>, "from": <url_path>}
BIBLIO_FOCUS_KEY = "bibliografia_focus"         # clave de la referencia con la que abre la Bibliografía
LESSON_KEY = "academia_lesson"                  # selector «Lección» del Quiz de la Academia
THREAD_TOPIC_KEY = "bc_thread_topic"            # tema elegido en el hilo de un laboratorio

# Prácticas que el catálogo no apunta como categoría del Quiz de la Academia pero tienen su banco firmado.
PRACTICE_LESSON = {"news2": "NEWS2"}            # banco N1–N9, firmado el 2026-11-17 (concepto «news2»)
PRACTICE_PAGE = {"eeg": "cuestionarios"}        # banco `EEG_QUESTIONS`, en Cuestionarios de los laboratorios
# Teoría cuya fuente se escribió completa en vez de con su clave: la misma referencia de la Bibliografía.
SOURCE_KEYS = {"patrones": ("B2012",), "eeg_bandas": ("IFCN2017",)}


@dataclass(frozen=True)
class Row:
    step: str
    label: str
    target: Optional[Tuple[str, str]] = None        # ("topic"|"page"|"lesson"|"ask", valor); None = sin destino
    targets: Tuple[Tuple[str, str], ...] = ()       # solo la fila Fuente: (("ref", clave), …)
    note: str = ""
    here: bool = False


def starter_question(topic_key: str) -> str:
    return f"¿Qué dice la teoría firmada sobre «{C.TOPIC_BY_KEY[topic_key].theory.title}»?"


def source_keys(topic_key: str) -> Tuple[str, ...]:
    if topic_key in SOURCE_KEYS:
        return SOURCE_KEYS[topic_key]
    return tuple(dict.fromkeys(re.findall(r"\[([A-Z][A-Z0-9]+)\]", C.TOPIC_BY_KEY[topic_key].theory.source)))


def _page_title(url_path: str) -> str:
    from app.shell.spaces import TITLE_OF

    return TITLE_OF.get(url_path, url_path)


def thread_rows(topic_key: str, here: Optional[str] = None) -> Sequence[Row]:
    topic = C.TOPIC_BY_KEY[topic_key]
    title = topic.theory.title

    if topic.quiz_category:
        practice = Row("Practica", f"Quiz · {topic.quiz_category}", ("lesson", topic.quiz_category))
    elif topic_key in PRACTICE_LESSON:
        practice = Row("Practica", f"Quiz · {PRACTICE_LESSON[topic_key]}", ("lesson", PRACTICE_LESSON[topic_key]))
    elif topic.quiz_bank in PRACTICE_PAGE:
        page = PRACTICE_PAGE[topic.quiz_bank]
        practice = Row("Practica", _page_title(page), ("page", page))
    else:
        practice = Row("Practica", "", None, note=NO_PRACTICE)

    observe = (Row("Observa", _page_title(topic.lab), ("page", topic.lab), here=here == topic.lab) if topic.lab
               else Row("Observa", "", None, note=NO_LAB))
    keys = source_keys(topic_key)
    rows = (
        Row("Aprende", title, ("topic", topic_key), here=here == "temas"),
        observe,
        Row(practice.step, practice.label, practice.target, note=practice.note,
            here=practice.target is not None and practice.target[0] == "page" and here == practice.target[1]),
        Row("Pregunta", ASK_LABEL, ("ask", topic_key), here=here == "pregunta"),
        Row("Fuente", " ".join(f"[{k}]" for k in keys), None, targets=tuple(("ref", k) for k in keys),
            here=here == "bibliografia"),
    )
    return rows


def prepare_question(state: MutableMapping, topic_key: str, from_page: str) -> None:
    """Lo único que viaja a Pregunta a Biocore: el tema y la página de llegada, y la pregunta de partida."""
    state[ASK_CONTEXT_KEY] = {"topic": topic_key, "from": from_page}
    state[QUESTION_KEY] = starter_question(topic_key)


# ── Pantalla ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _go(url_path: str) -> None:
    import streamlit as st

    from app.utils import navigation as nav

    target = nav.page(url_path)
    if target is not None:
        st.switch_page(target)


def _act(target: Tuple[str, str], here: str) -> None:
    import streamlit as st

    kind, value = target
    if kind == "topic":
        st.session_state[C.SELECTED_TOPIC_KEY] = value
        _go("temas")
    elif kind == "page":
        _go(value)
    elif kind == "lesson":
        st.session_state[LESSON_KEY] = value
        _go("quiz")
    elif kind == "ask":
        prepare_question(st.session_state, value, here)
        _go("pregunta")
    elif kind == "ref":
        st.session_state[BIBLIO_FOCUS_KEY] = value
        _go("bibliografia")


def render_ref_buttons(keys: Sequence[str], here: str, key_prefix: str) -> None:
    """Un botón por clave que abre su referencia en la Bibliografía (lo usa también Pregunta a Biocore)."""
    import streamlit as st

    with st.container(horizontal=True, gap="small"):
        for k in keys:
            if st.button(f"[{k}]", key=f"{key_prefix}{k}", type="tertiary", help="Abrir la referencia en la Bibliografía"):
                _act(("ref", k), here)


def render_concept_thread(topic_keys: Sequence[str], here: str) -> None:
    """El hilo de uno de `topic_keys` (con más de uno, un selector). Abre en el tema que el estudiante eligió en Temas
    si es de esta lista."""
    import streamlit as st

    keys = [k for k in topic_keys if k in C.TOPIC_BY_KEY]
    if not keys:
        return
    with st.container(key="bc_thread", gap="small"):
        st.markdown(f"##### {TITLE}")
        if len(keys) > 1:
            chosen = st.session_state.get(C.SELECTED_TOPIC_KEY)
            if st.session_state.get(THREAD_TOPIC_KEY) not in keys:
                st.session_state[THREAD_TOPIC_KEY] = chosen if chosen in keys else keys[0]
            topic_key = st.selectbox("Concepto", keys, key=THREAD_TOPIC_KEY,
                                     format_func=lambda k: C.TOPIC_BY_KEY[k].theory.title)
        else:
            topic_key = keys[0]
        for row in thread_rows(topic_key, here=here):
            with st.container(horizontal=True, gap="small", vertical_alignment="center",
                              key=f"bc_thread_row_{row.step.lower()}"):
                st.markdown(f"<span class='bc-thread-step'>{row.step}</span>", unsafe_allow_html=True)
                if row.here:
                    st.markdown(f"<span class='bc-thread-here'>{HERE}</span>", unsafe_allow_html=True)
                elif row.targets:
                    render_ref_buttons([k for _, k in row.targets], here, "bc_thread_ref_")
                elif row.target is None:
                    st.caption(row.note)
                elif st.button(row.label, key=f"bc_thread_{row.step.lower()}" if row.step != "Pregunta" else "bc_thread_ask",
                               type="tertiary"):
                    _act(row.target, here)
