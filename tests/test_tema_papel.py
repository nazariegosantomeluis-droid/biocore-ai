"""Tema Papel en toda la app (decisión de Luis, 2026-12-09: «Solo Papel, en toda la app»).

`PALETTE` copia la columna `papel` de `docs/marca/Biocore-Kit-de-marca-v1.1/03-Color/biocore-tokens.json`; los dos
valores que no son un token suelto (`RESALTE` y `GRID`) son un token translúcido del kit ya compuesto sobre el panel
blanco, y la prueba hace esa cuenta. `.streamlit/config.toml` declara el tema claro y las gráficas no piden la plantilla
oscura de Plotly.
"""
import json
import re
import tomllib
from pathlib import Path

import pytest

from app.utils import design_system as ds
from app.utils.design_system import PALETTE

KIT = json.loads(Path("docs/marca/Biocore-Kit-de-marca-v1.1/03-Color/biocore-tokens.json").read_text(encoding="utf-8"))
PAPEL = {t["name"]: t["value"]["papel"] for t in KIT["color"]["tokens"]}

# Nombre en PALETTE -> token del kit (columna papel).
COPIES = {
    "PRIMARY": "nucleo", "ACCENT_ON_DARK": "enlace", "TINTA_TITULO": "tinta-titulo", "TINTA_2": "tinta-2",
    "PANEL": "fondo-panel", "VIDRIO": "fondo-vidrio", "BACKGROUND": "fondo-pagina",
    "SECONDARY_BACKGROUND": "fondo-consola", "TEXT": "tinta-1", "TRAZO": "trazo", "BORDE": "borde",
    "STABLE": "estado-estable", "WARNING": "estado-alerta", "CRITICAL": "estado-critico", "NEUTRAL": "tinta-3",
    "ON_STATE": "nucleo-sobre",
}


def _over_white(rgba_value: str) -> str:
    r, g, b, a = (float(x) for x in re.findall(r"[\d.]+", rgba_value))
    mix = [round(255 - a * (255 - c)) for c in (r, g, b)]
    return "#" + "".join(f"{c:02x}" for c in mix)


@pytest.mark.parametrize("name, token", sorted(COPIES.items()))
def test_cada_color_es_el_token_papel_del_kit(name, token):
    assert getattr(PALETTE, name).lower() == PAPEL[token].lower()


def test_el_resalte_y_la_reticula_son_tokens_del_kit_compuestos_sobre_el_panel():
    assert PAPEL["fondo-panel"] == "#ffffff"
    assert PALETTE.RESALTE == _over_white(PAPEL["trazo-resalte"])
    assert PALETTE.GRID == _over_white(PAPEL["borde-suave"])


def test_el_anillo_es_el_del_tema_papel():
    kit = KIT["shadow"]["tokens"][0]["value"]["papel"]
    nums = lambda v: [float(x) for x in re.findall(r"[\d.]+", v)]
    assert ds.RING.split("rgba")[0] == kit.split("rgba")[0] and nums(ds.RING) == nums(kit)


def test_config_toml_declara_el_tema_claro():
    theme = tomllib.loads(Path(".streamlit/config.toml").read_text(encoding="utf-8"))["theme"]
    assert theme["base"] == "light"
    assert theme["linkColor"].lower() == PAPEL["enlace"]
    assert theme["borderColor"].lower() == PAPEL["borde"]


def test_ninguna_grafica_pide_la_plantilla_oscura_de_plotly():
    offenders = [p.as_posix() for p in Path("app").rglob("*.py") if "plotly_dark" in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_el_trazo_no_es_color_de_texto_en_el_css_global():
    """En Papel el trazo (#0891b2) da 3.49:1 sobre el fondo: sirve para la señal y los contornos, no para leer. El texto
    de marca va en `enlace` (ACCENT_ON_DARK, 5.08:1), como dice el kit («trazo-suave … texto e íconos de marca»)."""
    import inspect

    css = inspect.getsource(ds.inject_global_theme)
    assert not re.search(r"(?<![-\w])color:\s*\{PALETTE\.TRAZO\}", css)


def test_la_app_solo_pide_recursos_papel_del_kit_y_todos_existen():
    """Logotipo, isotipo, sellos de procedencia, tira e íconos: la versión `-papel` del kit. Los íconos propios de la app
    (`biocore-icono-app-*`) se pasan a Papel con la misma regla que siguen los del kit: el trazo #22d3ee pasa a #0891b2."""
    refs = []
    for path in Path("app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "-monitor.svg" not in text, path
        refs += re.findall(r"biocore-[a-z0-9-]+-papel\.svg", text)
    assert refs
    static = {p.name for p in Path("app/static/marca").rglob("*-papel.svg")}
    assert set(refs) - static == set()


def test_los_recursos_papel_copiados_son_los_del_kit():
    kit = {p.name: p for p in Path("docs/marca/Biocore-Kit-de-marca-v1.1").rglob("*-papel.svg")}
    for p in Path("app/static/marca").rglob("*-papel.svg"):
        if p.name.startswith("biocore-icono-app-"):
            mon = p.with_name(p.name.replace("-papel.svg", "-monitor.svg"))
            assert not mon.exists()
            assert "#22d3ee" not in p.read_text(encoding="utf-8") and "#0891b2" in p.read_text(encoding="utf-8")
        else:
            assert p.name in kit, p.name
            assert p.read_bytes() == kit[p.name].read_bytes(), p.name


def test_el_css_global_es_claro_y_plano():
    import inspect

    css = inspect.getsource(ds.inject_global_theme)
    assert "color-scheme: light" in css and "color-scheme: dark" not in css
    assert "radial-gradient" not in css
