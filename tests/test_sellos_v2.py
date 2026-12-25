"""Sellos de procedencia v2 (diseño §8.1 de `docs/evolution/11_IDENTIDAD_V2.md`): la palabra en texto real y la forma
del contorno (continuo, gris, discontinuo, punteado); «sin dato» no lleva sello. Las palabras de procedencia no cambian."""

import inspect
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.supermodules import ui_home
from app.utils import design_system as ds
from domain.physiology.state import PhysiologicalDescriptor, Provenance
from domain.physiology.state.composed import CarryOrigin


def _badge_words():
    return [v for k, v in vars(ds.BADGES).items() if k.isupper() and isinstance(v, str)]


@pytest.fixture(scope="module")
def css():
    captured: list = []
    orig = ds.st.markdown
    ds.st.markdown = lambda body, **_kw: captured.append(body)
    try:
        ds.inject_global_theme()
    finally:
        ds.st.markdown = orig
    return captured[0]


def _rule(css, selector):
    return re.search(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css).group(1)


def test_cada_palabra_de_hoy_tiene_forma():
    words = set(_badge_words()) | set(ui_home.PROVENANCE_SEAL.values())
    assert not words - set(ds.SEAL_FORM)
    assert set(ds.SEAL_FORM.values()) == {"continuo", "gris", "discontinuo", "punteado"}


@pytest.mark.parametrize("word,form", [
    ("Medido", "continuo"), ("Validado por fuente", "continuo"), ("Referencia citada", "continuo"),
    ("Criterio BIOCORE", "continuo"), ("Cálculo directo", "gris"), ("Calculado por modelo", "gris"),
    ("Simulación", "discontinuo"), ("Simulado", "discontinuo"), ("Arrastre temporal", "punteado"),
    ("Registro real: MIT-BIH 100", "continuo"),
])
def test_forma_por_palabra(word, form):
    assert f"class='bc-seal bc-seal--{form}'" in ds.seal_html(word)


def test_sello_es_texto_real():
    for word in ds.SEAL_FORM:
        html = ds.seal_html(word)
        assert html.count(word) == 1, "la palabra se lee una sola vez"
        assert re.sub(r"<[^>]+>", "", html) == word
        assert "<img" not in html and "bc-sr-only" not in html


def test_validado_lleva_su_cita_corta():
    assert "RCP 2017" in ds.seal_html(ds.BADGES.CLINICAL, citation="[RCP2017]")
    assert "DL 1997" in ds.seal_html(ds.BADGES.CLINICAL, citation="el valor recomendado [DL1997] (tema A5)")
    plain = re.sub(r"<[^>]+>", "", ds.seal_html(ds.BADGES.CLINICAL, citation="NEWS2 sin clave"))
    assert plain == ds.BADGES.CLINICAL                                   # sin clave, sin cita
    assert "RCP" not in ds.seal_html(ds.BADGES.SIMULATION, citation="[RCP2017]")     # la cita va en el continuo


def test_la_tarjeta_pone_la_cita_en_el_sello():
    data = ds.resolve_metric_card("QTc", "400 ms", provenance=ds.BADGES.CLINICAL, citation="Bazett [RCP2017]")
    badge = data.detail_parts[0]
    assert "bc-seal--continuo" in badge and "RCP 2017" in badge
    assert ds.BADGES._LABELS[ds.BADGES.CLINICAL] in badge               # el significado sigue a la vista
    assert data.detail_parts[-1] == "Bazett [RCP2017]"                  # la cita completa, sin recortar


def _descriptor(provenance=Provenance.ARRASTRE_TEMPORAL):
    return PhysiologicalDescriptor("heart_rate", 80.0, "bpm", provenance, 0.5, "prueba")


def test_arrastre_conserva_edad_y_origen():
    origin = CarryOrigin("s1", datetime.now(timezone.utc) - timedelta(minutes=3), Provenance.SIMULACION, None)
    html = ui_home.seal_for(_descriptor(), origin)
    assert "bc-seal--punteado" in html
    assert re.sub(r"<[^>]+>", "", html) == "Simulado · hace 3 min"


def test_la_franja_de_la_ruta_usa_el_mismo_sello():
    from app.supermodules.ruta import page

    origin = CarryOrigin("s1", datetime.now(timezone.utc) - timedelta(minutes=3), Provenance.SENSOR_REAL, None)
    html = page._seal(_descriptor(), origin)
    assert "bc-seal--punteado" in html and re.sub(r"<[^>]+>", "", html) == "Medido · hace 3 min"
    composer = page._seal(_descriptor(), None)
    assert "bc-seal--punteado" in composer
    assert re.sub(r"<[^>]+>", "", composer) == "arrastre temporal del compositor"
    assert page._seal(None, None) == ""


def test_sin_dato_no_lleva_sello():
    assert ds.seal_html("Sin dato") == "" and ds.seal_html("No disponible") == ""
    assert ui_home.seal_for(None) == ""
    reading = ui_home.reading_html("FC", None)
    assert "bc-seal" not in reading and "Sin dato" in reading
    systems = ui_home.systems_html(None)
    assert "bc-seal" not in systems and "sin datos hasta que haya un paciente activo." in systems
    for empty in (ui_home.activity_html(None, []), ui_home.alerts_html(None)):
        assert "bc-seal" not in empty and "Sin paciente activo" in empty


def test_formas_en_el_css(css):
    base = _rule(css, ".bc-seal")
    assert "border: 1px solid " + ds.PALETTE.TEXT in base and f"border-radius: {ds.RADIUS.PILDORA}px" in base
    assert ds.type_css("chip") in base and f"color: {ds.PALETTE.TEXT}" in base
    gris = _rule(css, ".bc-seal--gris")
    assert f"border-color: {ds.PALETTE.BORDE}" in gris and f"color: {ds.PALETTE.TINTA_2}" in gris
    assert "border-style: dashed" in _rule(css, ".bc-seal--discontinuo")
    assert "border-style: dotted" in _rule(css, ".bc-seal--punteado")
    assert ".bc-seal img" not in css and "bc-franja-seal" not in css


def test_el_informe_exportado_dibuja_el_sello():
    """El exporte es HTML autónomo: lleva las mismas reglas del sello."""
    from app import reporting

    assert "seal_css()" in inspect.getsource(reporting)


def test_la_app_no_usa_los_svg_de_sellos():
    from pathlib import Path

    assert not Path("app/static/marca/sellos").exists()
    for path in Path("app").rglob("*.py"):
        assert "biocore-sello-" not in path.read_text(encoding="utf-8"), path
