"""Kit de marca v2 (identidad «papel por sistema», `docs/evolution/11_IDENTIDAD_V2.md`, 2026-12-24).

Fija lo aprobado: los colores del §3.2 y §8.2, la geometría del logo del §8.3, la letra del §3.4 (recortada y con los
signos del español) y las licencias anotadas. Lo genera `tools/build_kit_v2.py`; estas pruebas leen solo lo que quedó
en el repositorio (sin red).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.utils.design_system import contrast_ratio

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "docs/marca/Biocore-Kit-de-marca-v2"
KIT_V11 = ROOT / "docs/marca/Biocore-Kit-de-marca-v1.1"

COLORES = {
    "tinta": "#1C2230",
    "tinta-2": "#555C6B",
    "borde": "#D5D8DE",
    "borde-control": "#868C98",
    "borde-suave": "#E6E8EC",
    "fondo": "#FFFFFF",
    "marca-naranja": "#E8590C",
    "estado-estable": "#1F6B4A",
    "estado-alerta": "#9A5B00",
    "estado-critico": "#A3182E",
}
CAMPOS = ("nombre", "fuerte", "texto", "cuadricula-5mm", "cuadricula-1mm", "papel")
SISTEMAS = {
    "corazon": ("Corazón", "#B3203A", "#8E1A2F", "#D17585", "#F6DADA", "#FFFAFA"),
    "respiracion": ("Respiración", "#1D64A6", "#154C80", "#6394C2", "#DCE9F5", "#F7FAFE"),
    "cerebro": ("Cerebro", "#5B3FAF", "#46308A", "#9683CC", "#E7E0F5", "#FAF8FE"),
    "musculo": ("Músculo", "#23704F", "#1A573D", "#659B84", "#DCEFE5", "#F7FCF9"),
}
LOGOS = ("biocore-logo.svg", "biocore-logo-sobre-tinta.svg", "biocore-logo-mono.svg", "biocore-isotipo.svg")
TRAZO = "M5 14 H12 L15 6 L18 19 L21 10 H35"
FAMILIAS = {
    "Schibsted Grotesk": "Schibsted-Grotesk",
    "Atkinson Hyperlegible Next": "Atkinson-Hyperlegible-Next",
    "Atkinson Hyperlegible Mono": "Atkinson-Hyperlegible-Mono",
    "Archivo": "Archivo",
}
ESPANOL = "áéíóúÁÉÍÓÚñÑüÜ¿¡«»°µ₂·–—"


def _tokens() -> dict:
    return json.loads((KIT / "03-Color/biocore-tokens.json").read_text(encoding="utf-8"))


def _logo(name: str) -> str:
    return (KIT / "01-Logos" / name).read_text(encoding="utf-8")


def _fuentes_de_la_app() -> list:
    """Los `.woff2` de texto y cifras (Archivo no: solo dibuja el logotipo y la app no la carga)."""
    return sorted(p for p in (KIT / "02-Tipografias").rglob("*.woff2") if p.parent.name != "Archivo")


def test_tokens_v2_son_los_del_diseno():
    tokens = _tokens()
    assert tokens["version"] == "2.0"
    assert tokens["color"] == COLORES
    assert tokens["sistemas"] == {clave: dict(zip(CAMPOS, valores)) for clave, valores in SISTEMAS.items()}
    assert tokens["tipografia"] == {
        "titulos": "Schibsted Grotesk",
        "texto": "Atkinson Hyperlegible Next",
        "cifras": "Atkinson Hyperlegible Mono",
    }
    v11 = json.loads((KIT_V11 / "03-Color/biocore-tokens.json").read_text(encoding="utf-8"))
    assert tokens["espaciado"] == v11["spacing"]
    assert tokens["radio"] == v11["radius"]
    assert tokens["estilos"] == v11["type"]["groups"]


def test_textos_pasan_wcag():
    tokens = _tokens()
    color, sistemas = tokens["color"], tokens["sistemas"]
    comunes = ("tinta", "tinta-2", "estado-estable", "estado-alerta", "estado-critico")
    pares = [(color[nombre], fondo) for nombre in comunes
             for fondo in [color["fondo"]] + [s["papel"] for s in sistemas.values()]]
    pares += [(s["texto"], fondo) for s in sistemas.values() for fondo in (color["fondo"], s["papel"])]
    malos = [(a, b, round(contrast_ratio(a, b), 2)) for a, b in pares if contrast_ratio(a, b) < 4.5]
    assert malos == []


def test_objetos_graficos_pasan_wcag():
    """WCAG 1.4.11 (3:1): el contorno de un control sobre el fondo y la cuadrícula de 5 mm sobre su papel; la tinta se
    lee sobre la cuadrícula (ajuste del diseñador del 2026-12-24, §8.2 del diseño)."""
    color = _tokens()["color"]
    assert contrast_ratio(color["borde-control"], color["fondo"]) >= 3.0
    for clave, s in _tokens()["sistemas"].items():
        assert contrast_ratio(s["cuadricula-5mm"], s["papel"]) >= 3.0, clave
        assert contrast_ratio(color["tinta"], s["cuadricula-5mm"]) >= 3.0, clave


def test_naranja_no_es_color_de_texto():
    naranja = _tokens()["color"]["marca-naranja"]
    assert contrast_ratio(naranja, "#FFFFFF") < 4.5
    con_naranja = [p for p in KIT.rglob("*.svg") if naranja.lower() in p.read_text(encoding="utf-8").lower()]
    assert con_naranja
    assert {p.parent.name for p in con_naranja} == {"01-Logos"}
    for name in LOGOS:
        # el naranja es un trazo, nunca el relleno de las letras
        assert not re.search(rf'fill="{naranja}"', _logo(name), re.IGNORECASE), name


@pytest.mark.parametrize("name", LOGOS)
def test_logo_tiene_la_geometria_del_banco(name):
    svg = _logo(name)
    assert re.search(r'<rect x="1" y="1" width="38" height="22" rx="4"', svg)
    assert f'd="{TRAZO}"' in svg
    assert 'stroke-width="2"' in svg
    if name == "biocore-isotipo.svg":
        assert 'viewBox="0 0 40 24"' in svg


def test_logo_con_los_colores_de_cada_version():
    tinta, naranja, blanco = "#1C2230", "#E8590C", "#FFFFFF"

    def colores(name):
        return set(re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"', _logo(name)))

    for name in ("biocore-logo.svg", "biocore-isotipo.svg"):
        assert colores(name) == {tinta, naranja}
    assert colores("biocore-logo-sobre-tinta.svg") == {blanco, naranja}
    # en monocromo el trazo es un calado (máscara en blanco y negro): a la vista solo hay tinta
    mono = re.sub(r"<mask.*?</mask>", "", _logo("biocore-logo-mono.svg"), flags=re.DOTALL)
    assert set(re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"', mono)) == {tinta}


def test_logotipo_en_trazos():
    for name in LOGOS:
        svg = _logo(name)
        assert "<text" not in svg, name
        assert "font" not in svg.lower(), name
    for name in LOGOS[:3]:
        # las siete letras de «BIOCORE», cada una como contorno
        assert len(re.findall(r'<path data-letra="[A-Z]"', _logo(name))) == 7, name


def test_fuentes_cubren_el_espanol():
    pytest.importorskip("brotli")
    from fontTools.ttLib import TTFont

    fuentes = _fuentes_de_la_app()
    assert {p.parent.name for p in fuentes} == set(FAMILIAS.values()) - {"Archivo"}
    for path in fuentes:
        font = TTFont(path)
        assert [c for c in ESPANOL if ord(c) not in font.getBestCmap()] == [], path.name
        assert "wght" in {a.axisTag for a in font["fvar"].axes}, path.name
        assert path.stat().st_size < 150 * 1024, path.name


def test_el_subindice_dos_esta_dibujado_abajo():
    """Ninguna de las tres fuentes trae «₂» (SpO₂): el generador lo compone con su «²», bajado."""
    pytest.importorskip("brotli")
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    fuentes = _fuentes_de_la_app()
    assert fuentes
    for path in fuentes:
        font = TTFont(path)
        cmap = font.getBestCmap()
        for peso in (400, 700):
            glifos = font.getGlyphSet(location={"wght": peso})
            cajas = {}
            for c in "²₂":
                glifo = glifos[cmap[ord(c)]]
                pen = BoundsPen(glifos)
                glifo.draw(pen)
                cajas[c] = (pen.bounds, glifo.width)
            (sup, ancho_sup), (sub, ancho_sub) = cajas["²"], cajas["₂"]
            assert sub[1] < 0 < sub[3] < sup[3], path.name
            assert (sub[0], sub[2], ancho_sub) == (sup[0], sup[2], ancho_sup), path.name


def test_el_leeme_dice_los_signos_que_faltan():
    """La tabla de huecos del LEEME coincide con el cmap de cada fuente (sobre los signos que nombra y el griego)."""
    pytest.importorskip("brotli")
    from fontTools.ttLib import TTFont

    leeme = (KIT / "LEEME.md").read_text(encoding="utf-8")
    filas = dict(re.findall(r"^\| (Schibsted|Atkinson|Noto)[^|]*\| `([^`]+)` \|$", leeme, re.MULTILINE))
    assert set(filas) == {"Schibsted", "Atkinson", "Noto"}
    universo = set("".join(filas.values())) | set("αβγδθλμπρστφχω")
    noto = list((ROOT / "app/static/marca/fuentes").glob("noto-sans-*.woff2"))
    fuentes = _fuentes_de_la_app() + noto
    assert noto
    for path in fuentes:
        cmap = TTFont(path).getBestCmap()
        fila = next(nombre for nombre in filas if path.name.startswith(nombre.lower()))
        assert {c for c in universo if ord(c) not in cmap} == set(filas[fila]), path.name


def test_elementos_sin_el_teal_v11():
    svgs = list((KIT / "04-Elementos-graficos").rglob("*.svg"))
    esperados = {p.name for carpeta in ("Iconos", "Sellos")
                 for p in (KIT_V11 / "04-Elementos-graficos" / carpeta / "SVG").glob("*-papel.svg")}
    assert {p.name for p in svgs} == esperados
    assert [p.name for p in svgs if "#0891b2" in p.read_text(encoding="utf-8").lower()] == []


def test_licencias_anotadas():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    seccion = notices[notices.index("### Kit de marca Biocore v2"):]
    for familia, carpeta in FAMILIAS.items():
        assert familia in seccion, familia
        ofl = (KIT / "02-Tipografias" / carpeta / "OFL.txt").read_text(encoding="utf-8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in ofl, familia


def test_el_kit_usa_finales_de_linea_lf():
    textos = [p for p in KIT.rglob("*") if p.suffix in (".svg", ".json", ".md", ".txt")]
    assert textos
    assert [p.name for p in textos if b"\r" in p.read_bytes()] == []
