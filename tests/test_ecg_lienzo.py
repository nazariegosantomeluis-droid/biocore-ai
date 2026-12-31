"""Identidad v2, fase 3, tarea 3: el ECG en el lienzo de señal (docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3, §5.4 y
§8.5).

`app.utils.ecg_paper.strip_canvas_spec` es la tira del Monitoreo en el lienzo con el contrato del papel ECG de siempre
(el de `strip_figure`): 25 mm/s y 10 mm/mV con los mismos píxeles por milímetro en los dos ejes, pulso de calibración de
1 mV y 5 mm al inicio, rótulo «25 mm/s · 10 mm/mV · muestras/s · filtro» [MCM] y el papel de Corazón. «Medir un tramo»
aplica al trozo las MISMAS funciones que a la tira: los latidos del detector TKEO y la FC de
`_measure_ecg_heart_rate_tkeo` (con su compuerta de 2 picos)."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.utils import ecg_paper as P
from app.utils.design_system import BADGES, PALETTE, SYSTEMS

MAIN = str(Path("app/main.py").resolve())


def _ecg(seconds=20, hr=72, fs=500):
    from src.signals.ecg.dynamic_ecg_generator import DynamicECGGenerator
    return DynamicECGGenerator(fs=fs).generate(duration=seconds, hr=hr), fs


def _spec(**kw):
    sig, fs = _ecg()
    kw.setdefault("filter_label", P.NO_FILTER_LABEL)
    return P.strip_canvas_spec(sig, fs, **kw), sig, fs


# ── La escala del papel (foco 4) ────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("width", [1100, 700, 390])
def test_004_s_y_01_mv_ocupan_los_mismos_pixeles(width):
    spec, _, _ = _spec(width_px=width)
    ch = spec["channels"][0]
    assert spec["scale"]["mm_per_s"] == P.MM_PER_S == 25.0
    assert spec["scale"]["mm_per_unit"] == P.MM_PER_MV == 10.0
    assert spec["fit"] == "uniforme"                                    # el JS reescala los dos ejes por igual
    px_004_s = spec["px_per_s"] * P.MINOR_S
    px_01_mv = ch["px_per_unit"] * P.MINOR_MV
    assert px_004_s == pytest.approx(px_01_mv) == pytest.approx(spec["px_per_mm"])
    assert spec["grid"]["minor_px"] == pytest.approx(spec["px_per_mm"])                  # 1 mm
    assert spec["grid"]["major_px"] == pytest.approx(5 * spec["px_per_mm"])              # 5 mm = 0.2 s = 0.5 mV
    assert spec["px_per_mm"] >= sc.MIN_PX_PER_MM


def test_a_390_px_el_papel_conserva_su_escala_y_se_desplaza_dentro():
    spec, _, _ = _spec(width_px=390)
    assert spec["px_per_mm"] == pytest.approx(sc.MIN_PX_PER_MM)
    assert spec["scrolls"] is True


# ── El pulso de calibración ─────────────────────────────────────────────────────────────────────────────────────────

def test_la_tira_empieza_con_un_pulso_de_1_mv_y_5_mm_antes_de_la_senal():
    spec, _, fs = _spec()
    ch = spec["channels"][0]
    assert ch["t0"] == pytest.approx(-P.LEAD_IN_S, abs=1 / fs)          # el pulso va antes de t = 0
    cal = spec["calibration"]
    assert cal["mv"] == P.CAL_MV == 1.0 and cal["width_s"] == pytest.approx(P.CAL_WIDTH_S) == pytest.approx(0.2)
    assert -P.LEAD_IN_S < cal["t_rise"] < cal["t_fall"] <= 0.0
    lead_in = [(t, c) for t, c in zip(ch["col_t"], ch["columns"]) if t < 0]
    top = [t for t, c in lead_in if c is not None and c[0] == pytest.approx(1.0) and c[1] == pytest.approx(1.0)]
    base = [t for t, c in lead_in if c is not None and c[1] == pytest.approx(0.0) and c[0] == pytest.approx(0.0)]
    assert top and base                                                   # meseta de 1 mV y línea de base en 0 mV
    column_s = 1 / spec["px_per_s"]
    assert max(top) - min(top) == pytest.approx(P.CAL_WIDTH_S, abs=2 * column_s)   # 0.2 s de ancho
    # En píxeles: 1 mV = 10 mm de alto y 0.2 s = 5 mm de ancho, con el mismo px/mm.
    assert P.CAL_MV * ch["px_per_unit"] == pytest.approx(10 * spec["px_per_mm"])
    assert P.CAL_WIDTH_S * spec["px_per_s"] == pytest.approx(5 * spec["px_per_mm"])
    assert "pulso de calibración de 1 mV" in spec["aria_label"]


def test_la_senal_dibujada_son_las_muestras_de_la_tira_con_la_linea_de_base_en_0_mv():
    spec, sig, fs = _spec(start_s=3.0)
    seg = P.strip_segment(sig, fs, 3.0)
    assert seg.size == int(P.STRIP_S * fs)
    assert np.array_equal(seg, sig[1500:1500 + 5000])                    # las mismas que tomaba strip_figure
    assert spec["t_end"] == pytest.approx(P.STRIP_S)
    assert spec["strip"]["start_s"] == pytest.approx(3.0)
    assert spec["strip"]["baseline"] == pytest.approx(float(np.median(seg)))
    ch = spec["channels"][0]
    drawn = [c for t, c in zip(ch["col_t"], ch["columns"]) if t >= 0 and c is not None]
    lo, hi = min(c[0] for c in drawn), max(c[1] for c in drawn)
    assert lo == pytest.approx(seg.min() - np.median(seg)) and hi == pytest.approx(seg.max() - np.median(seg))
    assert "segundos 3–13 del registro" in spec["caption"]


# ── El rótulo y el papel de Corazón ─────────────────────────────────────────────────────────────────────────────────

def test_rotulo_con_velocidad_ganancia_muestreo_y_filtro():
    spec, _, _ = _spec(filter_label=P.MONITOR_FILTER_LABEL)
    label = "25 mm/s · 10 mm/mV · 500 muestras/s · filtro de monitoreo 0.5–40 Hz, no diagnóstico [K2007]"
    assert spec["scale"]["label"] == label == P.scale_caption(500, P.MONITOR_FILTER_LABEL)
    assert label in spec["aria_label"]
    noted, _, _ = _spec(gain_note="unidades del archivo, no verificadas en mV")
    assert noted["scale"]["label"].startswith("25 mm/s · 10 mm por unidad (unidades del archivo")
    assert noted["channels"][0]["unit"] != "mV"                          # sin verificar, no se dice mV


def test_papel_de_corazon_con_su_nombre_y_la_senal_en_tinta():
    spec, _, _ = _spec()
    assert spec["system"] == "corazon" and spec["system_name"] == SYSTEMS["corazon"].name == "Corazón"
    assert spec["colors"]["paper"] == SYSTEMS["corazon"].paper
    assert spec["colors"]["grid_major"] == SYSTEMS["corazon"].grid_major
    assert spec["colors"]["grid_minor"] == SYSTEMS["corazon"].grid_minor
    assert spec["colors"]["ink"] == PALETTE.TRAZO
    assert spec["title"].startswith("Corazón · ")


def test_strip_figure_sigue_intacta():
    """Las 12 derivaciones y Hoy siguen en Plotly: `strip_figure` no cambia mientras algo la use."""
    sig, fs = _ecg(seconds=10)
    fig = P.strip_figure(sig, fs, filter_label="x", rows=2)
    assert fig.layout.yaxis.scaleratio == P.MM_PER_MV / P.MM_PER_S
    assert sum(1 for t in fig.data if t.name == "Calibración 1 mV") == 2


# ── Medir un tramo (foco 2 y 3) ─────────────────────────────────────────────────────────────────────────────────────

def _rows(strip, fs, tramo, analyzer=None):
    from app.instruments import ecg_trazo
    from clinical.ecg_analyzer import ECGAnalyzer

    return {r.label: r for r in ecg_trazo.tramo_rows(strip, fs, tramo, analyzer or ECGAnalyzer)}


def test_tramo_ecg():
    from app.instruments.ecg_trazo import _measure_ecg_heart_rate_tkeo
    from app.shell.tramo import segment
    from clinical.ecg_analyzer import ECGAnalyzer

    sig, fs = _ecg(seconds=10, hr=72)
    tramo = (2.0, 7.0)
    rows = _rows(sig, fs, tramo)
    trozo, _ = segment(sig, fs, tramo)
    assert rows["Duración del tramo"].value == "5.00" and rows["Duración del tramo"].badge == BADGES.MEASURED
    assert rows["Muestras que faltan"].value == "0"
    beats = len(ECGAnalyzer(fs=fs).detect_r_peaks_tkeo(trozo))            # el detector actual, dentro del tramo
    assert beats >= 5
    assert rows["Latidos en el tramo"].value == str(beats)
    assert rows["Latidos en el tramo"].badge == BADGES.MEASURED
    hr = _measure_ecg_heart_rate_tkeo(trozo, fs, ECGAnalyzer)               # la misma función que la tira completa
    assert rows["FC media del tramo"].value == f"{hr:.0f}" and rows["FC media del tramo"].unit == "lpm"
    assert round(hr) == 72


def test_tramo_con_un_latido_dice_sin_dato_con_el_motivo_del_detector():
    from app.shell.tramo import segment
    from clinical.ecg_analyzer import ECGAnalyzer

    sig, fs = _ecg(seconds=10, hr=60)
    for tramo in ((0.0, 0.9), (0.2, 0.8), (2.2, 2.8)):
        trozo, _ = segment(sig, fs, tramo)
        n = len(ECGAnalyzer(fs=fs).detect_r_peaks_tkeo(trozo))
        assert n < 2
        rows = _rows(sig, fs, tramo)
        assert rows["FC media del tramo"].value is None
        assert "menos de 2 picos R" in rows["FC media del tramo"].reason
        assert rows["Latidos en el tramo"].value == str(n)


def test_tramo_demasiado_corto_para_el_filtro_del_detector_dice_sin_dato():
    sig, fs = _ecg(seconds=10)
    rows = _rows(sig, fs, (1.0, 1.03))                                      # 15 muestras: menos que el filtro
    assert rows["Latidos en el tramo"].value is None and rows["FC media del tramo"].value is None
    assert "demasiado corto" in rows["Latidos en el tramo"].reason


class _NoLlamar:
    def __init__(self, fs):
        raise AssertionError("con un tramo vacío no se llama al detector")


def test_tramo_vacio_no_llama_al_detector():
    sig, fs = _ecg(seconds=10)
    for tramo in ((3.0, 3.0), (3.0001, 3.0009)):                                # a == b, o sin ninguna muestra dentro
        rows = _rows(sig, fs, tramo, analyzer=_NoLlamar)
        assert rows["Latidos en el tramo"].value is None and rows["FC media del tramo"].value is None
        assert "no tiene muestras" in rows["FC media del tramo"].reason


def test_sin_motor_ecg_el_tramo_dice_sin_dato():
    from app.instruments import ecg_trazo

    sig, fs = _ecg(seconds=10)
    rows = {r.label: r for r in ecg_trazo.tramo_rows(sig, fs, (1.0, 5.0), None)}
    assert rows["FC media del tramo"].value is None and "ECGAnalyzer" in rows["FC media del tramo"].reason
    assert rows["Duración del tramo"].value == "4.00"


# ── En la página (AppTest) ──────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def canvases(monkeypatch):
    """Registra cada especificación que el Monitoreo manda al lienzo y finge el arrastre (un evento de una ejecución)."""
    import streamlit as st

    drawn = []

    def fake(**kw):
        drawn.append((kw["key"], kw["data"]))
        return SimpleNamespace(tramo=st.session_state.pop("_arrastre", None))

    monkeypatch.setattr(sc, "_COMPONENT", fake)
    return drawn


def _open_ecg():
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = "ecg"
    at.run()
    assert at.exception == [], at.exception
    return at


def _tramo_slider(at):
    return next(s for s in at.main.slider if s.label == "Tramo a medir (s)")


def _text(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def _last_spec(drawn):
    return [d for k, d in drawn if k.endswith("ecg_monitor_lienzo")][-1]


def test_el_monitoreo_dibuja_la_tira_en_el_lienzo_y_no_en_plotly(canvases):
    at = _open_ecg()
    spec = _last_spec(canvases)
    assert spec["system"] == "corazon"
    assert "500 muestras/s" in spec["scale"]["label"] and spec["scale"]["label"].startswith("25 mm/s · 10 mm/mV")
    assert spec["t_end"] == pytest.approx(P.STRIP_S)
    import json
    strips = [f for f in (json.loads(e.proto.spec) for e in at.get("plotly_chart"))
              if 0 < sum(1 for t in f["data"] if t.get("name") == "Calibración 1 mV") <= 2]
    assert not strips, "la tira del Monitoreo ya no es una figura de Plotly (las 12 derivaciones sí)"
    assert _tramo_slider(at).value == (0.0, P.STRIP_S)
    assert "Latidos en el tramo" in _text(at) and "FC media del tramo" in _text(at)


def test_arrastrar_y_mover_el_control_dan_el_mismo_tramo_y_la_misma_medida(canvases):
    at = _open_ecg()
    at.session_state["_arrastre"] = [2.0, 6.0]
    at.run()
    assert at.exception == []
    assert _tramo_slider(at).value == (2.0, 6.0)
    assert _last_spec(canvases)["tramo"] == [2.0, 6.0]                      # el lienzo marca el mismo tramo
    por_arrastre = _text(at)
    _tramo_slider(at).set_value((0.0, 1.0)).run()
    assert _text(at) != por_arrastre
    _tramo_slider(at).set_value((2.0, 6.0)).run()
    assert _text(at) == por_arrastre


def test_cambiar_de_fuente_o_de_tira_no_arrastra_el_tramo(canvases):
    at = _open_ecg()
    _tramo_slider(at).set_value((1.0, 3.0)).run()
    assert _tramo_slider(at).value == (1.0, 3.0)
    next(r for r in at.main.button_group if r.key == "ecg_monitor_source").set_value("Base de datos MIT-BIH").run()
    assert at.exception == []
    assert _tramo_slider(at).value == (0.0, P.STRIP_S)                     # otra fuente: el registro entero
    next(r for r in at.main.button_group if r.key == "ecg_monitor_source").set_value("Simulación (sintética)").run()
    _tramo_slider(at).set_value((1.0, 3.0)).run()
    next(s for s in at.main.slider if s.key == "ecg_monitor_strip_start").set_value(5.0).run()
    assert _tramo_slider(at).value == (0.0, P.STRIP_S)                     # otra tira: también


def test_la_nota_de_los_bordes_va_en_como_se_calcula(canvases):
    from app.instruments.ecg_trazo import TRAMO_HOW

    at = _open_ecg()
    assert "latido cortado en el borde" in TRAMO_HOW
    assert "marcar uno que no lo es" in TRAMO_HOW      # medido: a 60 lpm, el tramo 2.1–2.9 s marca un pico a los 50 ms
    assert any(TRAMO_HOW in m.value for m in at.markdown)


def _station():
    from app.instruments import ecg_trazo
    from app.instruments.base import station_context

    ecg_trazo.render(station_context("e1"))


def test_en_una_estacion_el_lienzo_y_el_tramo_llevan_el_prefijo_y_nada_va_al_menu(canvases):
    at = AppTest.from_function(_station, default_timeout=240).run()
    assert not at.exception, at.exception
    assert [k for k, _ in canvases] and all(k.startswith("e1-u2-") for k, _ in canvases)   # «__» → «-u2-» (component_key)
    assert _tramo_slider(at).key.startswith("e1__ecg_tramo")
    assert not (at.sidebar.slider or at.sidebar.radio or at.sidebar.button_group)


def _station_real_component():
    import numpy as np
    import streamlit as st

    from app.shell.signal_canvas import render_signal_canvas
    from app.utils import ecg_paper

    spec = ecg_paper.strip_canvas_spec(np.zeros(5000), 500, filter_label=ecg_paper.NO_FILTER_LABEL)
    st.session_state["_t"] = render_signal_canvas(spec, key="e1__ecg_monitor_lienzo")
    st.write("fin")


def test_el_componente_real_acepta_las_claves_de_una_estacion():
    """Components v2 no admite «__» en la clave (su separador); las claves de una estación lo llevan."""
    from app.shell.signal_canvas import component_key

    assert component_key("e1__ecg_monitor_lienzo") == "e1-u2-ecg_monitor_lienzo"
    assert component_key("ecg_monitor_lienzo") == "ecg_monitor_lienzo"       # sin «__» ni «-», la misma
    keys = ["a__b", "a___b", "a-b", "a-u2-b", "a_b", "a-mb", "a__2b", "a-u22b"]
    escaped = [component_key(k) for k in keys]
    assert len(set(escaped)) == len(keys)                                     # inyectiva: nunca dos claves en una
    assert not any("__" in k for k in escaped)
    at = AppTest.from_function(_station_real_component, default_timeout=60).run()
    assert not at.exception, at.exception
    assert at.session_state["_t"] is None and any(m.value == "fin" for m in at.markdown)


def test_el_aviso_de_recorte_nombra_la_tira_y_no_el_registro(canvases):
    """El control del ECG recorre la tira que se ve (10 s de un registro de 20 s): arrastrar desde el pulso de
    calibración (antes de 0 s) recorta el tramo a la tira, y el aviso lo dice así (Art. I: la extensión del dato)."""
    at = _open_ecg()
    at.session_state["_arrastre"] = [-0.3, 2.0]
    at.run()
    assert at.exception == []
    assert _tramo_slider(at).value == (0.0, 2.0)
    aviso = next(c.value for c in at.caption if "se recortó" in c.value)
    assert "tira" in aviso and "del registro" not in aviso and "al registro" not in aviso
    assert aviso == "El tramo pedido se salía de la tira que se ve: se recortó a la tira que se ve (0 a 10 s)."
