"""Tema v2 en toda la app (identidad «papel por sistema», `docs/evolution/11_IDENTIDAD_V2.md`, 2026-12-24).

Hasta el 2026-12-23 esta prueba era `test_tema_papel.py` y comparaba con la columna `papel` del kit v1.1. Luis aprobó el
kit v2 como fuente de verdad el 2026-12-24 (§8.6 y §9.3 del diseño): las mismas comprobaciones comparan ahora con
`docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json`. El kit v2 trae menos colores que el v1.1; varios
nombres de `PALETTE` (que se conservan por compatibilidad) apuntan al mismo token, y la tabla `COPIES` dice cuál.
"""
import inspect
import json
import re
import tomllib
from pathlib import Path

import pytest

from app.utils import design_system as ds
from app.utils.design_system import PALETTE, SYSTEM_OF_PAGE, SYSTEMS

KIT_DIR = Path("docs/marca/Biocore-Kit-de-marca-v2")
KIT_V11_DIR = Path("docs/marca/Biocore-Kit-de-marca-v1.1")
KIT = json.loads((KIT_DIR / "03-Color/biocore-tokens.json").read_text(encoding="utf-8"))
COLOR = {name: value.lower() for name, value in KIT["color"].items()}
TEAL_V11 = ("#0e7490", "#0891b2", "rgba(14,116,144", "rgba(8,145,178")

# Nombre en PALETTE -> token del kit v2. Tinta: texto, trazos de señal y botón principal (§3.2); tinta 2: texto
# secundario y «sin dato»; borde de control: campos y botones; borde: separadores y el anillo; borde suave: separadores,
# retícula y el fondo resaltado.
COPIES = {
    "PRIMARY": "tinta", "ACCENT_ON_DARK": "tinta", "TINTA_TITULO": "tinta", "TEXT": "tinta", "TRAZO": "tinta",
    "TINTA_2": "tinta-2", "NEUTRAL": "tinta-2", "SERIES_2": "tinta-2",
    "PANEL": "fondo", "VIDRIO": "fondo", "BACKGROUND": "fondo", "SECONDARY_BACKGROUND": "fondo", "ON_STATE": "fondo",
    "BORDE": "borde-control", "DIVISOR": "borde", "GRID": "borde-suave", "RESALTE": "borde-suave",
    "STABLE": "estado-estable", "WARNING": "estado-alerta", "CRITICAL": "estado-critico",
}

# Prefijos de los recursos propios de la app (no los trae el kit v2): los íconos dibujados para la app, las flechas de la
# Ruta y la tira de MIT-BIH 100 del kit v1.1, recoloreados de teal a tinta como el resto de los elementos (§8.4).
APP_OWN = ("biocore-icono-app-", "biocore-ruta-", "biocore-tira-", "biocore-trazo-")


@pytest.mark.parametrize("name, token", sorted(COPIES.items()))
def test_cada_color_es_su_token_del_kit(name, token):
    assert getattr(PALETTE, name) == COLOR[token]


def test_el_resalte_y_la_reticula_son_el_borde_suave_sobre_el_panel_blanco():
    # En el v1.1 eran tokens translúcidos compuestos sobre el panel; el kit v2 los da opacos.
    assert COLOR["fondo"] == "#ffffff" == PALETTE.PANEL
    assert PALETTE.RESALTE == PALETTE.GRID == COLOR["borde-suave"]


def test_el_naranja_de_marca_no_es_color_de_la_interfaz():
    # §3.1: el naranja es solo del logo; nunca un color de PALETTE.
    colores = {v for v in vars(PALETTE).values() if isinstance(v, str)}
    assert COLOR["marca-naranja"] not in colores


def test_el_anillo_es_el_borde_del_kit():
    # El kit v2 no trae sombras (§3.2, regla 5); el único anillo interior es un contorno de 1 px con el borde del kit.
    assert ds.RING == f"inset 0 0 0 1px {COLOR['borde']}"


def test_ecg_es_el_papel_de_corazon():
    # §3.2, regla 3: la señal en tinta sobre el papel de su sistema; el rótulo en el texto del sistema.
    corazon = KIT["sistemas"]["corazon"]
    assert PALETTE.ECG_PAPER == corazon["papel"].lower()
    assert PALETTE.ECG_GRID_MAJOR == corazon["cuadricula-5mm"].lower()
    assert PALETTE.ECG_GRID_MINOR == corazon["cuadricula-1mm"].lower()
    assert PALETTE.ECG_TRACE == COLOR["tinta"]
    assert PALETTE.ECG_LABEL == corazon["texto"].lower()


