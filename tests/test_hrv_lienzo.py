"""Variabilidad cardiaca en el lienzo (identidad v2, fase 3, tarea 6; docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 4).

El tacograma es un canal del lienzo sobre papel neutro (cada intervalo RR en el momento en que termina) y «medir un
tramo» aplica las mismas fórmulas del dominio temporal de la página a los intervalos cuyo final cae en [a, b)."""

from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.instruments import hrv
from app.utils.design_system import BADGES, PALETTE

RR = np.array([800.0, 820.0, 790.0, 810.0, 805.0])        # terminan en 0.8, 1.62, 2.41, 3.22 y 4.025 s
ENDS = np.cumsum(RR) / 1000.0


def _rows(rr, tramo):
    return {r.label: r for r in hrv.tramo_rows(rr, tramo)}


def test_las_formulas_del_dominio_temporal_son_las_de_siempre():
    d = hrv.time_domain(RR)
    diffs = np.diff(RR)
    assert d == {"sdnn": float(np.std(RR, ddof=1)), "rmssd": float(np.sqrt(np.mean(diffs**2))),
                 "pnn50": float(np.sum(np.abs(diffs) > 50) / max(1, len(diffs)) * 100), "mean_nn": float(np.mean(RR))}


def test_el_tacograma_es_un_canal_en_ms_sobre_papel_neutro_con_corazon_en_palabras():
    spec = hrv.canvas_spec_hrv(RR)
    ch, = spec["channels"]
    assert spec["system"] is None and spec["system_name"] is None
    assert "Corazón" in spec["title"] and "Corazón" in spec["aria_label"]
    assert spec["colors"]["paper"] == PALETTE.BACKGROUND and spec["colors"]["ink"] == PALETTE.TRAZO
    assert ch["unit"] == "ms" and ch["fs"] is None and "ms" in spec["scale"]["label"]
    assert ch["range"]["min_label"] == "mín 790 ms" and ch["range"]["max_label"] == "máx 820 ms"
    assert ch["col_t"] == pytest.approx(ENDS.tolist())          # cada intervalo en el momento en que termina
    assert ch["columns"] == [[v, v] for v in RR]
    assert spec["duration_s"] == pytest.approx(4.03)            # la centésima siguiente al último final


def test_la_duracion_deja_dentro_el_ultimo_intervalo_aunque_termine_en_una_centesima_exacta():
    rr = np.array([1000.0, 1000.0])
    duracion = hrv.tramo_duration(rr)
    assert duracion > 2.0 and duracion == pytest.approx(2.01)
    assert _rows(rr, (0.0, duracion))["Media NN"].value == "1000.0"


def test_tramo_hrv():
    todo = _rows(RR, (0.0, hrv.tramo_duration(RR)))
    d = hrv.time_domain(RR)
    assert todo["Duración del tramo"].value == "4.03"
    for label, key, unit in (("SDNN", "sdnn", "ms"), ("RMSSD", "rmssd", "ms"), ("pNN50", "pnn50", "%"),
                             ("Media NN", "mean_nn", "ms")):
        assert todo[label].value == f"{d[key]:.1f}" and todo[label].unit == unit
        assert todo[label].badge == BADGES.MEASURED
    # [a, b): el intervalo que termina en a entra y el que termina en b no.
    medio = _rows(RR, (float(ENDS[1]), float(ENDS[3])))
    assert medio["SDNN"].value == f"{hrv.time_domain(RR[1:3])['sdnn']:.1f}"


@pytest.mark.parametrize("tramo, cuantos", [((0.0, 1.0), 1), ((1.0, 1.5), 0), ((2.0, 2.0), 0)])
def test_con_menos_de_dos_intervalos_dice_sin_dato_sin_calcular(monkeypatch, tramo, cuantos):
    monkeypatch.setattr(hrv, "time_domain", lambda *a: pytest.fail("no se calcula con menos de 2 intervalos"))
    rows = _rows(RR, tramo)
    for label in ("SDNN", "RMSSD", "pNN50", "Media NN"):
        assert rows[label].value is None
        assert f"{cuantos} intervalo" in rows[label].reason and "al menos 2" in rows[label].reason


@pytest.mark.parametrize("rr", [[800.0, np.nan, 810.0], [np.inf, 800.0, 810.0], [800.0, -10.0, 810.0], [0.0, 0.0]])
def test_una_serie_sin_tiempos_no_se_dibuja(rr):
    assert not hrv.drawable(np.array(rr))


# ── En la página (AppTest) ──────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def canvases(monkeypatch):
    import streamlit as st

    drawn = []

    def fake(**kw):
        drawn.append((kw["key"], kw["data"]))
        return SimpleNamespace(tramo=st.session_state.pop("_arrastre", None))

    monkeypatch.setattr(sc, "_COMPONENT", fake)
    return drawn


