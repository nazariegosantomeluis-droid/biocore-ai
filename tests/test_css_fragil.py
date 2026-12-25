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
