"""Las fuentes que sirve la app, recortadas a lo que la app muestra (optimización, 2026-11-18; kit v2, 2026-12-24).

- La app sirve los subconjuntos (`tools/subset_fonts.py`), no las fuentes completas: las tres familias del kit v2 (§3.4
  del diseño) y la Noto Sans del kit v1.1 como respaldo (griego, superíndices y subíndices).
- Ningún carácter que aparece en los textos de la app y que la fuente del kit tenía falta en el subconjunto. Si esta
  prueba falla tras agregar un texto, vuelve a correr `python tools/subset_fonts.py`.
- El eje de peso sigue variable, con el rango de la fuente del kit: los títulos y las cifras usan varios pesos.
- Cada pila de letra (`FONT_TITLE`, `FONT_TEXT`, `FONT_NUMBERS`) cubre, con sus respaldos, todo lo que cubre alguna de
  las fuentes servidas; lo que no trae ninguna (↩↻∈∛, emoji) se ve con la letra del sistema.
"""

from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path

import pytest

from app.utils import design_system as ds

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("brotli")                      # leer WOFF2 con fontTools necesita brotli (requirements-dev.txt)
from fontTools.ttLib import TTFont  # noqa: E402

SPANISH = "áéíóúÁÉÍÓÚñÑüÜ¿¡«»°µ₂·–—"


def _tool():
    spec = importlib.util.spec_from_file_location("subset_fonts", ROOT / "tools/subset_fonts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _faces() -> list:
    return tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))["theme"]["fontFaces"]


def _family_cmaps() -> dict:
    cmaps: dict = {}
    for face in _faces():
        cmaps.setdefault(face["family"], set()).update(TTFont(ROOT / face["url"]).getBestCmap())
    return cmaps


def test_the_app_serves_the_subsets_and_they_are_light():
    tool = _tool()
    served = {f["url"] for f in _faces()}
    assert served == {f"app/static/marca/fuentes/{name}" for name in tool.FONTS.values()}
    for url in served:
        assert (ROOT / url).stat().st_size < 250 * 1024, url
    # Figtree (títulos del kit v1.1) ya no la usa la app.
    assert not list((ROOT / "app/static/marca/fuentes").glob("figtree*"))


def test_each_served_font_carries_its_license():
    names = {p.name for p in (ROOT / "app/static/marca/fuentes").glob("OFL-*.txt")}
    assert names == {"OFL-NotoSans.txt", "OFL-SchibstedGrotesk.txt", "OFL-AtkinsonHyperlegibleNext.txt",
                     "OFL-AtkinsonHyperlegibleMono.txt"}


def test_no_character_the_app_shows_is_lost():
    tool = _tool()
    chars = tool.app_characters()
    for source, target in tool.FONTS.items():
        kit = set(TTFont(source).getBestCmap())
        served = set(TTFont(tool.OUT / target).getBestCmap())
        lost = sorted(chr(cp) for cp in ({ord(c) for c in chars} & kit) - served)
        assert lost == [], (target, lost)


def test_the_weight_axis_stays_variable():
    tool = _tool()
    for source, target in tool.FONTS.items():
        kit = {a.axisTag: (a.minValue, a.maxValue) for a in TTFont(source)["fvar"].axes}
        axes = {a.axisTag: (a.minValue, a.maxValue) for a in TTFont(tool.OUT / target)["fvar"].axes}
        assert axes == {"wght": kit["wght"]}, (target, axes)


def test_each_font_face_declares_the_weights_its_file_has():
    for face in _faces():
        (wght,) = [a for a in TTFont(ROOT / face["url"])["fvar"].axes if a.axisTag == "wght"]
        assert face["weight"] == f"{wght.minValue:g} {wght.maxValue:g}", face["url"]


@pytest.mark.parametrize("stack", ["FONT_TITLE", "FONT_TEXT", "FONT_NUMBERS"])
def test_each_stack_covers_what_the_served_fonts_cover(stack):
    names = [n.strip().strip('"') for n in getattr(ds, stack).split(",")]
    cmaps = _family_cmaps()
    loaded = [n for n in names if n in cmaps]
    assert loaded == names[:-2] and names[-2:] == ["system-ui", "sans-serif"]   # toda familia nombrada se sirve
    chars = {c for c in _tool().app_characters() if not c.isspace()}
    covered = set().union(*(cmaps[n] for n in loaded))
    anywhere = set().union(*cmaps.values())
    assert {c for c in chars if ord(c) not in covered} == {c for c in chars if ord(c) not in anywhere}
    assert {c for c in SPANISH + "θδχ" + "↑→↓↔" if ord(c) not in covered} == set()
