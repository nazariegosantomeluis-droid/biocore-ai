"""Identidad v2, fase 3, tarea 5: el EMG en el lienzo de señal (docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3, §5.4 y
§8.5).

Papel de Músculo. «Medir un tramo» aplica al trozo las MISMAS funciones que a la señal entera: la «activación»
(`EmgAnalyzer.analyze`) y el RMS (`rms_mv(prepare(...))`). El sensor en vivo deja fija su ventana hasta «Leer los
últimos segundos»."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.instruments import emg as E
from app.supermodules.biosensors import emg as emg_live
from app.utils.design_system import BADGES, PALETTE, SYSTEMS
from src.signals.emg import EmgAnalyzer
from tests import emg_live_fake as F

MAIN = str(Path("app/main.py").resolve())
FS = F.EMG_FS


def _sig(x, source=E.CSV_SOURCE, live=None, fs=FS):
    x = np.asarray(x, dtype=float)
    return E.EmgSignal(x, np.arange(len(x)) / fs, fs, source, live)


def _live_sig(x, fs=FS):
    live = emg_live.EmgLive(x, fs, "placa (SENSOR_REAL)", emg_live.SENSOR_REAL, (), None)
    return _sig(x, emg_live.SOURCE_LABEL, live, fs)


# ── El lienzo ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_papel_de_musculo_y_unidad_segun_la_fuente():
    x = F.burst(5.0)
    for sig, unit in ((_sig(x), "unidades de la señal"), (_live_sig(x), "mV")):
        spec = E.canvas_spec_emg(sig)
        assert spec["system"] == "musculo" and spec["system_name"] == SYSTEMS["musculo"].name == "Músculo"
        assert spec["colors"]["paper"] == SYSTEMS["musculo"].paper and spec["colors"]["ink"] == PALETTE.TRAZO
        ch = spec["channels"][0]
        assert ch["name"] == "EMG cruda" and ch["unit"] == unit
        assert ch["range"]["max"] == pytest.approx(float(x.max()))
        assert spec["scale"]["label"].startswith(f"{unit} · ") and "1000 muestras/s" in spec["scale"]["label"]
        assert spec["duration_s"] == pytest.approx(5.0)
    assert "mV" not in E.canvas_spec_emg(_sig(x))["aria_label"]


def test_un_hueco_se_dibuja_como_hueco():
    x = F.burst(5.0)
    x[:300] = np.nan
    x[2000:2500] = np.nan
    x[-200:] = np.nan
    ch = E.canvas_spec_emg(_sig(x))["channels"][0]
    assert ch["missing"] == 1000 and ch["columns"][0] is None and ch["columns"][-1] is None
    assert any(c is None for t, c in zip(ch["col_t"], ch["columns"]) if 2.1 < t < 2.4)


def test_sin_muestras_no_hay_lienzo():
    assert E.canvas_spec_emg(_sig(np.array([]))) is None


# ── Medir un tramo ──────────────────────────────────────────────────────────────────────────────────────────────────

def _rows(sig, tramo, analyzer=None):
    return {r.label: r for r in E.tramo_rows(sig, tramo, analyzer or EmgAnalyzer)}


def test_tramo_emg():
    x = F.burst(10.0)
    rows = _rows(_live_sig(x), (2.0, 6.0))
    assert rows["Duración del tramo"].value == "4.00" and rows["Muestras que faltan"].value == "0"
    trozo = x[2000:6000]
    act = rows["Activación muscular"]
    assert act.value == f"{EmgAnalyzer(FS).analyze(trozo).activation_pct:.1f}" and act.unit == "%"
    assert act.badge == BADGES.MEASURED
    rms = rows["RMS del EMG (20-450 Hz)"]
    assert rms.value == f"{emg_live.rms_mv(emg_live.prepare(trozo, FS, None), FS):.3f}" and rms.unit == "mV"
    assert rms.badge == BADGES.CLINICAL
    # M4 (revisión de la rama): la misma cita que la tarjeta de la página.
    assert rms.citation == E.RMS_CITATION == "RMS: el valor recomendado para la amplitud de una contracción [DL1997] (tema A5)"
    assert len(rows) == 4                                                      # nada más que lo que ya se calculaba
    assert _rows(_sig(x), (2.0, 6.0))["RMS del EMG (20-450 Hz)"].unit == "(unidades de la señal)"


class _NoLlamar:
    def __init__(self, fs):
        raise AssertionError("con un tramo vacío o con huecos no se llama al analizador")


def test_tramo_vacio_no_llama_al_analizador(monkeypatch):
    monkeypatch.setattr(emg_live, "rms_mv", lambda *a: pytest.fail("no se llama con un tramo vacío"))
    for tramo in ((3.0, 3.0), (3.0001, 3.0009)):
        rows = _rows(_sig(F.burst(5.0)), tramo, analyzer=_NoLlamar)
        for label in ("Activación muscular", "RMS del EMG (20-450 Hz)"):
            assert rows[label].value is None and "no tiene muestras" in rows[label].reason


def test_tramo_con_huecos_dice_cuantas_faltan_sin_rellenarlas():
    x = F.burst(5.0)
    x[1000:1040] = np.nan
    rows = _rows(_sig(x), (0.5, 2.0), analyzer=_NoLlamar)
    assert rows["Muestras que faltan"].value == "40"
    for label in ("Activación muscular", "RMS del EMG (20-450 Hz)"):
        assert rows[label].value is None and "faltan 40 muestras" in rows[label].reason


def test_tramo_demasiado_corto_para_filtrar():
    rows = _rows(_sig(F.burst(5.0)), (1.0, 1.01))                              # 10 muestras
    for label in ("Activación muscular", "RMS del EMG (20-450 Hz)"):
        assert rows[label].value is None and rows[label].reason == "señal demasiado corta para filtrar"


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


def _counter(monkeypatch):
    """Una placa en vivo cuya señal cambia en cada lectura."""
    reads = []

    def fn(duration_s, fs):
        reads.append(1)
        return F.burst(duration_s, fs, seed=len(reads))

    F.patch(monkeypatch, fn)
    return reads


def _open_emg():
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "emg"
    at.run()
    assert at.exception == [], at.exception
    return F.choose_live(at)


def _slider(at):
    return next(s for s in at.main.slider if s.label == "Tramo a medir (s)")


def _readings(at):
    return [m.value for m in at.main.markdown if "bc-tramo-fila" in m.value]


def _text(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def test_la_pagina_dibuja_en_el_lienzo_y_conserva_tarjetas_y_textos(canvases, monkeypatch):
    F.patch(monkeypatch)
    at = _open_emg()
    key, spec = canvases[-1]
    assert key == "emg_lienzo" and spec["system"] == "musculo"
    assert len(at.get("plotly_chart")) == 0
    assert _slider(at).value == (0.0, 15.0) and len(_readings(at)) == 1
    text = _text(at)
    assert "no es el porcentaje de la contracción máxima (%MVC)" in text
    assert "mV en la piel aproximados" in text and E.TRAMO_HOW in [m.value for m in at.markdown]


def test_en_vivo_la_ventana_queda_fija_hasta_leer(canvases, monkeypatch):
    _counter(monkeypatch)
    at = _open_emg()
    dibujo = canvases[-1][1]["channels"][0]["columns"]
    at.session_state["_arrastre"] = [2.0, 6.0]
    at.run()
    assert at.exception == []
    assert _slider(at).value == (2.0, 6.0) and canvases[-1][1]["tramo"] == [2.0, 6.0]
    lecturas = _readings(at)
    _slider(at).set_value((2.0, 6.0)).run()
    assert canvases[-1][1]["channels"][0]["columns"] == dibujo and _readings(at) == lecturas
    # «Leer los últimos segundos» (la placa falsa no dibuja el botón: se finge su pulsación por su clave).
    at.session_state["emglab_live_refresh"] = True
    at.run()
    assert canvases[-1][1]["channels"][0]["columns"] != dibujo and _readings(at) != lecturas


def test_en_vivo_cambiar_de_fuente_suelta_la_ventana(canvases, monkeypatch):
    _counter(monkeypatch)
    at = _open_emg()
    dibujo = canvases[-1][1]["channels"][0]["columns"]
    next(r for r in at.main.button_group if r.label == "Origen EMG").set_value(E.CSV_SOURCE).run()
    F.choose_live(at)
    assert canvases[-1][1]["channels"][0]["columns"] != dibujo


def _station():
    import numpy as np

    from app.instruments import emg
    from app.instruments.base import station_context

    ctx = station_context("m1")
    x = np.random.default_rng(0).normal(0, 1, 3000)
    emg.trazo(ctx, emg.EmgSignal(x, np.arange(3000) / 1000, 1000, emg.CSV_SOURCE))


def test_en_una_estacion_el_lienzo_y_el_tramo_llevan_el_prefijo(canvases):
    at = AppTest.from_function(_station, default_timeout=240).run()
    assert not at.exception, at.exception
    assert canvases and all(k.startswith("m1-u2-") for k, _ in canvases)
    assert _slider(at).key.startswith("m1__emg_tramo")
    assert any(E.TRAMO_HOW == c.value for c in at.caption)


# ── Valores no finitos y señales demasiado cortas: «sin dato», nunca «nan» con sello (revisión de la tarea 5) ───────

NOT_FINITE = "la señal tiene valores no finitos"


def test_un_tramo_con_infinitos_dice_sin_dato_sin_llamar(monkeypatch):
    monkeypatch.setattr(emg_live, "rms_mv", lambda *a: pytest.fail("no se llama con valores no finitos"))
    x = F.burst(5.0)
    x[1200] = np.inf
    rows = _rows(_sig(x), (0.5, 2.0), analyzer=_NoLlamar)
    assert rows["Muestras que faltan"].value == "1"
    for label in ("Activación muscular", "RMS del EMG (20-450 Hz)"):
        assert rows[label].value is None and rows[label].reason.startswith("falta 1 muestra en el tramo")


def test_una_sola_muestra_que_falta_va_en_singular():
    x = F.burst(5.0)
    x[1000] = np.nan
    row = _rows(_sig(x), (0.5, 2.0))["Activación muscular"]
    assert row.reason.startswith("falta 1 muestra en el tramo")
    assert "falta 1 muestra" in E.canvas_spec_emg(_sig(x))["aria_label"]


def test_un_infinito_no_rompe_el_lienzo():
    import json

    x = F.burst(5.0)
    x[100] = np.inf
    x[200] = -np.inf
    json.dumps(E.canvas_spec_emg(_sig(x)), allow_nan=False)


def _cards(at):
    """{rótulo: valor} de las tarjetas de métrica de la página."""
    import re

    out = {}
    for m in at.markdown:
        for label, value in re.findall(r'data-label="([^"]*)" data-value="([^"]*)"', m.value):
            out[label] = value
    return out


def _texto_csv():
    import io

    import numpy as np

    from app.instruments import emg
    from app.instruments.base import station_context

    rows = "emg\n" + "\n".join(f"{v:.4f}" for v in np.random.default_rng(0).normal(0, 1, 3000))
    x = np.genfromtxt(io.StringIO(rows), delimiter=",")          # el encabezado de texto entra como NaN
    ctx = station_context("m1")
    sig = emg.EmgSignal(x, np.arange(len(x)) / 1000, 1000, emg.CSV_SOURCE)
    emg.guardar(ctx, sig, emg.trazo(ctx, sig))


def test_un_csv_con_texto_dice_sin_dato_en_las_tarjetas(canvases):
    at = AppTest.from_function(_texto_csv, default_timeout=240).run()
    assert not at.exception, at.exception
    text = _text(at)
    assert "nan %" not in text and "nan (" not in text
    assert text.count(NOT_FINITE) >= 2                                       # activación y RMS
    assert not any("nan" in v for v in _cards(at).values())


def _page(monkeypatch, fn):
    F.patch(monkeypatch, fn)
    return _open_emg()


def test_la_pagina_con_valores_no_finitos_no_muestra_ningun_numero_inventado(canvases, monkeypatch):
    def fn(duration_s, fs):
        x = F.burst(duration_s, fs)
        x[10] = np.nan
        return x

    at = _page(monkeypatch, fn)
    assert at.exception == []
    text = _text(at)
    assert text.count(NOT_FINITE) >= 3                                       # activación, RMS y frecuencia mediana
    assert "0.0 Hz" not in text and "nan %" not in text and "nan Hz" not in text
    assert not any(b.label == "Exportar EMG para investigación" for b in at.button)
    assert not any("Guardar estado al gemelo" in b.label for b in at.button)


@pytest.mark.parametrize("n", [1, 15])
def test_una_senal_demasiado_corta_dice_sin_dato_y_no_revienta(canvases, monkeypatch, n):
    at = _page(monkeypatch, lambda duration_s, fs: F.burst(duration_s, fs)[:n])
    assert at.exception == []
    text = _text(at)
    assert "señal demasiado corta" in text
    assert "No se pudo" not in text
    assert not any(b.label == "Exportar EMG para investigación" for b in at.button)
    assert not any("Guardar estado al gemelo" in b.label for b in at.button)


# ── Revisión de la rama (I3): la hora de la lectura y los avisos son los de la ventana que se ve ──────────────────────

def _placa_que_avisa(monkeypatch):
    from datetime import datetime, timedelta

    from app.instruments import base as B

    reads = []

    def fake(duration_s):
        reads.append(1)
        n = len(reads)
        x = F.burst(duration_s, FS, seed=n)
        return emg_live.EmgLive(x, FS, "Sensor en vivo (placa de prueba)", emg_live.SENSOR_REAL,
                                ("red",) if n == 1 else (), None, notices=(f"aviso de muestras de la lectura {n}",))

    monkeypatch.setattr(emg_live, "render_emg_source", fake)
    monkeypatch.setattr(B, "read_clock", lambda: datetime(2026, 12, 25, 15, 40, 0) + timedelta(seconds=len(reads)))
    return reads


def test_en_vivo_la_hora_y_los_avisos_son_los_de_la_ventana_que_se_ve(canvases, monkeypatch):
    from hardware.biosensors.quality import ISSUE_TEXT

    reads = _placa_que_avisa(monkeypatch)
    at = _open_emg()
    assert at.exception == [], at.exception
    avisos = lambda: " ".join(w.value for w in at.warning)
    k = len(reads)
    assert k == 1
    assert "Señal leída a las 15:40:01" in _text(at)
    assert "aviso de muestras de la lectura 1" in avisos() and ISSUE_TEXT["red"] in avisos()
    at.session_state["_arrastre"] = [2.0, 6.0]           # el equipo se lee otra vez, pero se ve la ventana fija
    at.run()
    assert at.exception == [], at.exception
    assert len(reads) > 1
    assert "Señal leída a las 15:40:01" in _text(at)
    assert "aviso de muestras de la lectura 1" in avisos() and ISSUE_TEXT["red"] in avisos()
    assert f"aviso de muestras de la lectura {len(reads)}" not in avisos()
    at.session_state["emglab_live_refresh"] = True       # «Leer los últimos segundos»
    at.run()
    m = len(reads)
    assert f"Señal leída a las 15:40:{m:02d}" in _text(at) and f"aviso de muestras de la lectura {m}" in avisos()
    assert "aviso de muestras de la lectura 1" not in avisos() and ISSUE_TEXT["red"] not in avisos()
