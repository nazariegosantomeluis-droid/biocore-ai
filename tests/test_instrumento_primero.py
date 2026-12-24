"""Instrumento primero (2026-12-23, `docs/evolution/10_INSTRUMENTO_PRIMERO.md`): la señal es lo primero de cada
laboratorio y los espacios tienen jerarquía. Estas pruebas fijan las piezas de interfaz; las medidas en pantalla (qué
parte de la primera pantalla ocupa la señal) se anotan en el §9 del diseño, medidas en un navegador."""

from __future__ import annotations

import re

import pytest

from app.utils import design_system as ds


@pytest.fixture
def global_css(monkeypatch):
    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    ds.inject_global_theme()
    return out[0]


def _rule(css: str, selector: str) -> str:
    """El cuerpo de la primera regla cuyo selector contiene `selector`."""
    m = re.search(re.escape(selector) + r"[^{]*\{([^}]*)\}", css)
    return m.group(1) if m else ""


# ── Tarea 1: el marco común ──────────────────────────────────────────────────────────────────────────────────────────


def test_global_css_hides_heading_anchors(global_css):
    assert "display: none" in _rule(global_css, '[data-testid="stHeaderActionElements"]')


def test_global_css_trims_the_empty_band_above_the_content(global_css):
    body = _rule(global_css, '[data-testid="stMainBlockContainer"]')
    m = re.search(r"padding-top:\s*(\d+)px", body)
    assert m, "el contenedor principal debe fijar su padding-top en px"
    assert int(m.group(1)) <= 64           # Streamlit trae 6rem (96 px) bajo una cabecera de 60 px