def test_systems_son_los_del_kit():
    assert list(SYSTEMS) == list(KIT["sistemas"]) == ["corazon", "respiracion", "cerebro", "musculo"]
    for key, kit in KIT["sistemas"].items():
        s = SYSTEMS[key]
        assert s.name == kit["nombre"]
        assert (s.strong, s.text, s.grid_major, s.grid_minor, s.paper) == tuple(
            kit[f].lower() for f in ("fuerte", "texto", "cuadricula-5mm", "cuadricula-1mm", "papel"))
        # El texto del sistema y la tinta se leen sobre el blanco y sobre su papel (texto: 4.5:1).
        for fg in (s.text, PALETTE.TEXT, PALETTE.TINTA_2):
            for bg in (PALETTE.BACKGROUND, s.paper):
                assert ds.contrast_ratio(fg, bg) >= 4.5, (key, fg, bg)
    assert {k: s.pages for k, s in SYSTEMS.items()} == {
        "corazon": ("ecg", "hrv"), "respiracion": ("respiratorio",), "cerebro": ("eeg",), "musculo": ("emg",)}
    assert SYSTEM_OF_PAGE == {"ecg": "corazon", "hrv": "corazon", "respiratorio": "respiracion", "eeg": "cerebro",
                              "emg": "musculo"}
    from app.shell.spaces import PAGES

    registered = {url for _space, url, _title in PAGES}
    assert set(SYSTEM_OF_PAGE) <= registered                       # ningún url_path nuevo
    with pytest.raises(Exception):
        SYSTEMS["corazon"].paper = "#000000"                       # frozen


def test_config_toml_declara_el_tema_claro():
    theme = tomllib.loads(Path(".streamlit/config.toml").read_text(encoding="utf-8"))["theme"]
    assert theme["base"] == "light"
    assert theme["linkColor"].lower() == COLOR["tinta"]
    assert theme["borderColor"].lower() == COLOR["borde-control"]


def test_ninguna_grafica_pide_la_plantilla_oscura_de_plotly():
    offenders = [p.as_posix() for p in Path("app").rglob("*.py") if "plotly_dark" in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_el_trazo_no_es_color_de_texto_en_el_css_global():
    """El trazo es la tinta de la señal y los contornos; el texto del CSS global va por sus nombres (TEXT, TINTA_TITULO,
    TINTA_2, ACCENT_ON_DARK). En el v1.1 el trazo daba 3.49:1 y no se podía leer; en el v2 es la tinta, pero los papeles
    siguen separados para que un cambio del trazo no cambie el texto."""
    css = inspect.getsource(ds.inject_global_theme) + inspect.getsource(ds._streamlit_internals_css)
    assert not re.search(r"(?<![-\w])color:\s*\{PALETTE\.TRAZO\}", css)


def test_la_app_solo_pide_recursos_papel_y_todos_existen():
    """Íconos, sellos y tira: la versión `-papel` (el tema claro); ninguna `-monitor` (el oscuro, retirado)."""
    refs = []
    for path in Path("app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "-monitor.svg" not in text, path
        refs += re.findall(r"biocore-[a-z0-9-]+-papel\.svg", text)
    assert refs
    static = {p.name for p in Path("app/static/marca").rglob("*-papel.svg")}
    assert set(refs) - static == set()


def test_los_recursos_copiados_son_los_del_kit_v2():
    kit = {p.name: p for p in KIT_DIR.rglob("*.svg")}
    for p in Path("app/static/marca").rglob("*.svg"):
        text = p.read_text(encoding="utf-8")
        if p.name.startswith(APP_OWN):
            if p.name.endswith("-papel.svg"):
                assert not p.with_name(p.name.replace("-papel.svg", "-monitor.svg")).exists(), p.name
            assert "#22d3ee" not in text.lower() and COLOR["tinta"] in text.lower(), p.name
        else:
            assert p.name in kit, p.name
            assert p.read_bytes() == kit[p.name].read_bytes(), p.name


def test_ninguna_pagina_pide_el_teal_v11():
    """Fase 2 (§6 del diseño): «ninguna página muestra el teal del kit v1.1». Ningún archivo de `app/` lo escribe (ni
    en hexadecimal ni en rgba), el CSS global no lo calcula y ningún recurso que sirve la app es un archivo del v1.1."""
    for path in Path("app").rglob("*"):
        if not path.is_file() or path.suffix in (".png", ".woff2", ".pyc"):
            continue
        text = path.read_text(encoding="utf-8").lower().replace(" ", "")
        assert not [t for t in TEAL_V11 if t in text], path
    captured: list = []
    orig = ds.st.markdown
    ds.st.markdown = lambda body, **_kw: captured.append(body)
    try:
        ds.inject_global_theme()
    finally:
        ds.st.markdown = orig
    css = captured[0].lower().replace(" ", "")
    assert not [t for t in TEAL_V11 if t in css]
    # Un archivo del v1.1 que el kit v2 copió tal cual (el sello «No disponible» no tenía teal) es del kit v2.
    v11 = {p.read_bytes() for p in KIT_V11_DIR.rglob("*.svg")} - {p.read_bytes() for p in KIT_DIR.rglob("*.svg")}
    assert [p.as_posix() for p in Path("app/static").rglob("*.svg") if p.read_bytes() in v11] == []
    for path in Path("app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "logotipo-color-papel" not in text and "isotipo-color-papel" not in text, path


def test_el_css_global_es_claro_y_plano():
    css = inspect.getsource(ds.inject_global_theme) + inspect.getsource(ds._streamlit_internals_css)
    assert "color-scheme: light" in css and "color-scheme: dark" not in css
    assert "radial-gradient" not in css
