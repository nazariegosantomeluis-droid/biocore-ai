"""Cierre de la Fase 1 de la Foundation Release (2026-12-07): revisión del menú y de la navegación (brief §5, punto D).

- Las direcciones (`url_path`) de la Foundation Release no cambian: un enlace guardado o compartido sigue abriendo.
- Todo enlace entre páginas escrito en el código apunta a una página registrada y nunca a una retirada.
- El menú lateral es solo navegación más el selector de idioma, la búsqueda y el estado de la IA: los controles de un
  laboratorio que hoy viven ahí (la fuente de la señal) están listados aquí, uno por uno; uno nuevo hace fallar la
  prueba y obliga a decidir dónde va (auditoría §12: moverlos a la página espera la decisión de Luis).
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

# Controles de laboratorio que hoy se dibujan en el menú lateral (contexto `PAGE` de `app/instruments/base.py` y las
# páginas que no son instrumentos). Inventario del 2026-12-07; moverlos a la página es una decisión pendiente.
SIDEBAR_LAB_CONTROLS = {
    "ecg": {"Origen del ECG", "FC de la simulación (lpm)"},
    "multisensor": {"▶ Buscar la placa", "🔄 Leer los últimos segundos"},
    "respiratorio": {"Seleccionar Tema:", "Registro real"},
    "eeg": {"Origen de datos"},
    "emg": {"Origen EMG", "fs (Hz)", "Duración (s)"},
    "hrv": {"Origen de la HRV", "FC base (lpm)", "Amplitud RSA (lpm)", "Frecuencia respiratoria (rpm)",
            "Duración (seg)"},
}
SHELL_CONTROLS = {"Idioma · Language", "Buscar una página"}
_WIDGETS = ("radio", "selectbox", "slider", "number_input", "text_input", "checkbox", "toggle", "button",
            "file_uploader", "multiselect", "select_slider")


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
