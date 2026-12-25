"""Recorta las fuentes que sirve la app a lo que la app muestra (optimización, 2026-11-18; kit v2, 2026-12-24).

Desde la identidad v2 la app sirve las tres familias del kit v2 (Schibsted Grotesk en títulos, Atkinson Hyperlegible
Next en el texto y Atkinson Hyperlegible Mono en las cifras; §3.4 de docs/evolution/11_IDENTIDAD_V2.md) y, de respaldo,
la Noto Sans del kit v1.1 (griego, superíndices y subíndices, que las tres no traen completos). Esta herramienta:

1. fija el ancho de la Noto Sans en 100 (normal; ninguna página lo cambia) y conserva en todas el eje de peso (`wght`),
   que sí se usa;
2. conserva los rangos latinos, el griego (bandas del EEG) y los signos de puntuación, flechas y símbolos matemáticos,
   MÁS todo carácter que aparezca en los textos de la app (`TEXT_DIRS`), para no perder ninguno (lo que la fuente del
   kit no trae no se inventa: se ve con la siguiente letra de la pila);
3. guarda el resultado en WOFF2 en `app/static/marca/fuentes/`, que es lo que sirve Streamlit.

Los originales de los kits no se tocan. Las fuentes del kit v2 ya vienen recortadas por `tools/build_kit_v2.py` (con
«₂» compuesto y, en las Atkinson, «µ»); aquí se vuelven a recortar a los textos de hoy. Las cuatro licencias (SIL OFL
1.1, sin nombre reservado) permiten el subconjunto. `tests/test_fuentes_subconjunto.py` falla si un texto nuevo usa un
carácter que el kit tiene y el subconjunto no: en ese caso, vuelve a correr `python tools/subset_fonts.py`. Necesita
`fonttools` y `brotli`.
"""

from __future__ import annotations

import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT_V2 = ROOT / "docs/marca/Biocore-Kit-de-marca-v2/02-Tipografias"
KIT_V11_NOTO = ROOT / "docs/marca/Biocore-Kit-de-marca-v1.1/02-Tipografias/Noto-Sans/Web-WOFF2"
OUT = ROOT / "app/static/marca/fuentes"
# Fuente del kit -> archivo que sirve la app (`[[theme.fontFaces]]` de .streamlit/config.toml).
FONTS = {
    KIT_V2 / "Schibsted-Grotesk/schibsted-grotesk-wght.woff2": "schibsted-grotesk-wght.woff2",
    KIT_V2 / "Atkinson-Hyperlegible-Next/atkinson-hyperlegible-next-wght.woff2": "atkinson-hyperlegible-next-wght.woff2",
    KIT_V2 / "Atkinson-Hyperlegible-Next/atkinson-hyperlegible-next-italic-wght.woff2":
        "atkinson-hyperlegible-next-italic-wght.woff2",
    KIT_V2 / "Atkinson-Hyperlegible-Mono/atkinson-hyperlegible-mono-wght.woff2": "atkinson-hyperlegible-mono-wght.woff2",
    KIT_V11_NOTO / "NotoSans[wdth,wght].woff2": "noto-sans-latin-wght.woff2",
    KIT_V11_NOTO / "NotoSans-Italic[wdth,wght].woff2": "noto-sans-italic-latin-wght.woff2",
}
# Licencia de cada familia, copiada junto a sus archivos.
LICENSES = {
    KIT_V2 / "Schibsted-Grotesk/OFL.txt": "OFL-SchibstedGrotesk.txt",
    KIT_V2 / "Atkinson-Hyperlegible-Next/OFL.txt": "OFL-AtkinsonHyperlegibleNext.txt",
    KIT_V2 / "Atkinson-Hyperlegible-Mono/OFL.txt": "OFL-AtkinsonHyperlegibleMono.txt",
}
# Carpetas cuyos textos llegan a la pantalla (interfaz, contenido firmado, textos legales, rótulos de las señales).
TEXT_DIRS = ("app", "educational", "clinical", "src", "domain", "docs/contenido", "docs/legal")
TEXT_SUFFIXES = (".py", ".md", ".json", ".toml")
RANGES = (
    (0x0020, 0x024F),   # latín básico, latín-1 (acentos, «», ¿¡, °, ±, ×, µ, ²) y latín extendido A y B
    (0x0300, 0x036F),   # diacríticos combinables
    (0x0370, 0x03FF),   # griego (α, β, θ, δ, µ...)
    (0x2000, 0x206F),   # puntuación general (— – … · ‘’ “” •)
    (0x2070, 0x209F),   # superíndices y subíndices (SpO₂)
    (0x20A0, 0x20CF),   # monedas
    (0x2100, 0x214F),   # símbolos de letra (℃, №, Ω)
    (0x2190, 0x21FF),   # flechas (→ ← ↑ ↓ ↻ ⇒)
    (0x2200, 0x22FF),   # operadores matemáticos (≈ ≤ ≥ ≠ − √)
    (0x25A0, 0x25FF),   # figuras geométricas
    (0x2700, 0x27BF),   # dingbats (✓)
    (0xFB00, 0xFB06),   # ligaduras latinas
)


def app_characters() -> set:
    """Todo carácter no ASCII que aparece en los textos de la app."""
    chars = set()
    for folder in TEXT_DIRS:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in TEXT_SUFFIXES and path.is_file():
                chars.update(c for c in path.read_text(encoding="utf-8", errors="ignore") if ord(c) > 0x7E)
    return chars


def wanted_codepoints() -> set:
    codepoints = {cp for lo, hi in RANGES for cp in range(lo, hi + 1)}
    return codepoints | {ord(c) for c in app_characters()}


def build() -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    unicodes = sorted(wanted_codepoints())
    for source, target in FONTS.items():
        font = TTFont(source)
        if any(axis.axisTag == "wdth" for axis in font["fvar"].axes):
            font = instancer.instantiateVariableFont(font, {"wdth": 100})   # ancho fijo; el peso sigue variable
        buffer = io.BytesIO()                     # se guarda y se vuelve a abrir: el subconjunto no lee tablas a medias
        font.flavor = None
        font.save(buffer)
        buffer.seek(0)
        font = TTFont(buffer)
        options = subset.Options()
        options.layout_features = ["*"]           # cifras tabulares, ligaduras, kerning: todo lo que traía
        options.name_IDs = ["*"]
        options.name_languages = ["*"]
        options.notdef_outline = True
        options.flavor = "woff2"
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=unicodes)
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(OUT / target)
        print(f"{target}: {(OUT / target).stat().st_size / 1024:.0f} KB (antes {source.stat().st_size / 1024:.0f} KB)")
    for source, target in LICENSES.items():
        (OUT / target).write_bytes(source.read_bytes())


if __name__ == "__main__":
    build()
