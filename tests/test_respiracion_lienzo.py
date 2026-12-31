"""Identidad v2, fase 3, tarea 5: la respiración en el lienzo de señal (docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3,
§5.4 y §8.5).

Dos canales sobre el papel de Respiración (el registro tal como viene y la señal filtrada, con el umbral de Count-orig
y el inicio de cada respiración contada). «Medir un tramo» aplica la MISMA función, `count_orig`, al trozo."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.instruments import respiracion as R
from app.utils.design_system import BADGES, PALETTE, SYSTEMS
from src.signals.respiration.breath_count import METHOD_LABEL, count_orig, round_half_up

MAIN = str(Path("app/main.py").resolve())


@pytest.fixture(scope="module")
def run():
    title, detail, source, citation, fs, raw, units, count = R._load_and_count("drive02_resp")
    return R.RespRun("drive02_resp", title, detail, source, citation, fs, raw, units, count)


def test_dos_canales_con_papel_de_respiracion_umbral_y_marcas(run):
    spec = R.canvas_spec_resp(run)
    assert spec["system"] == "respiracion" and spec["system_name"] == SYSTEMS["respiracion"].name == "Respiración"
    assert spec["colors"]["paper"] == SYSTEMS["respiracion"].paper and spec["colors"]["ink"] == PALETTE.TRAZO
    raw, filtered = spec["channels"]
    assert (raw["name"], filtered["name"]) == ("Registro", "Filtrada")
    assert raw["unit"] == filtered["unit"] == run.units
    assert raw["marks"] == [] and raw["hline"] is None
    assert [t for t, _ in filtered["marks"]] == pytest.approx([p0 / run.fs for p0, _ in run.count.breaths])
    assert [v for _, v in filtered["marks"]] == pytest.approx([float(run.count.filtered[p0])
                                                              for p0, _ in run.count.breaths])
    assert filtered["hline"] == {"value": pytest.approx(run.count.threshold), "label": "umbral de Count-orig"}
    # Los textos de antes (unidades, muestras/s, banda del filtro) van en el rótulo, que se envuelve.
    assert (f"Canal de respiración tal como viene en el archivo ({run.units}, {run.fs:g} muestras/s, sin filtrar)"
            in spec["caption"])
    assert ("Filtrada 4–60 resp/min, con el umbral de Count-orig y las respiraciones contadas" in spec["caption"])
    assert "cada canal con su propia escala vertical" in spec["scale"]["label"]
    assert "inicio de una respiración contada" in spec["scale"]["label"]
    assert f"{len(run.count.breaths)} marcas" in spec["aria_label"]


def _rows(run, tramo):
    return {r.label: r for r in R.tramo_rows(run, tramo)}


def test_tramo_respiracion(run):
    rows = _rows(run, (30.0, 120.0))
    assert rows["Duración del tramo"].value == "90.00" and rows["Muestras que faltan"].value == "0"
    esperado = count_orig(run.raw[int(np.ceil(30 * run.fs)):int(np.ceil(120 * run.fs))], run.fs)
    fr = rows["Frecuencia respiratoria"]
    assert fr.value == f"{esperado.rate_bpm:.1f}" and fr.unit == "resp/min" and fr.badge == BADGES.MEASURED
    banda = rows["Banda NEWS2 de la FR"]
    assert banda.value == R.fr_band_text(round_half_up(esperado.rate_bpm)) and banda.badge == BADGES.CLINICAL
    assert banda.citation == R.NEWS2_CITATION                  # M4: la misma cita que la tarjeta de la página


def test_el_registro_entero_mide_lo_mismo_que_la_tarjeta(run):
    rows = _rows(run, (0.0, len(run.raw) / run.fs))
    assert rows["Frecuencia respiratoria"].value == f"{run.count.rate_bpm:.1f}"


def test_menos_de_tres_respiraciones_dice_sin_dato_con_ese_motivo(run):
    esperado = count_orig(run.raw[:int(np.ceil(8 * run.fs))], run.fs)
    assert esperado.rate_bpm is None and esperado.reason
    rows = _rows(run, (0.0, 8.0))
    assert rows["Frecuencia respiratoria"].value is None and rows["Frecuencia respiratoria"].reason == esperado.reason
    # M6 (revisión de la rama): el motivo dice de dónde sale («sin FR» solo no decía cuál).
    assert rows["Banda NEWS2 de la FR"].value is None
    assert rows["Banda NEWS2 de la FR"].reason == "no hay FR del tramo (ver la fila de arriba)"


def test_tramo_vacio_o_con_huecos_no_llama_al_conteo(run, monkeypatch):
    monkeypatch.setattr(R, "count_orig", lambda *a: pytest.fail("no se llama"))
    for tramo in ((3.0, 3.0), (3.001, 3.009)):
        row = _rows(run, tramo)["Frecuencia respiratoria"]
        assert row.value is None and "no tiene muestras" in row.reason
    raw = run.raw.copy()
    raw[100:131] = np.nan
    roto = R.RespRun(**{**run.__dict__, "raw": raw})
    rows = _rows(roto, (0.0, 60.0))
    assert rows["Muestras que faltan"].value == "31"
    assert rows["Frecuencia respiratoria"].value is None and "faltan 31 muestras" in rows["Frecuencia respiratoria"].reason


def test_un_tramo_mas_corto_que_el_filtro_dice_sin_dato(run):
    row = _rows(run, (0.0, 0.3))["Frecuencia respiratoria"]                  # 10 muestras
    assert row.value is None and "demasiado corto" in row.reason


# ── En la página y en una estación (AppTest) ────────────────────────────────────────────────────────────────────────

@pytest.fixture
def canvases(monkeypatch):
    import streamlit as st

    drawn = []

    def fake(**kw):
        drawn.append((kw["key"], kw["data"]))
        return SimpleNamespace(tramo=st.session_state.pop("_arrastre", None))

    monkeypatch.setattr(sc, "_COMPONENT", fake)
    return drawn


def _slider(at):
    return next(s for s in at.main.slider if s.label == "Tramo a medir (s)")


def _text(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def test_la_pagina_dibuja_en_el_lienzo_y_arrastrar_es_como_mover_el_control(canvases):
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "respiratorio"
    at.run()
    assert at.exception == [], at.exception
    key, spec = canvases[-1]
    assert key == "resp_lienzo" and spec["system"] == "respiracion"
    assert len(at.get("plotly_chart")) == 0
    assert _slider(at).value == (0.0, 300.0)
    assert R.TRAMO_HOW in [m.value for m in at.markdown]
    assert f"Cómo se cuenta ({METHOD_LABEL})" in _text(at)
    at.session_state["_arrastre"] = [30.0, 120.0]
    at.run()
    assert _slider(at).value == (30.0, 120.0) and canvases[-1][1]["tramo"] == [30.0, 120.0]
    por_arrastre = _text(at)
    _slider(at).set_value((0.0, 60.0)).run()
    assert _text(at) != por_arrastre
    _slider(at).set_value((30.0, 120.0)).run()
    assert _text(at) == por_arrastre


def _station():
    from app.instruments import respiracion as R
    from app.instruments.base import station_context

    ctx = station_context("r1")
    R.senales(ctx, R.registro(ctx))


def test_en_una_estacion_el_lienzo_y_el_tramo_llevan_el_prefijo(canvases):
    at = AppTest.from_function(_station, default_timeout=240).run()
    assert not at.exception, at.exception
    assert canvases and all(k.startswith("r1-u2-") for k, _ in canvases)
    assert _slider(at).key.startswith("r1__resp_tramo")
    assert any(R.TRAMO_HOW == c.value for c in at.caption)


def test_un_tramo_con_infinitos_dice_sin_dato_sin_llamar(run, monkeypatch):
    monkeypatch.setattr(R, "count_orig", lambda *a: pytest.fail("no se llama"))
    raw = run.raw.copy()
    raw[100] = np.inf
    rows = _rows(R.RespRun(**{**run.__dict__, "raw": raw}), (0.0, 60.0))
    assert rows["Frecuencia respiratoria"].value is None
    assert rows["Muestras que faltan"].value == "1"
    assert rows["Frecuencia respiratoria"].reason.startswith("falta 1 muestra en el tramo")


# ── Revisión de la rama (M1): la banda NEWS2 es una frase, no una cifra ──────────────────────────────────────────────

def _lecturas():
    from app.instruments import respiracion as R
    from app.instruments.base import PAGE

    title, detail, source, citation, fs, raw, units, count = R._load_and_count("drive02_resp")
    R.lecturas(PAGE, R.RespRun("drive02_resp", title, detail, source, citation, fs, raw, units, count))


def test_la_banda_news2_se_lee_como_texto_y_la_fr_como_cifra():
    import re

    from app.utils import design_system as ds

    at = AppTest.from_function(_lecturas, default_timeout=60).run()
    assert not at.exception, at.exception
    cards = {re.search(r'data-label="([^"]+)"', m.value).group(1): m.value
             for m in at.markdown if "biocore-metric" in m.value}
    assert "class='bc-metric-value bc-metric-value--texto'" in cards["Banda NEWS2 de la FR"]
    assert "class='bc-metric-value'>" in cards["Frecuencia respiratoria"]
    out = []
    orig = ds.st.markdown
    try:
        ds.st.markdown = lambda body, **_kw: out.append(body)
        ds.inject_global_theme()
    finally:
        ds.st.markdown = orig
    rule = re.search(r"\.bc-metric-value--texto\s*\{([^}]*)\}", out[0])
    assert rule and ds.type_css("cuerpo") in rule.group(1)
