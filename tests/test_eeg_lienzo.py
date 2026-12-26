"""Identidad v2, fase 3, tarea 4: el EEG en el lienzo de señal (docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3, §5.4 y
§8.5).

Los canales van apilados en un lienzo con el papel de Cerebro, cada uno con su propia escala vertical (y así se dice).
«Medir un tramo» aplica a cada canal del trozo la MISMA función que al canal entero, `EegAnalyzer.analyze`, con su
compuerta."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.instruments import eeg as E
from app.utils.design_system import BADGES, PALETTE, SYSTEMS
from src.signals import reference_recordings as RR
from src.signals.eeg import EegAnalyzer
from tests.test_eeg_live import _apptest, _click, _connect_fake_cyton, _live, eeg_ups, fake_cyton, wait  # noqa: F401

MAIN = str(Path("app/main.py").resolve())
BANDS = (("Delta", "delta"), ("Theta", "theta"), ("Alfa", "alpha"), ("Beta", "beta"), ("Gamma", "gamma"))


def _cap():
    d = RR.cap_n16()
    return dict(d["leads"]), float(d["fs"])


def _series(leads, fs, source=E.REAL_RECORD_SOURCE, hardware=False):
    n = len(next(iter(leads.values())))
    data = dict(leads)
    return E.EegSeries(data, np.arange(n) / fs, fs, "origen", source, len(leads), None, hardware, False)


# ── El lienzo ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_canales_apilados_con_su_nombre_papel_de_cerebro_y_escala_declarada():
    leads, fs = _cap()
    spec = E.canvas_spec_eeg(_series(leads, fs))
    assert spec["system"] == "cerebro" and spec["system_name"] == SYSTEMS["cerebro"].name == "Cerebro"
    assert spec["colors"]["paper"] == SYSTEMS["cerebro"].paper and spec["colors"]["ink"] == PALETTE.TRAZO
    assert [c["name"] for c in spec["channels"]] == list(leads)
    tops = [c["lane_top"] for c in spec["channels"]]
    assert tops == sorted(tops) and len(set(tops)) == len(leads)                # apilados, sin encimarse
    assert all(c["unit"] == "µV" for c in spec["channels"])
    assert spec["scale"]["label"] == "µV · cada canal con su propia escala vertical · 100 muestras/s"
    assert spec["scale"]["label"] in spec["aria_label"] and "µV" in spec["aria_label"]
    assert spec["duration_s"] == pytest.approx(30.0) and spec["t_start"] == 0.0


def test_un_csv_no_dice_microvoltios_y_un_hueco_se_dibuja_como_hueco():
    leads, fs = _cap()
    leads = {k: v.copy() for k, v in leads.items()}
    first = next(iter(leads))
    leads[first][:200] = np.nan
    leads[first][1500:1600] = np.nan
    leads[first][-100:] = np.nan
    spec = E.canvas_spec_eeg(_series(leads, fs, source=E.CSV_SOURCE))
    assert "µV" not in spec["scale"]["label"] and "unidades del archivo" in spec["scale"]["label"]
    assert "muestra ÷ muestras/s" in spec["scale"]["label"]
    ch = spec["channels"][0]
    assert ch["missing"] == 400 and ch["columns"][0] is None and ch["columns"][-1] is None
    assert any(c is None for t, c in zip(ch["col_t"], ch["columns"]) if 15.1 < t < 15.9)


def test_sin_frecuencia_de_muestreo_no_hay_lienzo():
    for fs in (0.0, float("inf")):
        assert E.canvas_spec_eeg(_series({"EEG1": np.zeros(1)}, fs)) is None


# ── Medir un tramo ──────────────────────────────────────────────────────────────────────────────────────────────────

def _rows(leads, fs, tramo, analyzer=None):
    return {r.label: r for r in E.tramo_rows(leads, fs, tramo, analyzer or EegAnalyzer)}


def test_tramo_eeg():
    leads, fs = _cap()
    rows = _rows(leads, fs, (5.0, 15.0))
    assert rows["Duración del tramo"].value == "10.00" and rows["Duración del tramo"].badge == BADGES.MEASURED
    assert rows["Muestras que faltan"].value == "0"
    assert len(rows) == 2 + len(leads)                                          # una fila por canal
    for name, signal in leads.items():
        result = EegAnalyzer(fs=fs).analyze(signal[500:1500])                   # la misma función, sobre el trozo
        assert result.available
        row = rows[f"Potencia de banda · {name}"]
        assert row.value == " · ".join(f"{label} {result.band_power[key]:.2f}" for label, key in BANDS)
        assert row.badge == BADGES.MEASURED


def test_tramo_corto_dice_sin_dato_con_el_motivo_del_analizador():
    leads, fs = _cap()
    name = next(iter(leads))
    for tramo in ((3.0, 3.1), (3.0, 4.5)):                                      # menos que el filtro; menos de 2 s limpios
        a, b = int(tramo[0] * fs), int(tramo[1] * fs)
        result = EegAnalyzer(fs=fs).analyze(leads[name][a:b])
        assert not result.available
        row = _rows(leads, fs, tramo)[f"Potencia de banda · {name}"]
        assert row.value is None and row.reason == result.reason


class _NoLlamar:
    def __init__(self, fs):
        raise AssertionError("con un tramo vacío o con huecos no se llama al analizador")


def test_tramo_vacio_no_llama_al_analizador():
    leads, fs = _cap()
    for tramo in ((3.0, 3.0), (3.001, 3.009)):
        rows = _rows(leads, fs, tramo, analyzer=_NoLlamar)
        channel_rows = [r for label, r in rows.items() if label.startswith("Potencia de banda")]
        assert channel_rows and all(r.value is None and "no tiene muestras" in r.reason for r in channel_rows)


def test_tramo_con_huecos_dice_cuantas_muestras_faltan_sin_rellenarlas():
    leads, fs = _cap()
    names = list(leads)[:2]
    two = {n: leads[n].copy() for n in names}
    two[names[0]][600:650] = np.nan
    rows = _rows(two, fs, (5.0, 15.0))
    assert rows["Muestras que faltan"].value == "50" and rows["Muestras que faltan"].unit == "entre los 2 canales"
    broken = rows[f"Potencia de banda · {names[0]}"]
    assert broken.value is None and "faltan 50 muestras" in broken.reason
    assert rows[f"Potencia de banda · {names[1]}"].value is not None


@pytest.mark.parametrize("valor", [np.inf, -np.inf])
def test_tramo_con_un_infinito_dice_sin_dato_sin_llamar_al_analizador(valor):
    class NoSeLlama:
        def __init__(self, *a, **kw):
            pytest.fail("no se llama al analizador con un valor no finito")

    x = np.sin(np.arange(1000.0) / 3.0)
    x[500] = valor
    rows = _rows({"EEG1": x}, 100.0, (0.0, 10.0), NoSeLlama)
    assert rows["Muestras que faltan"].value == "1"
    row = rows["Potencia de banda · EEG1"]
    assert row.value is None and "falta 1 muestra" in row.reason


def test_una_frecuencia_que_no_admite_el_filtro_dice_sin_dato():
    rows = _rows({"EEG1": np.sin(np.arange(100.0))}, 50.0, (0.0, 2.0))
    row = rows["Potencia de banda · EEG1"]
    assert row.value is None and "0.5–40 Hz" in row.reason


# ── En la página y en una estación (AppTest) ────────────────────────────────────────────────────────────────────────

@pytest.fixture
def canvases(monkeypatch):
    """Registra cada especificación que llega al lienzo y finge el arrastre (un evento de una ejecución)."""
    import streamlit as st

    drawn = []

    def fake(**kw):
        drawn.append((kw["key"], kw["data"]))
        return SimpleNamespace(tramo=st.session_state.pop("_arrastre", None))

    monkeypatch.setattr(sc, "_COMPONENT", fake)
    return drawn


def _open_eeg():
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "eeg"
    at.run()
    assert at.exception == [], at.exception
    return at


def _tramo_slider(at):
    return next(s for s in at.main.slider if s.label == "Tramo a medir (s)")


def _text(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def test_la_pagina_dibuja_los_canales_en_el_lienzo_y_no_en_plotly(canvases):
    at = _open_eeg()
    key, spec = canvases[-1]
    assert key == "eeg_lienzo" and spec["system"] == "cerebro"
    assert len(at.get("plotly_chart")) == 0
    assert _tramo_slider(at).value == (0.0, 30.0)
    assert "Potencia de banda · " in _text(at)
    assert E.TRAMO_HOW in [m.value for m in at.markdown]
    assert any(e.label == "Análisis de potencia de banda por canal" for e in at.expander)     # sigue igual


def test_arrastrar_y_mover_el_control_dan_el_mismo_tramo_y_la_misma_medida(canvases):
    at = _open_eeg()
    at.session_state["_arrastre"] = [2.0, 12.0]
    at.run()
    assert at.exception == []
    assert _tramo_slider(at).value == (2.0, 12.0)
    assert canvases[-1][1]["tramo"] == [2.0, 12.0]
    por_arrastre = _text(at)
    _tramo_slider(at).set_value((0.0, 5.0)).run()
    assert _text(at) != por_arrastre
    _tramo_slider(at).set_value((2.0, 12.0)).run()
    assert _text(at) == por_arrastre


def _station():
    from app.instruments import eeg
    from app.instruments.base import station_context

    ctx = station_context("c1")
    eeg.senales(ctx, eeg.fuente(ctx))


def test_en_una_estacion_el_lienzo_y_el_tramo_llevan_el_prefijo(canvases):
    at = AppTest.from_function(_station, default_timeout=240).run()
    assert not at.exception, at.exception
    assert canvases and all(k.startswith("c1-u2-") for k, _ in canvases)
    assert _tramo_slider(at).key.startswith("c1__eeg_tramo")
    assert any(E.TRAMO_HOW == c.value for c in at.caption)
    assert not (at.sidebar.slider or at.sidebar.radio or at.sidebar.button_group)


def _ventana_cambiante():
    """Una ventana en vivo que cambia entre ejecuciones (más muestras, otros valores), sin equipo."""
    import numpy as np
    import streamlit as st

    from app.instruments import eeg
    from app.instruments.base import page_context

    run = st.session_state.get("_n", 0)
    st.session_state["_n"] = run + 1
    fs, n = 100.0, 1000 + run
    data = {"C3": np.sin(np.arange(n) / 3.0 + run)}
    series = eeg.EegSeries(data, np.arange(n) / fs, fs, "equipo (SENSOR_REAL)", eeg.eeg_live_source.SOURCE_LABEL, 1,
                           None, True, False)
    eeg.senales(page_context("eeg"), series)


def test_en_vivo_el_tramo_se_conserva_aunque_cambie_la_ventana(canvases):
    at = AppTest.from_function(_ventana_cambiante, default_timeout=120).run()
    assert not at.exception, at.exception
    at.session_state["_arrastre"] = [2.0, 6.0]
    at.run()
    assert not at.exception, at.exception
    assert _tramo_slider(at).value == (2.0, 6.0) and canvases[-1][1]["tramo"] == [2.0, 6.0]


def test_cada_canal_ocupa_su_propia_fila():
    leads, fs = _cap()
    rows = E.tramo_rows(leads, fs, (0.0, 10.0), EegAnalyzer)
    assert [r.wide for r in rows] == [False, False] + [True] * len(leads)


def test_cada_canal_del_eeg_lleva_su_rango_en_microvoltios():
    leads, fs = _cap()
    spec = E.canvas_spec_eeg(_series(leads, fs))
    for ch, (name, values) in zip(spec["channels"], leads.items()):
        r = ch["range"]
        assert r["min"] == pytest.approx(float(values.min())) and r["max"] == pytest.approx(float(values.max()))
        assert r["max_label"].startswith("máx ") and r["max_label"].endswith(" µV")
        assert r["min_label"].startswith("mín ") and r["min_label"].endswith(" µV")
        assert f"{name} de " in spec["aria_label"]


# ── En vivo: la ventana que se ve queda fija hasta «Leer los últimos segundos» (revisión de la tarea 4) ─────────────

LEER = "🔄 Leer los últimos segundos"


def _dibujo(canvases):
    return canvases[-1][1]["channels"][0]["columns"]


def _lecturas(at):
    return [m.value for m in at.main.markdown if "bc-tramo-fila" in m.value]


@pytest.fixture
def en_vivo(eeg_ups, fake_cyton, canvases):
    """La página del EEG con un equipo de prueba cuyo búfer sigue avanzando (reloj 10 veces más rápido)."""
    manager, _ = fake_cyton
    at = _live(_apptest(eeg_ups), "OpenBCI Cyton (8 canales)")
    _connect_fake_cyton(at, manager)
    assert at.exception == []
    return at, manager, canvases


def _avanza_el_bufer(manager):
    antes = manager.service.snapshot(seconds=30)["data"][:, -50:].copy()
    assert wait(lambda: not np.array_equal(manager.service.snapshot(seconds=30)["data"][:, -50:], antes))


def test_en_vivo_el_lienzo_y_el_tramo_miden_las_mismas_muestras_hasta_leer(en_vivo):
    at, manager, canvases = en_vivo
    _tramo_slider(at).set_value((0.0, 4.0)).run(timeout=60)
    dibujo, lecturas = _dibujo(canvases), _lecturas(at)
    assert dibujo and len(lecturas) == 1
    _avanza_el_bufer(manager)
    at.session_state["_arrastre"] = [1.0, 5.0]                    # arrastrar repite la ejecución…
    at.run(timeout=60)
    _avanza_el_bufer(manager)
    _tramo_slider(at).set_value((0.0, 4.0)).run(timeout=60)       # …y mover el control también
    assert at.exception == []
    assert _dibujo(canvases) == dibujo and _lecturas(at) == lecturas
    _avanza_el_bufer(manager)
    _click(at, LEER)
    assert _dibujo(canvases) != dibujo and _lecturas(at) != lecturas


def test_en_vivo_guardar_lee_el_equipo_como_antes_y_muestra_lo_que_guarda(en_vivo, eeg_ups):
    """El guardado no cambia: escribe lo último del búfer; la pantalla pasa a esa misma ventana."""
    from domain.physiology.state import get_latest_state

    at, manager, canvases = en_vivo
    dibujo = _dibujo(canvases)
    _avanza_el_bufer(manager)
    _click(at, "💾 Guardar estado al gemelo", where="main")
    assert at.exception == []
    assert _dibujo(canvases) != dibujo
    sf, pid = eeg_ups
    with sf() as s:
        alpha = get_latest_state(s, pid).neurological.descriptors["alpha_power"].value
    primer_canal = f"Alfa {alpha:.2f} ·"
    assert primer_canal in _lecturas(at)[0]                        # la fila del primer canal de lo que se ve


def test_en_vivo_cambiar_de_fuente_suelta_la_ventana(en_vivo):
    at, manager, canvases = en_vivo
    dibujo = _dibujo(canvases)
    origen = lambda: next(r for r in at.main.button_group if r.label == "Origen de datos")
    origen().set_value(E.REAL_RECORD_SOURCE).run(timeout=60)
    _avanza_el_bufer(manager)
    origen().set_value(E.eeg_live_source.SOURCE_LABEL).run(timeout=60)
    assert at.exception == []
    assert _dibujo(canvases) != dibujo


def test_el_lienzo_se_calcula_una_vez_por_ejecucion(monkeypatch, canvases):
    calls = []
    real = E.canvas_spec_eeg
    monkeypatch.setattr(E, "canvas_spec_eeg", lambda *a, **kw: calls.append(1) or real(*a, **kw))
    at = AppTest.from_function(_station, default_timeout=240).run()
    assert not at.exception, at.exception
    assert len(calls) == 1


# ── Revisión de la rama (I3): la hora de la lectura y los avisos son los de la ventana que se ve ──────────────────────

def _equipo_que_avisa(monkeypatch):
    """Un equipo de prueba cuya señal, avisos de muestras perdidas y calidad cambian en cada lectura; el reloj da la
    hora 15:40:<número de lectura>."""
    from datetime import datetime, timedelta

    from app.instruments import base as B
    from app.supermodules.eeg_neuro_lab import live_source as L
    from hardware.eeg_live import ChannelQuality

    reads = []

    def fake(duration, panel=None):
        reads.append(1)
        n, fs = len(reads), 256.0
        x = np.random.default_rng(n).normal(0, 10, int(duration * fs))
        quality = {"Fp1": ChannelQuality("Fp1", 10.0, 1.0, ("red",) if n == 1 else ())}
        return L.LiveData({"Fp1": x, "time": np.arange(x.size) / fs}, np.arange(x.size) / fs, fs,
                          "Hardware EEG en vivo (equipo de prueba)", L.SENSOR_REAL, "equipo de prueba", quality,
                          notices=(f"aviso de muestras de la lectura {n}",))

    monkeypatch.setattr(L, "render_live_source", fake)
    monkeypatch.setattr(B, "read_clock", lambda: datetime(2026, 12, 25, 15, 40, 0) + timedelta(seconds=len(reads)))
    return reads


def _avisos(at):
    return " ".join(w.value for w in at.warning)


def test_en_vivo_la_hora_y_los_avisos_son_los_de_la_ventana_que_se_ve(monkeypatch, canvases):
    from hardware.eeg_live import ChannelQuality
    from tests import eeg_live_fake as F

    reads = _equipo_que_avisa(monkeypatch)
    at = F.choose_live(_open_eeg())
    assert at.exception == [], at.exception
    k = len(reads)
    red = ChannelQuality("Fp1", 0, 0, ("red",)).messages[0]
    assert f"Señal leída a las 15:40:{k:02d}" in _text(at)
    assert f"aviso de muestras de la lectura {k}" in _avisos(at)
    # La primera lectura del equipo es la que tenía el aviso de calidad (k puede ser > 1: elegir la fuente repite).
    if k == 1:
        assert f"Fp1: {red}" in _avisos(at)
    at.session_state["_arrastre"] = [1.0, 5.0]           # arrastrar repite la ejecución: el equipo se lee otra vez…
    at.run()
    assert at.exception == [], at.exception
    assert len(reads) > k
    assert f"Señal leída a las 15:40:{k:02d}" in _text(at)        # …pero se ve, se mide y se avisa la ventana fija
    assert f"aviso de muestras de la lectura {k}" in _avisos(at)
    assert f"aviso de muestras de la lectura {len(reads)}" not in _avisos(at)
    at.session_state["eeglab_live_refresh"] = True       # «Leer los últimos segundos»
    at.run()
    m = len(reads)
    assert f"Señal leída a las 15:40:{m:02d}" in _text(at) and f"aviso de muestras de la lectura {m}" in _avisos(at)
    assert f"aviso de muestras de la lectura {k}" not in _avisos(at) and red not in _avisos(at)
