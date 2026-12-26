"""Cierre de la Fase 1 de la Foundation Release (2026-12-07): revisión del menú y de la navegación (brief §5, punto D).

- Las direcciones (`url_path`) de la Foundation Release no cambian: un enlace guardado o compartido sigue abriendo.
- Todo enlace entre páginas escrito en el código apunta a una página registrada y nunca a una retirada.
- El menú lateral es solo navegación más el selector de idioma, la búsqueda y el estado de la IA: desde el 2026-12-09
  ningún laboratorio dibuja ahí sus controles (decisión de Luis: «Sí, junto a la señal»).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.shell import spaces
from tests.test_fase1_t2_pulido import MAIN

# Las 36 direcciones del 2026-12-07 (34 de antes + `laboratorios` y `sistema`).
FOUNDATION_URLS = frozenset({
    "inicio", "paciente", "gemelo", "pacientes", "comparar", "modelo-3d", "laboratorios", "ecg", "multisensor",
    "respiratorio", "eeg", "emg", "hrv", "biomarcadores", "calculadoras", "ruta", "quiz", "caso-ciego", "desafio-ecg",
    "caso-guiado", "cuestionarios", "casos-simulador", "what-if", "detective", "mi-sesion", "biblioteca", "temas",
    "teoria", "referencias", "ecg-3d", "bibliografia", "pregunta", "ajustes", "sistema", "terminos", "privacidad",
})

# Controles de laboratorio en el menú lateral: ninguno. Experiencia visual (2026-12-09, decisión de Luis «Sí, junto a la
# señal»): la fuente y sus controles van en la barra de arriba de la señal (`page_context`, `app/instruments/base.py`).
SIDEBAR_LAB_CONTROLS: dict = {}
SHELL_CONTROLS = {"Idioma · Language", "Buscar una página"}
_WIDGETS = ("radio", "selectbox", "slider", "number_input", "text_input", "checkbox", "toggle", "button",
            "file_uploader", "multiselect", "select_slider", "button_group")


def test_las_direcciones_de_la_foundation_release_no_cambian():
    assert {url for _space, url, _title in spaces.PAGES} == FOUNDATION_URLS
    assert len(spaces.PAGES) == len(FOUNDATION_URLS)          # sin direcciones repetidas


def test_cada_pagina_esta_en_uno_de_los_siete_espacios():
    names = [s for s, _ in spaces.SPACES]
    assert names == ["inicio", "paciente", "laboratorios", "ruta", "biblioteca", "pregunta", "ajustes"]
    for space, url, _title in spaces.PAGES:
        assert space in names, url


def test_todo_enlace_del_codigo_va_a_una_pagina_registrada_y_no_retirada():
    bad = []
    for path in Path("app").rglob("*.py"):
        for m in re.finditer(r"""\blink\(\s*["']([a-z0-9-]+)["']""", path.read_text(encoding="utf-8")):
            if m.group(1) not in FOUNDATION_URLS or m.group(1) in spaces.RETIRED:
                bad.append(f"{path}: {m.group(1)}")
    assert bad == []


@pytest.mark.parametrize("url", sorted(FOUNDATION_URLS))
def test_el_menu_lateral_no_suma_controles_nuevos(url):
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = url
    at.run()
    assert at.exception == [], at.exception
    labels = {getattr(e, "label", "") for kind in _WIDGETS for e in getattr(at.sidebar, kind, [])}
    assert labels - SHELL_CONTROLS <= SIDEBAR_LAB_CONTROLS.get(url, set())
    # Identidad v2 (2026-12-24): el menú propio (`bc_menu`) es solo enlaces, los mismos en todas las direcciones: los
    # siete espacios y los cuatro sistemas, ninguno a una página retirada ni sin registrar.
    from app.shell import menu

    block = at.sidebar.get_by_key("bc_menu")
    assert {type(n).__name__ for n in block} <= {"Block", "PageLink", "Markdown"}   # la línea «Estás en: …»
    assert len(block.get("markdown")) == 1
    links = [e.proto.page or url for e in block.get("page_link")]          # la página de arranque tiene url_path ""
    assert links == [item.url_path for item in menu.MENU]
    assert set(links) <= FOUNDATION_URLS and not set(links) & spaces.RETIRED
