"""Cierre de la Fase 1 de la Foundation Release (2026-12-07): sin emoji en títulos, navegación ni elementos de identidad.

Manual de marca v1.1 y brief (§2): «No utilizar emojis en títulos, navegación ni elementos de identidad». Se recorren
las páginas y se miran los títulos (encabezados de Markdown y el h1 de cada módulo), los rótulos de desplegables y
pestañas, los enlaces entre páginas (texto e ícono) y el estado de la IA en el menú lateral.

Fuera de esta prueba, a propósito:
- `twin_shell/` (el gemelo y sus casos), que es de otra persona del equipo: sus páginas se saltan, pero su h1 pasa por
  `render_module_header`, que ya no dibuja el emoji (se prueba abajo).
- Botones, avisos y texto corrido: no son títulos ni navegación (quedan en el inventario de la auditoría, §12).
"""

from __future__ import annotations

import re

import pytest
from streamlit.testing.v1 import AppTest

from tests.test_fase1_t2_pulido import MAIN, _page_urls, _strip

# Pictogramas (U+1F000-U+1FAFF), símbolos y dingbats (U+2600-U+27BF), el selector de emoji (U+FE0F) y los sueltos que
# se usaban como ícono (⭐ ⏱ ⌛ 〰).
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️⭐⏱⌛〰]")

# Páginas cuyo contenido dibuja `twin_shell/` (de otra persona del equipo).
TWIN_SHELL_PAGES = {"gemelo", "casos-simulador"}


def _headings(at) -> list:
    out = []
    for e in at.markdown:
        text = str(e.value)
        if re.match(r"\s*#{1,6}\s", text) or re.search(r"<h[1-6][\s>]", text):
            out.append(_strip(text))
    for kind in ("title", "header", "subheader"):
        out.extend(_strip(e.value) for e in getattr(at, kind))
    return out


def _nav_labels(at) -> list:
    out = [e.label for e in at.expander] + [e.label for e in at.tabs]
    for link in at.main.get("page_link") + at.sidebar.get("page_link"):
        out += [link.proto.label, link.proto.icon]
    out += [_strip(e.value) for e in at.sidebar.caption]
    return out


@pytest.mark.parametrize("url", [u for u in _page_urls() if u not in TWIN_SHELL_PAGES])
def test_titulos_y_navegacion_sin_emoji(url):
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = url
    at.run()
    assert at.exception == [], at.exception
    offenders = sorted({t for t in _headings(at) + _nav_labels(at) if t and EMOJI.search(t)})
    assert offenders == []


def test_el_h1_del_modulo_no_dibuja_el_emoji_que_le_pasen(monkeypatch):
    from app.utils import design_system as ds

    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    ds.render_module_header("Gemelo digital", icon="🧬", subtitle="El organismo simulado")
    assert out and not any(EMOJI.search(b) for b in out)


def test_el_h1_del_modulo_lleva_el_icono_dibujado_de_la_pagina():
    from app.utils import design_system as ds

    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "ecg"
    at.run()
    header = next(str(e.value) for e in at.markdown if str(e.value).startswith("<div class='bc-module-header'>"))
    assert f"{ds.ICONS_URL}/{ds.NAV_ICONS['ecg']}" in header and "<h1" in header


def test_ninguna_llamada_pasa_un_emoji_como_icono():
    """En el código (sin `twin_shell/`): ni `render_module_header(..., icon=…)` ni `nav.link(..., icon=…)` con emoji."""
    from pathlib import Path

    calls = re.compile(r"(render_module_header|\blink)\((?:[^()]|\([^()]*\))*?icon\s*=\s*[\"']([^\"']*)[\"']", re.S)
    found = []
    for path in Path("app").rglob("*.py"):
        if "twin_shell" in path.parts:
            continue
        for m in calls.finditer(path.read_text(encoding="utf-8")):
            if EMOJI.search(m.group(2)):
                found.append(f"{path}: {m.group(1)} icon={m.group(2)}")
    assert found == []
