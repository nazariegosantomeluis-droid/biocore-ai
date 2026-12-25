"""Cierre de la Fase 1 de la Foundation Release (2026-12-07): los tokens de espaciado, radios, tipografía y sombra de
`app/utils/design_system.py` son los del kit de marca, y los componentes compartidos y el CSS global solo usan esos
valores.

Hasta el 2026-12-23 la prueba era `test_tokens_marca_v11.py` y comparaba con el kit v1.1. Desde el 2026-12-24 compara con
el kit v2 (`docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json`, aprobado por Luis como fuente de verdad;
§8.6 del diseño): mismas comprobaciones, nueva fuente. El kit v2 conserva el espaciado, los radios y la escala del v1.1
y cambia las familias (§3.4).

Si el kit cambia, esta prueba falla y hay que copiar el valor nuevo a `design_system.py` (la app no lee el JSON).
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest

from app.utils import design_system as ds

ROOT = Path(__file__).resolve().parents[1]
KIT = json.loads((ROOT / "docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json").read_text("utf-8"))
# Respaldo de toda pila (decisión del 2026-12-24): Noto Sans recortada (griego, superíndices y subíndices), Schibsted
# Grotesk (la única con ↑→↓↔) y la letra del sistema.
FALLBACK = ["Noto Sans", "Schibsted Grotesk", "system-ui", "sans-serif"]


def _px(value: str) -> int:
    return int(value.removesuffix("px"))


def _kit_styles() -> dict:
    return {s["name"]: (g["family"], s) for g in KIT["estilos"] for s in g["styles"]}


def _stack(css: str) -> list:
    return [name.strip().strip('"') for name in css.split(",")]


# ── Los tokens son los del kit ────────────────────────────────────────────────────────────────────────────────────


def test_escala_de_espaciado_es_la_del_kit():
    kit = {t["name"]: _px(t["value"]) for t in KIT["espaciado"]["tokens"]}
    assert ds.SPACE.KIT == kit
    assert sorted(ds.SPACE.values()) == sorted(kit.values())


def test_radios_son_los_del_kit():
    kit = {t["name"]: _px(t["value"]) for t in KIT["radio"]["tokens"]}
    assert ds.RADIUS.KIT == kit
    assert ds.RADIUS.CONTROL == kit["radio-10"] and ds.RADIUS.PILDORA == kit["radio-pildora"]


def test_familias_tipograficas_son_las_del_kit():
    families = KIT["tipografia"]
    assert _stack(ds.FONT_TITLE) == [families["titulos"]] + [f for f in FALLBACK if f != families["titulos"]]
    assert _stack(ds.FONT_TEXT) == [families["texto"]] + FALLBACK
    assert _stack(ds.FONT_NUMBERS) == [families["cifras"]] + FALLBACK


@pytest.mark.parametrize("name", [s["name"] for g in KIT["estilos"] for s in g["styles"]])
def test_cada_estilo_tipografico_es_el_del_kit(name):
    family, kit = _kit_styles()[name]
    mine = ds.TYPE[name]
    assert mine.size_px == _px(kit["fontSize"])
    assert mine.line_height == kit["lineHeight"]
    assert mine.weight == kit["fontWeight"]
    assert mine.letter_spacing == kit.get("letterSpacing")
    assert mine.family == family


def test_el_anillo_es_la_unica_sombra_del_kit():
    # El kit v2 no trae sombras (§3.2, regla 5: «Sin sombras proyectadas»); queda el anillo interior de 1 px, con el
    # color `borde` del kit (antes, el token `anillo-trazo` del v1.1).
    assert ds.RING == f"inset 0 0 0 1px {KIT['color']['borde'].lower()}"
    assert ds.RING.startswith("inset ") and "rgba" not in ds.RING


def test_largo_de_linea_del_cuerpo_es_el_del_manual():
    # «cuerpo: texto corrido … (máx. 72 caracteres por línea)».
    assert "72 caracteres" in _kit_styles()["cuerpo"][1]["usage"]
    assert ds.MEASURE_CH == 72


def test_el_radio_base_de_streamlit_es_el_de_botones_y_campos():
    # radio-10: «Botones y campos (baseRadius de Streamlit, 0.625rem)».
    theme = tomllib.loads((ROOT / ".streamlit/config.toml").read_text("utf-8"))["theme"]
    assert theme["baseRadius"] == f"{ds.RADIUS.CONTROL / 16:g}rem" == "0.625rem"


def test_type_css_escribe_el_estilo_completo():
    css = ds.type_css("h1")
    assert "font-size:36px" in css and "line-height:1.15" in css and "font-weight:700" in css
    assert "letter-spacing:-0.01em" in css and ds.FONT_TITLE in css
    assert ds.FONT_TEXT in ds.type_css("cuerpo") and "letter-spacing" not in ds.type_css("cuerpo")
    # §3.4: las cifras (la lectura grande de una tarjeta) en Atkinson Hyperlegible Mono, con cifras tabulares.
    assert ds.FONT_NUMBERS in ds.type_css("lectura") and "tabular-nums" in ds.type_css("lectura")


# ── Los componentes solo usan tokens ──────────────────────────────────────────────────────────────────────────────

_SIZES = {s.size_px for s in ds.TYPE.values()} if hasattr(ds, "TYPE") else set()


def _assert_only_tokens(markup: str) -> None:
    for m in re.finditer(r"border-radius:\s*(\d+)px", markup):
        assert int(m.group(1)) in ds.RADIUS.values(), f"radio fuera del kit: {m.group(0)}"
    for m in re.finditer(r"(?:padding|margin|gap)[\w-]*:\s*([^;'\"]+)", markup):
        for n in re.findall(r"(-?\d+)px", m.group(1)):
            assert abs(int(n)) in set(ds.SPACE.values()) | {0}, f"espacio fuera del kit: {m.group(0)}"
    for m in re.finditer(r"font-size:\s*([\d.]+)(px|rem|em)", markup):
        assert m.group(2) == "px" and int(float(m.group(1))) in _SIZES, f"tamaño fuera del kit: {m.group(0)}"
    assert "box-shadow" not in markup or ds.RING in markup
    for m in re.finditer(r"rgba\((\d+),\s*(\d+),\s*(\d+)", markup):
        hexa = "#%02x%02x%02x" % tuple(int(x) for x in m.groups())
        assert hexa in _palette_values(), f"rgba que no sale de PALETTE: {m.group(0)}"


def _palette_values() -> set:
    return {v.lower() for k, v in vars(ds.PALETTE).items() if isinstance(v, str) and v.startswith("#")}


@pytest.fixture
def captured(monkeypatch):
    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    return out


def test_encabezado_de_modulo_usa_h1_del_kit(captured):
    ds.render_module_header("Electrocardiograma", subtitle="Intervalos medidos sobre el latido")
    h1, sub = captured[0], captured[1]
    assert "<h1" in h1 and ds.type_css("h1") in h1
    assert ds.type_css("cuerpo") in sub and ds.PALETTE.TINTA_2 in sub
    for markup in captured:
        _assert_only_tokens(markup)


def test_encabezado_de_seccion_usa_h2_del_kit(captured):
    ds.render_section_header("Intervalos")
    assert "<h2" in captured[0] and ds.type_css("h2") in captured[0]
    _assert_only_tokens(captured[0])


def test_sello_de_procedencia_usa_chip_y_pildora():
    markup = ds.badge_html(ds.BADGES.CLINICAL)
    css = ds.seal_css()         # sellos v2: la forma vive en las reglas CSS, no en un `style=`
    assert "class='bc-seal bc-seal--continuo'" in markup
    assert ds.type_css("chip") in css and f"border-radius: {ds.RADIUS.PILDORA}px" in css
    _assert_only_tokens(markup)
    _assert_only_tokens(css)


@pytest.mark.parametrize("draw", [
    lambda: ds.render_empty_state("Aún no hay datos", "guarda un estado"),
    lambda: ds.render_no_data("la FC", "el UPS no la tiene"),
    lambda: ds.render_error_state("No se pudo leer el archivo"),
    lambda: ds.render_validation_marker("VALIDATED", "Firmado"),
    lambda: ds.render_metric_card("FC", "72 lpm", provenance=ds.BADGES.MEASURED),
    lambda: ds.render_metric_card("FC", None, unavailable_reason="sin señal"),
])
def test_componentes_compartidos_solo_usan_tokens(captured, monkeypatch, draw):
    monkeypatch.setattr("app.utils.navigation.link", lambda *a, **k: None)
    draw()
    assert captured
    for markup in captured:
        _assert_only_tokens(markup)


def test_error_sin_emoji():
    import unicodedata

    def has_emoji(text):
        return any(unicodedata.category(c) == "So" and ord(c) > 0x2700 for c in text) or "️" in text

    out: list = []
    orig = ds.st.markdown
    ds.st.markdown = lambda body, **_kw: out.append(body)
    try:
        ds.render_error_state("No se pudo leer el archivo")
    finally:
        ds.st.markdown = orig
    assert not has_emoji(out[0])


# ── El CSS global solo usa tokens ─────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def global_css(captured):
    ds.inject_global_theme()
    return captured[0]


def test_css_global_sin_sombras_proyectadas(global_css):
    for m in re.finditer(r"box-shadow:\s*([^;}]+)", global_css):
        assert m.group(1).strip().rstrip("!important").strip() in (ds.RING, "none"), m.group(0)


def test_css_global_sin_colores_fuera_de_palette(global_css):
    # Identidad v2 (tarea 4, 2026-12-24): el cuadrito de cada sistema en el menú es su color fuerte, de `SYSTEMS` (la
    # otra tabla de color de design_system.py, comparada con el kit v2 en `tests/test_tema_v2.py`), y va con su nombre.
    systems = {s.strong.lower() for s in ds.SYSTEMS.values()}
    for m in re.finditer(r"#[0-9a-fA-F]{6}\b", global_css):
        assert m.group(0).lower() in _palette_values() | systems, m.group(0)
    for system in ds.SYSTEMS.values():           # y solo en el menú, junto al rótulo del sistema
        for m in re.finditer(re.escape(system.strong), global_css):
            rule = global_css[global_css.rfind("}", 0, m.start()) + 1:m.start()]
            assert ".st-key-bc_menu a[href$=" in rule and "::after" in rule, rule
    for m in re.finditer(r"rgba\((\d+),\s*(\d+),\s*(\d+)", global_css):
        hexa = "#%02x%02x%02x" % tuple(int(x) for x in m.groups())
        assert hexa in _palette_values(), m.group(0)


def test_css_global_sin_mayusculas_forzadas(global_css):
    # Manual (v1.1 y v2): estilo oración; ningún rótulo en mayúsculas sostenidas.
    assert "uppercase" not in global_css


def test_css_global_radios_y_tamanos_del_kit(global_css):
    for m in re.finditer(r"border-radius:\s*(\d+)px", global_css):
        assert int(m.group(1)) in ds.RADIUS.values(), m.group(0)
    for m in re.finditer(r"font-size:\s*([\d.]+)(px|rem|em)", global_css):
        assert m.group(2) == "px" and int(float(m.group(1))) in _SIZES, m.group(0)


def test_css_global_titulos_de_la_pagina_con_la_escala_del_kit(global_css):
    for level in ("h1", "h2", "h3", "h4", "h5", "h6"):
        assert f".st-key-{ds.CONTENT_KEY} {level} {{ {ds.type_css(level)} }}" in global_css
    # El texto corrido: el interlineado de `cuerpo` (el tamaño, 16 px, ya es el de Streamlit; ver el comentario del CSS).
    body = ds.TYPE["cuerpo"]
    assert f".st-key-{ds.CONTENT_KEY} p, .st-key-{ds.CONTENT_KEY} li {{ line-height: {body.line_height:g}; }}" in global_css
    assert body.size_px == 16
