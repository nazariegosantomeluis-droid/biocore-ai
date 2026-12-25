"""Identidad v2, tarea 6: CSS frágil acotado. La guía de Streamlit pide no apuntar a `data-testid`: son nombres internos
que cambian entre versiones. Los que quedan viven todos en `design_system._streamlit_internals_css()`, para revisarlos
juntos al subir de versión, y su número no crece.

Cómo se midió el tope (`BASE_COUNT`): apariciones de `[data-testid=…]` (comillas simples o dobles) en el CSS que
`inject_global_theme()` escribe de verdad, sin comentarios, en el commit dba3741 (Streamlit 1.69): 99 apariciones de 35
nombres distintos. Cuenta apariciones, así que un selector repetido por `_seg` (tres contenedores) cuenta tres veces."""
from __future__ import annotations

import ast
import re
from pathlib import Path

from app.utils import design_system as ds

BASE_COUNT = 99
_TESTID = re.compile(r"\[data-testid[~|^$*]?=")


def _sin_comentarios(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _css_global(monkeypatch) -> str:
    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    ds.inject_global_theme()
    return _sin_comentarios("".join(out))


def _literales_con_testid_fuera() -> list:
    """Cadenas de design_system.py (no docstrings ni comentarios) con un selector `data-testid` fuera de la función."""
    tree = ast.parse(Path(ds.__file__).read_text(encoding="utf-8"))
    dentro: set = set()
    docstrings: set = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_streamlit_internals_css":
            dentro = {id(n) for n in ast.walk(node)}
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            docstrings.add(id(node.value))
    return [(n.lineno, n.value.strip()[:80]) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and "data-testid" in _sin_comentarios(n.value)
            and id(n) not in dentro and id(n) not in docstrings]


def test_selectores_data_testid_acotados(monkeypatch):
    internos = _sin_comentarios(ds._streamlit_internals_css())
    total = len(_TESTID.findall(_css_global(monkeypatch)))
    assert total == len(_TESTID.findall(internos)), "hay selectores data-testid fuera de _streamlit_internals_css()"
    assert 0 < total <= BASE_COUNT, total
    assert _literales_con_testid_fuera() == []


def test_las_pestanas_se_eligen_por_su_rol_aria(monkeypatch):
    """Streamlit 1.69 dejó BaseWeb: las reglas `[data-baseweb=…]` no encontraban nada y las pestañas perdieron su estilo.
    Ahora van por la semántica pública (`role="tablist"`, `role="tab"`), dentro de `_streamlit_internals_css()` porque
    siguen apuntando a un componente de Streamlit. No son `data-testid`, así que no cuentan en el tope de arriba. La
    pestaña elegida la marca el tema nativo (la raya en `primaryColor`): no lleva regla propia."""
    assert "data-baseweb" not in _css_global(monkeypatch)
    css = _sin_comentarios(ds._streamlit_internals_css())
    reglas = {" ".join(sel.split()): " ".join(cuerpo.split())
              for sel, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if 'role="tab' in sel}
    assert reglas == {
        '[role="tablist"]': f"gap: {ds.SPACE.XS}px;",
        '[role="tablist"]::after': f"height: 1px; background: {ds.PALETTE.GRID};",
        '[role="tab"]': f"z-index: 1; border-radius: {ds.RADIUS.CONTROL}px {ds.RADIUS.CONTROL}px 0 0; "
                        f"padding: {ds.SPACE.S}px {ds.SPACE.M14}px !important;",
        '[role="tab"]:hover': f"background: {ds.PALETTE.RESALTE};",
    }
