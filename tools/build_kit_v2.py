"""Arma el kit de marca v2 en `docs/marca/Biocore-Kit-de-marca-v2/` (identidad «papel por sistema», 2026-12-24).

Diseño: `docs/evolution/11_IDENTIDAD_V2.md`. Qué hace:

1. escribe `03-Color/biocore-tokens.json` (colores y sistemas del §3.2 y §8.2; espaciado, radios y estilos de texto
   copiados del kit v1.1);
2. baja las fuentes, recorta las de texto y cifras al español y deja cada una con su `OFL.txt`;
3. dibuja los logos en `01-Logos/`, con «BIOCORE» convertido a trazos (Archivo, ancho 75, peso 800);
4. copia los íconos y sellos «papel» del kit v1.1 a `04-Elementos-graficos/` cambiando su teal por la tinta.

El `LEEME.md` del kit se escribe a mano.

Fuentes: Archivo (solo el logotipo) sale de npm (`@fontsource-variable/archivo`). Las tres de la app salen del
repositorio oficial `google/fonts`, en un commit fijo y comprobadas por SHA-256: los paquetes de Fontsource parten cada
familia en «latin» y «latin-ext» y dejan fuera la «μ» de la que sale la «µ» de Atkinson. Ninguna trae «₂» (SpO₂): se
compone con su propio «²», bajado. La SIL OFL 1.1 sin nombre reservado permite ambos cambios.

Uso: `python tools/build_kit_v2.py` (necesita red, `npm`, `fonttools` y `brotli`).
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from subset_fonts import wanted_codepoints  # noqa: E402  (los mismos rangos y textos de la app que Noto Sans)

KIT_V11 = ROOT / "docs/marca/Biocore-Kit-de-marca-v1.1"
KIT = ROOT / "docs/marca/Biocore-Kit-de-marca-v2"

TINTA, NARANJA, BLANCO, TEAL_V11 = "#1C2230", "#E8590C", "#FFFFFF", "#0891b2"

COLOR = {
    "tinta": TINTA,
    "tinta-2": "#555C6B",
    "borde": "#D5D8DE",
    "borde-control": "#868C98",
    "borde-suave": "#E6E8EC",
    "fondo": BLANCO,
    "marca-naranja": NARANJA,
    "estado-estable": "#1F6B4A",
    "estado-alerta": "#9A5B00",
    "estado-critico": "#A3182E",
}
SISTEMAS = {
    clave: dict(zip(("nombre", "fuerte", "texto", "cuadricula-5mm", "cuadricula-1mm", "papel"), valores))
    for clave, valores in {
        "corazon": ("Corazón", "#B3203A", "#8E1A2F", "#D17585", "#F6DADA", "#FFFAFA"),
        "respiracion": ("Respiración", "#1D64A6", "#154C80", "#6394C2", "#DCE9F5", "#F7FAFE"),
        "cerebro": ("Cerebro", "#5B3FAF", "#46308A", "#9683CC", "#E7E0F5", "#FAF8FE"),
        "musculo": ("Músculo", "#23704F", "#1A573D", "#659B84", "#DCEFE5", "#F7FCF9"),
    }.items()
}
TIPOGRAFIA = {
    "titulos": "Schibsted Grotesk",
    "texto": "Atkinson Hyperlegible Next",
    "cifras": "Atkinson Hyperlegible Mono",
}

# ── Fuentes ─────────────────────────────────────────────────────────────────
GOOGLE_FONTS = "https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl"
# carpeta del kit -> (carpeta en google/fonts, SHA-256 del OFL.txt, ((archivo, salida, SHA-256), ...))
DE_LA_APP = {
    "Schibsted-Grotesk": (
        "schibstedgrotesk", "3b4f3063b6ac7c1e403e2c4a5e8ef3a58190ff83ed7b15af66511858699139ce",
        (("SchibstedGrotesk[wght].ttf", "schibsted-grotesk-wght.woff2",
          "6ceeadf6be8e1fd7687011c7fa38ed0edd1abe967a0b73d97caec183552e823d"),),
    ),
    "Atkinson-Hyperlegible-Next": (
        "atkinsonhyperlegiblenext", "aca6a428580965d2297d1b718042dd427c2a9443ece3b0d02d758e161e0c4030",
        (("AtkinsonHyperlegibleNext[wght].ttf", "atkinson-hyperlegible-next-wght.woff2",
          "5a455d1cfa099b601ab70751bb9673e8fe1854dc4500c80e1a220d0d75e31745"),
         ("AtkinsonHyperlegibleNext-Italic[wght].ttf", "atkinson-hyperlegible-next-italic-wght.woff2",
          "ce9cffed32742ad2d9238c561a93220385e5934cdc02b8eb4097a50efa957dc6")),
    ),
    "Atkinson-Hyperlegible-Mono": (
        "atkinsonhyperlegiblemono", "1ebb31cf7393164f20d10c1d48406cddb5314feff8465531cf1e4ba37e9dd740",
        (("AtkinsonHyperlegibleMono[wght].ttf", "atkinson-hyperlegible-mono-wght.woff2",
          "5ce8b1698d1ded7dff2178c1a3ad159470085a58ea239e8b2cb88f4fb4a6f646"),),
    ),
}
ARCHIVO_PAQUETE = "@fontsource-variable/archivo@5.3.1"
ARCHIVO_WOFF2 = "archivo-latin-wdth-normal.woff2"


def _bajar(url: str, sha256: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RuntimeError(f"SHA-256 distinto del esperado: {url}")
    return data


def _escribir(path: Path, texto: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(texto.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def _mapear(font: TTFont, codepoint: int, glifo: str) -> None:
    for tabla in font["cmap"].tables:
        if tabla.isUnicode():
            tabla.cmap[codepoint] = glifo


def _componer_subindice_dos(font: TTFont) -> None:
    """«₂» como componente de «²», bajado hasta quedar bajo la línea base; hereda su ancho en todos los pesos."""
    base = font.getBestCmap()[0x00B2]
    glyf = font["glyf"]
    original = glyf[base]
    original.recalcBounds(glyf)
    bajada = -original.yMin - round(0.3 * (original.yMax - original.yMin))

    componente = GlyphComponent()
    componente.glyphName, componente.x, componente.y, componente.flags = base, 0, bajada, 0x0204  # redondeo, métricas
    nuevo = Glyph()
    nuevo.numberOfContours, nuevo.components = -1, [componente]

    nombre, orden = "uni2082", font.getGlyphOrder()
    hvar = font["HVAR"].table
    if hvar.AdvWidthMap is None:           # sin mapa, el índice de variación es el número de glifo: se escribe el mapa
        hvar.AdvWidthMap = otTables.VarIdxMap()
        hvar.AdvWidthMap.mapping = {g: i for i, g in enumerate(orden)}
    variaciones = font["gvar"].variations
    del_nuevo = [TupleVariation(v.axes, [(0, 0)] + list(v.coordinates[-4:])) for v in variaciones[base]]

    font.setGlyphOrder(orden + [nombre])
    glyf.glyphOrder = font.getGlyphOrder()
    glyf.glyphs[nombre] = nuevo
    nuevo.recalcBounds(glyf)
    font["hmtx"][nombre] = (font["hmtx"][base][0], nuevo.xMin)
    hvar.AdvWidthMap.mapping[nombre] = hvar.AdvWidthMap.mapping[base]
    variaciones[nombre] = del_nuevo
    _mapear(font, 0x2082, nombre)


def _recortar(ttf: bytes, salida: Path, unicodes: list) -> None:
    font = TTFont(io.BytesIO(ttf))
    cmap = font.getBestCmap()
    if 0x00B5 not in cmap:                 # Atkinson trae la «μ» griega y no el signo «µ»: es el mismo dibujo
        _mapear(font, 0x00B5, cmap[0x03BC])
    if 0x2082 not in cmap:
        _componer_subindice_dos(font)
    buffer = io.BytesIO()                  # se guarda y se vuelve a abrir: el subconjunto no lee tablas a medias
    font.save(buffer)
    buffer.seek(0)
    font = TTFont(buffer)

    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.notdef_outline = True
    options.flavor = "woff2"
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    font.flavor = "woff2"
    salida.parent.mkdir(parents=True, exist_ok=True)
    font.save(salida)
    print(f"{salida.name}: {salida.stat().st_size / 1024:.0f} KB")


def fuentes_de_la_app() -> None:
    unicodes = sorted(wanted_codepoints())
    for carpeta, (remota, sha_ofl, archivos) in DE_LA_APP.items():
        destino = KIT / "02-Tipografias" / carpeta
        _escribir(destino / "OFL.txt", _bajar(f"{GOOGLE_FONTS}/{remota}/OFL.txt", sha_ofl).decode("utf-8"))
        for archivo, salida, sha in archivos:
            url = f"{GOOGLE_FONTS}/{remota}/{archivo.replace('[', '%5B').replace(']', '%5D')}"
            _recortar(_bajar(url, sha), destino / salida, unicodes)


def fuente_del_logotipo() -> Path:
    destino = KIT / "02-Tipografias" / "Archivo"
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["npm", "pack", ARCHIVO_PAQUETE, "--silent"], cwd=tmp, check=True, capture_output=True)
        (tgz,) = Path(tmp).glob("*.tgz")
        with tarfile.open(tgz) as paquete:
            _escribir(destino / "OFL.txt", paquete.extractfile("package/LICENSE").read().decode("utf-8"))
            (destino / ARCHIVO_WOFF2).write_bytes(paquete.extractfile(f"package/files/{ARCHIVO_WOFF2}").read())
    return destino / ARCHIVO_WOFF2


# ── Logos ───────────────────────────────────────────────────────────────────
RECT = 'x="1" y="1" width="38" height="22" rx="4"'
TRAZO = 'd="M5 14 H12 L15 6 L18 19 L21 10 H35" fill="none" stroke-width="2"'
ALTO_MAYUSCULAS, LINEA_BASE, INICIO_LETRAS = 16.0, 20.0, 48.0  # en unidades del isotipo (40 × 24)


def _letras(woff2: Path) -> tuple:
    """(contornos de «BIOCORE», ancho total del logo)."""
    font = instancer.instantiateVariableFont(TTFont(woff2), {"wdth": 75, "wght": 800})
    escala = ALTO_MAYUSCULAS / font["OS/2"].sCapHeight
    glifos, cmap = font.getGlyphSet(), font.getBestCmap()
    x, contornos = INICIO_LETRAS, []
    for letra in "BIOCORE":
        glifo = glifos[cmap[ord(letra)]]
        pen = SVGPathPen(glifos, ntos=lambda v: f"{round(v, 2):g}")
        glifo.draw(TransformPen(pen, (escala, 0, 0, -escala, x, LINEA_BASE)))
        contornos.append(f'<path data-letra="{letra}" d="{pen.getCommands()}"/>')
        x += glifo.width * escala
    return "".join(contornos), round(x + 1, 2)


def _isotipo(fondo: str, trazo: str) -> str:
    return f'<rect {RECT} fill="{fondo}"/>\n  <path {TRAZO} stroke="{trazo}"/>'


def _isotipo_mono() -> str:
    """Una sola tinta: el trazo queda calado en el rectángulo (deja ver el fondo)."""
    return (f'<mask id="biocore-calado" maskUnits="userSpaceOnUse" x="0" y="0" width="40" height="24">'
            f'<rect {RECT} fill="#FFFFFF"/><path {TRAZO} stroke="#000000"/></mask>\n'
            f'  <rect {RECT} fill="{TINTA}" mask="url(#biocore-calado)"/>')


def _svg(ancho: float, cuerpo: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho:g} 24" role="img" aria-label="Biocore">\n'
            f'  {cuerpo}\n</svg>\n')


def logos(woff2: Path) -> None:
    letras, ancho = _letras(woff2)
    versiones = {
        "biocore-logo.svg": (_isotipo(TINTA, NARANJA), TINTA),
        "biocore-logo-sobre-tinta.svg": (_isotipo(BLANCO, NARANJA), BLANCO),
        "biocore-logo-mono.svg": (_isotipo_mono(), TINTA),
    }
    for nombre, (isotipo, color) in versiones.items():
        _escribir(KIT / "01-Logos" / nombre, _svg(ancho, f'{isotipo}\n  <g fill="{color}">{letras}</g>'))
    _escribir(KIT / "01-Logos" / "biocore-isotipo.svg", _svg(40, _isotipo(TINTA, NARANJA)))


# ── Tokens y elementos gráficos ─────────────────────────────────────────────
def tokens() -> None:
    v11 = json.loads((KIT_V11 / "03-Color/biocore-tokens.json").read_text(encoding="utf-8"))
    datos = {
        "name": "Biocore", "version": "2.0",
        "color": COLOR, "sistemas": SISTEMAS, "tipografia": TIPOGRAFIA,
        "espaciado": v11["spacing"], "radio": v11["radius"], "estilos": v11["type"]["groups"],
    }
    _escribir(KIT / "03-Color/biocore-tokens.json", json.dumps(datos, ensure_ascii=False, indent=1) + "\n")


def elementos() -> None:
    destino = KIT / "04-Elementos-graficos"
    shutil.rmtree(destino, ignore_errors=True)
    for carpeta in ("Iconos", "Sellos"):
        for origen in sorted((KIT_V11 / "04-Elementos-graficos" / carpeta / "SVG").glob("*-papel.svg")):
            texto = re.sub(TEAL_V11, TINTA, origen.read_text(encoding="utf-8"), flags=re.IGNORECASE)
            _escribir(destino / carpeta / "SVG" / origen.name, texto)


def build() -> None:
    tokens()
    fuentes_de_la_app()
    logos(fuente_del_logotipo())
    elementos()


if __name__ == "__main__":
    build()
