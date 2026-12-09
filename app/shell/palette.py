"""Paleta de comandos: Ctrl/Cmd + K abre un buscador de páginas (Foundation Release, 2026-12-07; brief §12).

Busca por el nombre de la página, el de su espacio y su descripción (la de las tarjetas de los espacios), sin acentos
ni mayúsculas; cada palabra escrita tiene que aparecer en alguno de los tres. Sin texto, ofrece los siete espacios.
Nunca ofrece una página retirada. Escape cierra el diálogo (lo hace Streamlit).

El atajo es el de `st.button(shortcut=…)` de Streamlit (1.67): «Mod» es Ctrl en Windows y Linux y Cmd en macOS.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional

import streamlit as st

from app.shell import spaces

SHORTCUT = "Mod+K"
OPEN_KEY = "bc_palette_open"
QUERY_KEY = "bc_palette_query"
OPEN_FLAG = "bc_palette_is_open"
MAX_RESULTS = 12

# Descripciones de páginas que ninguna tarjeta de espacio describe (las demás salen de `hubs`).
_EXTRA_DESCRIPTIONS = {
    "ruta": "Unidades por sistema: Corazón, Respiración, Cerebro, Músculo e Integración.",
    "sistema": "Qué versión corre, la base de datos, la IA y los puertos de los equipos, leídos en el momento.",
    "ajustes": "La clave de IA (opcional) y los textos legales.",
}


@dataclass(frozen=True)
class Result:
    url: str
    title: str
    space: str
    description: str


def fold(text: str) -> str:
    """Minúsculas y sin acentos: «Respiración» y «respiracion» son la misma búsqueda."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _descriptions() -> Dict[str, str]:
    from app.supermodules import hubs

    out: Dict[str, str] = {}
    for groups in (hubs.PATIENT_GROUPS, hubs.LAB_GROUPS, hubs.PRACTICE_GROUPS, hubs.LIBRARY_GROUPS,
                   (("", hubs.SETTINGS_LINKS),)):
        for _heading, cards in groups:
            for url, description in cards:
                out.setdefault(url, description)          # la primera tarjeta de una página es su descripción
    out.update(spaces.SPACE_DESCRIPTIONS)
    out.update(_EXTRA_DESCRIPTIONS)
    return out


def catalog() -> List[Result]:
    descriptions = _descriptions()
    return [Result(url, title, spaces.SPACE_TITLE[space], descriptions.get(url, ""))
            for space, url, title in spaces.PAGES if url not in spaces.RETIRED]


def _score(entry: Result, words: List[str]) -> Optional[int]:
    title, space, description = fold(entry.title), fold(entry.space), fold(entry.description)
    total = 0
    for word in words:
        if title == word:
            total += 8
        elif title.startswith(word):
            total += 5
        elif word in title:
            total += 3
        elif word in space:
            total += 2
        elif word in description:
            total += 1
        else:
            return None                                   # cada palabra tiene que aparecer en algún lado
    return total


def search(query: str) -> List[Result]:
    """Las páginas que corresponden a `query`, de la más a la menos parecida (empates: el orden del menú)."""
    entries = catalog()
    words = fold(query).split()
    if not words:
        order = [url for url, _title in spaces.SPACES]
        return sorted((e for e in entries if e.url in order), key=lambda e: order.index(e.url))
    scored = [(score, i, e) for i, e in enumerate(entries) if (score := _score(e, words)) is not None]
    return [e for _score_, _i, e in sorted(scored, key=lambda t: (-t[0], t[1]))]


def _open(url: str) -> None:
    st.session_state[OPEN_FLAG] = url                     # abierta EN esta página: al ir a otra, se cierra sola


def _close() -> None:
    st.session_state.pop(OPEN_FLAG, None)
    st.session_state.pop(QUERY_KEY, None)


@st.dialog("Buscar en Biocore", width="large", on_dismiss=_close)
def _dialog() -> None:
    from app.utils import navigation as nav

    query = st.text_input("Página, espacio o tema", key=QUERY_KEY, placeholder="Por ejemplo: ECG, variabilidad, caso",
                          label_visibility="collapsed", type="search", live=True)   # resultados mientras escribes
    results = search(query)[:MAX_RESULTS]
    if not results:
        st.caption("Ninguna página coincide. Prueba con otra palabra: el nombre de un laboratorio, un tema o un espacio.")
        return
    for result in results:
        page = nav.page(result.url)
        if page is None:
            continue
        label = f"{result.title} · espacio" if spaces.is_space(result.url) else f"{result.title} · {result.space}"
        st.page_link(page, label=label, help=result.description or None)
    st.caption("Escape cierra este buscador.")


def render_palette_trigger(current_url: str, target=None) -> None:
    """El botón del menú lateral que abre la paleta; su atajo es Ctrl/Cmd + K. Elegir una página cambia de página y,
    con eso, la paleta queda cerrada (se abrió en otra)."""
    with (target if target is not None else st.sidebar):
        st.button("Buscar una página", key=OPEN_KEY, shortcut=SHORTCUT, on_click=_open, args=(current_url,),
                  width="stretch", help="Abre el buscador de páginas (Ctrl/Cmd + K).")
    opened_at = st.session_state.get(OPEN_FLAG)
    if opened_at is None:
        return
    if opened_at != current_url:
        _close()
        return
    _dialog()
