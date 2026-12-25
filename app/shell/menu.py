"""Menú lateral propio (identidad v2, tarea 4, 2026-12-24; `docs/evolution/11_IDENTIDAD_V2.md` §3.5 y §9).

Decisión de Luis «Con los 4 sistemas»: los siete espacios de `app/shell/spaces.py` y, justo debajo de Laboratorios,
los cuatro sistemas, cada uno con su cuadrito de color junto a su nombre (el color nunca va solo) y abriendo una página
que ya existe: Corazón → ECG, Respiración → Respiración, Cerebro → EEG, Músculo → EMG. Ningún `url_path` nuevo.

`st.navigation(..., position="hidden")` (en `app/main.py`) sigue registrando las 36 páginas; este menú las enlaza con
`st.page_link` dentro de `st.container(key="bc_menu")`. Una página fuera del menú (Variabilidad cardiaca, la
Bibliografía…) marca su espacio y, si es de un sistema (`SYSTEM_OF_PAGE`), también la entrada de su sistema: cada
entrada va en un contenedor con clave `bc_menu_on_<url>` (marcada) o `bc_menu_item_<url>`, y el CSS de
`design_system.inject_global_theme` la dibuja por esa clave y por el `href` del enlace, nunca por la estructura interna
de Streamlit.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Optional, Tuple

import streamlit as st

from app.shell import spaces
from app.utils import i18n
from app.utils import navigation as nav
from app.utils.design_system import SYSTEM_OF_PAGE, SYSTEMS

MENU_KEY = "bc_menu"
MARKED_PREFIX = "bc_menu_on_"
ITEM_PREFIX = "bc_menu_item_"


@dataclass(frozen=True)
class MenuItem:
    url_path: str
    label: str
    level: int                       # 0 = un espacio; 1 = un sistema, bajo Laboratorios
    system: Optional[str] = None     # clave de `SYSTEMS` (solo en el nivel 1)


# La página que abre cada sistema: la primera de las suyas (§9 del diseño: Corazón → ECG; la Variabilidad cardiaca,
# también de Corazón, se enlaza desde el ECG y desde Laboratorios). El CSS del menú (`menu_systems_css`) lee lo mismo.
SYSTEM_ENTRY = tuple((key, system.pages[0]) for key, system in SYSTEMS.items())


def _build_menu() -> Tuple[MenuItem, ...]:
    items = []
    for url, title in spaces.SPACES:
        items.append(MenuItem(url, title, 0))
        if url == "laboratorios":
            items.extend(MenuItem(page, SYSTEMS[key].name, 1, key) for key, page in SYSTEM_ENTRY)
    return tuple(items)


MENU: Tuple[MenuItem, ...] = _build_menu()
_ENTRY_OF_SYSTEM = {item.system: item.url_path for item in MENU if item.system is not None}


def marked(current_url: str) -> Tuple[str, ...]:
    """Las entradas del menú que marca la página abierta: su espacio (`SPACE_OF`, el `DESTINATION_OF` de `app/main.py`)
    y, si la página es de un sistema, la entrada de ese sistema."""
    out = []
    space = spaces.SPACE_OF.get(current_url)
    if space is not None:
        out.append(space)
    system = SYSTEM_OF_PAGE.get(current_url)
    if system is not None:
        out.append(_ENTRY_OF_SYSTEM[system])
    return tuple(out)


_LABEL_OF = {item.url_path: item.label for item in MENU}


def where_text(current_url: str) -> str:
    """«Estás en: <espacio> › <entrada de sistema> › <página>», en el idioma de la sesión. `st.page_link` no pone
    `aria-current` y la marca del menú es visual: esta línea, solo para el lector de pantalla, dice lo mismo. En un
    espacio, solo el espacio («Estás en: Hoy»)."""
    space = spaces.SPACE_OF.get(current_url)
    if space is None:
        return ""
    parts = [i18n.t(spaces.SPACE_TITLE[space])]
    system = SYSTEM_OF_PAGE.get(current_url)
    if system is not None:
        parts.append(i18n.t(_LABEL_OF[_ENTRY_OF_SYSTEM[system]]))
    # Fuera de la entrada de su sistema o de su espacio, también el nombre de la página (p. ej. «… › Corazón ›
    # Variabilidad cardiaca»).
    if current_url != (_ENTRY_OF_SYSTEM[system] if system is not None else space):
        parts.append(i18n.t(spaces.TITLE_OF[current_url]))
    return f"{i18n.t('Estás en')}: " + " › ".join(parts)


def render_menu(current_url: str) -> None:
    """Dibuja el menú en el menú lateral. Las páginas salen del registro de esta sesión (`navigation.register`, que
    `app/main.py` llena antes); una entrada sin página registrada no se dibuja (no pasa en la app). Primero, la línea
    oculta «Estás en: …» (clase `bc-sr-only`) para el lector de pantalla."""
    on = set(marked(current_url))
    with st.sidebar.container(key=MENU_KEY):
        where = where_text(current_url)
        if where:
            st.markdown(f"<span class='bc-sr-only'>{html.escape(where)}</span>", unsafe_allow_html=True)
        for item in MENU:
            page = nav.page(item.url_path)
            if page is None:
                continue
            prefix = MARKED_PREFIX if item.url_path in on else ITEM_PREFIX
            with st.container(key=f"{prefix}{item.url_path}"):
                st.page_link(page, label=i18n.t(item.label))
