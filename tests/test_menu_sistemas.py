"""Identidad v2, tarea 4 (2026-12-24): logo de Biocore y menú propio con los cuatro sistemas.

Decisiones de Luis (docs/evolution/11_IDENTIDAD_V2.md §9): «Con los 4 sistemas» (bajo Laboratorios, Corazón → ECG,
Respiración → Respiración, Cerebro → EEG y Músculo → EMG; ningún `url_path` nuevo) y «Quitarlo» (sin OmniCore en la
app). El menú pasa a ser propio (`app/shell/menu.py`): `st.navigation(..., position="hidden")` sigue registrando las 36
páginas y el menú lateral las enlaza con `st.page_link` dentro de `st.container(key="bc_menu")`.

- El menú son los siete espacios en su orden y, justo después de Laboratorios, los cuatro sistemas.
- Cada entrada abre una página que ya existía; ninguna retirada.
- Una página fuera del menú, abierta por su dirección, sigue funcionando y el menú marca su espacio (y su sistema).
- Ningún archivo de `app/` pide el logo de OmniCore; el favicon y `st.logo` son los de Biocore v2.
- El menú es solo navegación: ningún control de laboratorio en él.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.shell import spaces
from app.utils import i18n
from app.utils.design_system import SYSTEMS

MAIN = str(Path("app/main.py").resolve())

# (url_path, rótulo, nivel, sistema): los rótulos y el orden del diseño, al pie de la letra.
EXPECTED = [
    ("inicio", "Hoy", 0, None),
    ("paciente", "Paciente", 0, None),
    ("laboratorios", "Laboratorios", 0, None),
    ("ecg", "Corazón", 1, "corazon"),
    ("respiratorio", "Respiración", 1, "respiracion"),
    ("eeg", "Cerebro", 1, "cerebro"),
    ("emg", "Músculo", 1, "musculo"),
    ("ruta", "Ruta", 0, None),
    ("biblioteca", "Biblioteca", 0, None),
    ("pregunta", "Pregunta a Biocore", 0, None),
    ("ajustes", "Ajustes", 0, None),
]
SAME_IN_BOTH = {"ECG", "EEG", "EMG"}


def _open(url: str) -> AppTest:
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = url
    at.run()
    assert at.exception == [], (url, at.exception)
    return at


def _menu_links(at: AppTest, start: str) -> list:
    """(url_path, rótulo) de los enlaces del menú propio, en su orden. La página por defecto (la de arranque) tiene
    url_path "" en Streamlit: se nombra por la de arranque."""
    block = at.sidebar.get_by_key("bc_menu")
    return [(e.proto.page or start, e.proto.label) for e in block.get("page_link")]


def _marked(at: AppTest) -> set:
    block = at.sidebar.get_by_key("bc_menu")
    return {n.key[len("bc_menu_on_"):] for n in block if (getattr(n, "key", None) or "").startswith("bc_menu_on_")}


def test_menu_tiene_siete_espacios_y_cuatro_sistemas():
    from app.shell import menu

    assert [(i.url_path, i.label, i.level, i.system) for i in menu.MENU] == EXPECTED
    assert [(i.url_path, i.label) for i in menu.MENU if i.level == 0] == list(spaces.SPACES)
    for item in menu.MENU:
        if item.system is not None:                        # el rótulo es el nombre del sistema y abre una de sus páginas
            assert item.label == SYSTEMS[item.system].name and item.url_path in SYSTEMS[item.system].pages
            assert spaces.SPACE_OF[item.url_path] == "laboratorios"
    with pytest.raises(dataclasses.FrozenInstanceError):
        menu.MENU[0].label = "otro"
    for item in menu.MENU:                                 # el selector de idioma también traduce el menú
        assert item.label in i18n.EN or item.label in SAME_IN_BOTH, item.label


def test_cada_entrada_abre_una_pagina_registrada():
    from app.shell import menu

    registered = {url for _space, url, _title in spaces.PAGES}
    urls = [i.url_path for i in menu.MENU]
    assert set(urls) <= registered and len(urls) == len(set(urls))
    assert not set(urls) & spaces.RETIRED
    at = _open("inicio")
    assert _menu_links(at, "inicio") == [(url, label) for url, label, _level, _system in EXPECTED]


@pytest.mark.parametrize("url,marked", [
    ("hrv", {"laboratorios", "ecg"}),            # Variabilidad cardiaca es de Corazón, aunque Corazón abra el ECG
    ("bibliografia", {"biblioteca"}),
    ("ecg", {"laboratorios", "ecg"}),
    ("eeg", {"laboratorios", "eeg"}),
    ("calculadoras", {"laboratorios"}),          # en Laboratorios, sin sistema
    ("laboratorios", {"laboratorios"}),
    ("inicio", {"inicio"}),
    ("sistema", {"ajustes"}),
    ("biomarcadores", {"laboratorios"}),         # retirada: abre, dice por qué y marca su espacio
])
def test_pagina_oculta_marca_su_espacio(url, marked):
    from app.shell import menu

    assert set(menu.marked(url)) == marked
    at = _open(url)
    assert _marked(at) == marked
    assert _menu_links(at, url) == [(u, label) for u, label, _level, _system in EXPECTED]   # el menú, completo
    if not spaces.is_space(url):                 # y la página sigue diciendo dónde vive (T5)
        space = spaces.SPACE_OF[url]
        assert any(e.proto.page == space and e.proto.label.startswith(spaces.SPACE_TITLE[space])
                   for e in at.main.get("page_link")), url


def test_sin_omnicore():
    # «Pide» = nombra un archivo o una carpeta de OmniCore («omnicore/…», «omnicore-logotipo…»); un comentario que
    # cuenta la historia no pide nada.
    asked = [str(p) for p in Path("app").rglob("*") if p.is_file() and p.suffix in {".py", ".toml", ".css", ".js",
                                                                                   ".html", ".svg"}
             and re.search(r"omnicore[-_/.]", p.read_text(encoding="utf-8").lower())]
    assert asked == []
    assert not Path("app/static/marca/omnicore").exists()
    src = Path("app/main.py").read_text(encoding="utf-8")
    logo = re.search(r"st\.logo\((.*?)\)\n", src, re.S).group(1)
    assert '"biocore-logo.svg"' in logo and '"biocore-isotipo.svg"' in logo


def test_el_favicon_es_el_isotipo_v2():
    """El favicon de la pestaña es el isotipo del kit v2 (tinta y naranja de marca), no el teal del kit v1.1."""
    from PIL import Image

    src = Path("app/main.py").read_text(encoding="utf-8")
    icon = re.search(r"page_icon=os\.path\.join\((.*?)\),\n", src, re.S).group(1)
    path = Path(*[part.strip().strip('"') for part in icon.split(",")[1:]])
    image = Image.open(path).convert("RGBA")
    pixels = [image.getpixel((x, y)) for y in range(image.height) for x in range(image.width)]
    opaque = [px[:3] for px in pixels if px[3] == 255]
    assert opaque, "el favicon está vacío"
    tinta, naranja = (0x1C, 0x22, 0x30), (0xE8, 0x59, 0x0C)
    near = lambda a, b: max(abs(x - y) for x, y in zip(a, b)) <= 8
    # Los bordes del trazo mezclan tinta y naranja; el resto es uno de los dos.
    assert sum(near(px, tinta) or near(px, naranja) for px in opaque) >= 0.85 * len(opaque)
    assert any(near(px, naranja) for px in opaque) and any(near(px, tinta) for px in opaque)
    assert not [px for px in opaque if px[1] > px[0] + 40 and px[2] > px[0] + 40]     # nada teal (v1.1: #0891b2)


SHELL_CONTROLS = {"Idioma · Language", "Buscar una página"}
_WIDGETS = ("radio", "selectbox", "slider", "number_input", "text_input", "checkbox", "toggle", "button",
            "file_uploader", "multiselect", "select_slider", "segmented_control", "pills", "button_group")


@pytest.mark.parametrize("url", ["ecg", "respiratorio", "eeg", "emg", "hrv", "multisensor", "calculadoras"])
def test_menu_sin_controles_de_laboratorio(url):
    """Lo de `test_navegacion_cierre_fase1`: el menú lateral es solo navegación más el pie (buscar, IA, idioma)."""
    at = _open(url)
    block = at.sidebar.get_by_key("bc_menu")
    kinds = {type(n).__name__ for n in block}
    assert kinds <= {"Block", "PageLink", "Markdown"}, kinds           # dentro del menú, enlaces y su línea oculta
    assert len(block.get("markdown")) == 1                             # solo «Estás en: …»
    labels = {getattr(e, "label", "") for kind in _WIDGETS for e in getattr(at.sidebar, kind, [])}
    assert labels <= SHELL_CONTROLS, labels - SHELL_CONTROLS


def test_el_css_del_menu_va_por_su_contenedor_y_cada_sistema_lleva_su_color_con_su_nombre(monkeypatch):
    from app.shell import menu
    from app.utils import design_system as DS

    captured = []
    monkeypatch.setattr(DS.st, "markdown", lambda body, **_kw: captured.append(body))
    DS.inject_global_theme()
    css = "".join(captured)
    assert "stSidebarNav" not in css                                    # el menú de Streamlit ya no se dibuja
    for item in menu.MENU:                     # `href` relativo (como lo escribe `st.page_link`) y absoluto
        assert f'.st-key-bc_menu a[href="{item.url_path}"]' in css, item.url_path
        assert f'.st-key-bc_menu a[href$="/{item.url_path}"]' in css, item.url_path
    for item in menu.MENU:
        if item.system is not None:                                     # el cuadrito, junto al nombre del sistema
            rule = re.search(r'\.st-key-bc_menu a\[href\$="/' + item.url_path + r'"\]::after \{([^}]*)\}', css)
            assert rule and SYSTEMS[item.system].strong in rule.group(1), item.url_path
    assert '[class*="st-key-bc_menu_on_"]' in css                        # la marca del espacio (y del sistema)


@pytest.mark.parametrize("url,where", [
    ("hrv", "Estás en: Laboratorios › Corazón › Variabilidad cardiaca"),
    ("ecg", "Estás en: Laboratorios › Corazón"),
    ("bibliografia", "Estás en: Biblioteca › Bibliografía"),
    ("inicio", "Estás en: Hoy"),
])
def test_el_menu_dice_donde_estas_al_lector_de_pantalla(url, where):
    """`st.page_link` no pone `aria-current`: dentro de `bc_menu`, una línea solo para el lector de pantalla
    (`bc-sr-only`) dice el espacio y la entrada de sistema o la página abierta (decisión del controlador, sin JS)."""
    from app.shell import menu

    assert menu.where_text(url) == where
    at = _open(url)
    lines = [m.value for m in at.sidebar.get_by_key("bc_menu").get("markdown")]
    assert len(lines) == 1 and "class='bc-sr-only'" in lines[0] and where in lines[0], lines


def test_donde_estas_en_ingles():
    from app.shell import menu

    assert "Estás en" in i18n.EN
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "inicio"
    at.session_state[i18n.LANG_KEY] = "en"
    at.run()
    assert at.exception == []
    lines = [m.value for m in at.sidebar.get_by_key("bc_menu").get("markdown")]
    assert "You are in: Today" in lines[0], lines
    assert menu.where_text("ecg") == "Estás en: Laboratorios › Corazón"     # fuera de una sesión, en español


def test_la_linea_del_menu_va_escapada_en_el_html(monkeypatch):
    from app.shell import menu

    monkeypatch.setitem(spaces.TITLE_OF, "hrv", "<b>a & b</b>")
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "hrv"
    at.run()
    line = at.sidebar.get_by_key("bc_menu").get("markdown")[0].value
    assert "&lt;b&gt;a &amp; b&lt;/b&gt;" in line and "<b>" not in line, line