def _page():
    import app.main as m

    m.render_hrv_page()


def _open():
    at = AppTest.from_function(_page, default_timeout=120).run()
    assert not at.exception, at.exception
    return at


def _slider(at):
    return next(s for s in at.main.slider if s.label == "Tramo a medir (s)")


def _tramo_text(at):
    return next(m.value for m in at.markdown if "bc-tramo-fila" in m.value)


def test_la_pagina_dibuja_la_serie_rr_en_el_lienzo(canvases):
    at = _open()
    key, spec = canvases[-1]
    assert key == "hrv_lienzo" and spec["channels"][0]["name"] == "Intervalo RR"
    n = spec["channels"][0]["n"]
    peaks = next(c.value for c in at.caption if "picos R detectados" in c.value)
    assert f"{n + 1} picos R" in peaks                          # un intervalo por par de latidos consecutivos
    assert _slider(at).value == (0.0, spec["duration_s"])
    assert at.tabs[0].label == "Serie RR"
    assert hrv.TRAMO_HOW in [c.value for c in at.caption]


def test_arrastrar_y_mover_el_control_dan_el_mismo_tramo_y_la_misma_medida(canvases):
    at = _open()
    at.session_state["_arrastre"] = [10.0, 70.0]
    at.run()
    assert not at.exception, at.exception
    assert _slider(at).value == (10.0, 70.0) and canvases[-1][1]["tramo"] == [10.0, 70.0]
    por_arrastre = _tramo_text(at)
    _slider(at).set_value((0.0, 30.0)).run()
    assert _tramo_text(at) != por_arrastre
    _slider(at).set_value((10.0, 70.0)).run()
    assert _tramo_text(at) == por_arrastre


def test_la_clave_del_tramo_lleva_la_serie(canvases):
    at = _open()
    first = _slider(at).key
    next(r for r in at.button_group if r.label == "Origen de la HRV").set_value(hrv.MANUAL_SOURCE).run()
    assert not at.exception, at.exception
    assert _slider(at).key != first and first.startswith("hrv_tramo_")
    at.text_area[0].set_value("800,-10,810,805,790").run()
    assert not at.exception, at.exception
    assert not [s for s in at.main.slider if s.label == "Tramo a medir (s)"]
    # Revisión de la rama (I1): un RR que no es positivo se rechaza en la entrada, como un «nan».
    assert "no es un número positivo" in " ".join(m.value for m in at.markdown)


@pytest.mark.parametrize("texto, cuantos", [("800,nan,810,805,790", "1 valor que no es"),
                                            ("inf,820,-inf,810,805", "2 valores que no son")])
def test_una_serie_manual_con_valores_no_finitos_dice_sin_dato_y_no_muestra_nan(canvases, texto, cuantos):
    at = _open()
    next(r for r in at.button_group if r.label == "Origen de la HRV").set_value(hrv.MANUAL_SOURCE).run()
    at.text_area[0].set_value(texto).run()
    assert not at.exception, at.exception
    page = " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])
    assert cuantos in page and "sin dato" in page.lower()
    assert "Vista Clínica" not in page and "data-value=" not in page and "¿Qué significa" not in page
    assert not at.expander
    assert not at.tabs and not at.button                       # ni lecturas ni «Guardar estado al gemelo»


# ── Revisión de la rama (I1, Art. I): un intervalo RR de 0 ms o negativo no existe ─────────────────────────────────
# Antes el lienzo decía «hay intervalos que no son números positivos», pero SDNN, RMSSD y pNN50 mostraban cifras, cinco
# ceros hacían reventar «Guardar estado al gemelo» (60000 / media NN) y un RR negativo escribía una FC negativa al UPS.
@pytest.mark.parametrize("texto, cuantos", [("800,0,810,805,790", "1 valor que no es un número positivo"),
                                            ("0,0,0,0,0", "5 valores que no son números positivos"),
                                            ("800,-10,810,-5,790", "2 valores que no son números positivos")])
def test_una_serie_manual_con_intervalos_no_positivos_dice_sin_dato_y_no_guarda(canvases, texto, cuantos):
    at = _open()
    next(r for r in at.button_group if r.label == "Origen de la HRV").set_value(hrv.MANUAL_SOURCE).run()
    at.text_area[0].set_value(texto).run()
    assert not at.exception, at.exception
    page = " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])
    assert cuantos in page and "sin dato" in page.lower() and "cero o negativo" in page
    assert "Vista Clínica" not in page and "data-value=" not in page and "¿Qué significa" not in page
    assert not at.tabs and not at.button                       # ni lecturas ni «Guardar estado al gemelo»
