"""Identidad v2, fase 3, tarea 7: la composición de los cinco laboratorios (docs/evolution/11_IDENTIDAD_V2.md §3.2
regla 1 y §3.5).

En cada laboratorio, de arriba abajo: el título con su sistema (el color del sistema siempre con su nombre escrito), la
fuente en un control segmentado nativo, la señal en el lienzo, el control del tramo con su fila de lecturas y, después,
lo plegado. Los títulos de las páginas (`spaces.PAGES`, el menú y el `url_path`) no cambian: el sistema va como palabra
arriba del título del encabezado.

A lo angosto, una señal densa no se recorta: el lienzo conserva un mínimo de píxeles por segundo y se desliza dentro de
su marco, y lo dice con palabras (`scroll_hint`)."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.utils import design_system as ds
from app.utils.design_system import (
    LAB_SECTION_AI, LAB_SECTION_HOW, LAB_SECTION_SIMULATE, LAB_SECTION_THEORY, SYSTEMS, SYSTEM_OF_PAGE,
)
from tests import emg_live_fake as F

MAIN = str(Path("app/main.py").resolve())
LAB_SECTIONS = {LAB_SECTION_HOW, LAB_SECTION_SIMULATE, LAB_SECTION_THEORY, LAB_SECTION_AI}
MARCA = "LIENZO-DE-PRUEBA"

# (url_path, título del encabezado (sin cambios), control de la fuente, sus opciones de siempre)
LABS = {
    "ecg": ("Laboratorio de ECG", "Origen del ECG",
            ["Simulación (sintética)", "CSV local", "Base de datos MIT-BIH", "Base de datos PTB-XL",
             "Hardware ESP32 en vivo", "Paciente activo (simulación a su FC)"]),
    "eeg": ("Laboratorio de EEG", "Origen de datos",
            ["Registro real: CAP n16 (vigilia, 30 s)", "Cargar EEG desde CSV", "Hardware EEG en vivo"]),
    "emg": ("Laboratorio de EMG", "Origen EMG", ["CSV", "Sensor en vivo (ESP32 + MyoWare)"]),
    "respiratorio": ("Laboratorio respiratorio", "Registro real", None),       # un registro: lista, no segmentado
    "hrv": ("Variabilidad de la frecuencia cardíaca (HRV)", "Origen de la HRV",
            ["Simulación: acoplamiento cardiopulmonar (ECG con RSA → picos R por TKEO)", "Serie RR manual"]),
}


@pytest.fixture
def lienzos(monkeypatch):
    """El lienzo falso deja una marca en su lugar de la página (para leer el orden) y guarda su especificación."""
    import streamlit as st

    drawn = []

    def fake(**kw):
        drawn.append((kw["key"], kw["data"]))
        st.markdown(f"{MARCA} {kw['key']}")
        return SimpleNamespace(tramo=None)

    monkeypatch.setattr(sc, "_COMPONENT", fake)
    return drawn


def _open(url, monkeypatch):
    if url == "emg":
        F.patch(monkeypatch)
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = url
    at.run()
    assert at.exception == [], at.exception
    if url == "emg":
        next(b for b in at.main.button_group if b.label == "Origen EMG").set_value(F_LIVE()).run()
        assert at.exception == [], at.exception
    return at


def F_LIVE():
    from app.supermodules.biosensors import emg as E
    return E.SOURCE_LABEL


def _walk(node):
    yield node
    for child in getattr(node, "children", {}).values():
        yield from _walk(child)


def _flat(at):
    """Los elementos de la página, en el orden en que se ven."""
    return list(_walk(at.main))


def _index(flat, pred, what):
    for i, node in enumerate(flat):
        try:
            if pred(node):
                return i
        except Exception:
            continue
    raise AssertionError(f"no está en la página: {what}")


def _is_md(node, needle):
    return getattr(node, "type", None) == "markdown" and needle in node.value


# ── El encabezado con su sistema ─────────────────────────────────────────────────────────────────────────────────────

def _header_html(monkeypatch, **kw):
    out = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_k: out.append(body))
    ds.render_module_header("Laboratorio de ECG", **kw)
    return out[0]


def test_el_encabezado_escribe_el_sistema_con_su_color_arriba_del_titulo(monkeypatch):
    html = _header_html(monkeypatch, system="corazon")
    s = SYSTEMS["corazon"]
    m = re.search(r"<span class='bc-module-sistema-nombre' style='[^']*color:\s*(#[0-9a-fA-F]{6})[^']*'>([^<]+)</span>",
                  html)
    assert m, html
    assert m.group(1).lower() == s.text.lower() and m.group(2) == s.name     # el color, con la palabra
    assert html.index(s.name) < html.index("<h1")                            # arriba del título
    assert ">Laboratorio de ECG</h1>" in html                                 # el título no cambia


def test_el_cuadrito_de_color_no_se_lee_y_sin_sistema_no_hay_linea(monkeypatch):
    html = _header_html(monkeypatch, system="cerebro")
    assert re.search(r"<span class='bc-module-sistema-color' aria-hidden='true'", html)
    assert "bc-module-sistema" not in _header_html(monkeypatch)


def test_un_sistema_desconocido_no_tira_la_pagina(monkeypatch):
    assert "bc-module-sistema" not in _header_html(monkeypatch, system="higado")


# ── Orden de cada laboratorio ────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url", list(LABS))
def test_orden_titulo_fuente_senal_lecturas_y_plegado(url, lienzos, monkeypatch):
    title, source_label, _options = LABS[url]
    system = SYSTEMS[SYSTEM_OF_PAGE[url]]
    at = _open(url, monkeypatch)
    flat = _flat(at)

    i_title = _index(flat, lambda n: _is_md(n, system.name) and _is_md(n, f">{title}</h1>")
                     and _is_md(n, f"color:{system.text}"), "título con su sistema")
    i_source = _index(flat, lambda n: getattr(n, "type", None) in ("button_group", "selectbox")
                      and n.label == source_label, "control de la fuente")
    i_canvas = _index(flat, lambda n: _is_md(n, MARCA), "lienzo")
    i_tramo = _index(flat, lambda n: getattr(n, "type", None) == "slider" and n.label == "Tramo a medir (s)",
                     "control del tramo")
    i_readings = _index(flat, lambda n: _is_md(n, "bc-tramo-fila") and _is_md(n, "Duración del tramo"),
                        "fila de lecturas")
    assert i_title < i_source < i_canvas < i_tramo < i_readings, (i_title, i_source, i_canvas, i_tramo, i_readings)

    folded = [i for i, n in enumerate(flat) if getattr(n, "type", None) == "expander"]
    assert [i for i in folded if i > i_readings], "sin nada plegado debajo de las lecturas"
    # Lo plegado de siempre («Cómo se calcula», «Simular», «Teoría», «Narración con IA») va después de la señal.
    lab_sections = [i for i in folded if flat[i].label in LAB_SECTIONS]
    assert all(i > i_readings for i in lab_sections), [flat[i].label for i in lab_sections]
    # Antes de la señal, ninguna gráfica ni lectura grande.
    before = flat[:i_canvas]
    assert not [n for n in before if getattr(n, "type", None) in ("plotly_chart", "metric", "dataframe")]
    assert not [n for n in before if _is_md(n, "<div class='biocore-metric'")]


# ── La fuente en un control segmentado nativo ───────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url", [u for u, v in LABS.items() if v[2] is not None])
def test_la_fuente_es_un_control_segmentado_con_las_mismas_opciones(url, lienzos, monkeypatch):
    _title, label, options = LABS[url]
    at = _open(url, monkeypatch)
    control = next(b for b in at.main.button_group if b.label == label)
    assert list(control.options) == options
    assert not [r for r in at.main.radio if r.label == label]           # ya no es un radio
    assert control.key == ("ecg_monitor_source" if url == "ecg" else None)   # la misma clave de siempre


def _firma(spec):
    """Lo que distingue una fuente de otra en lo dibujado: el título, la escala y cada canal con su número de muestras."""
    return (spec["caption"], spec["scale"]["label"], [(c["name"], c["n"]) for c in spec["channels"]])


@pytest.mark.parametrize("url", [u for u, v in LABS.items() if v[2] is not None])
def test_deseleccionar_la_fuente_no_la_deja_vacia(url, lienzos, monkeypatch):
    """`segmented_control` puede devolver None: la página sigue con la fuente de respaldo (la de omisión) y dibuja ESA
    fuente; con clave (ECG), el control también vuelve a mostrarla."""
    _title, label, options = LABS[url]
    at = _open(url, monkeypatch)
    control = next(b for b in at.main.button_group if b.label == label)
    initial = control.value
    antes = _firma(lienzos[-1][1])
    n = len(lienzos)
    if url == "emg":     # con el sensor en vivo la página nombra la placa (lo que no debe quedar después)
        assert "placa de prueba" in " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])
    control.set_value(None).run()
    assert at.exception == [], at.exception
    after = next(b for b in at.main.button_group if b.label == label)
    if url == "emg":
        # El respaldo del EMG es su primera opción, «CSV»: sin archivo no hay señal (lo dice) y no queda el sensor.
        assert initial == F_LIVE() and len(lienzos) == n
        texto = " ".join(m.value for m in at.markdown)
        assert "Carga un archivo CSV de EMG" in texto
        todo = texto + " ".join(c.value for c in at.caption)
        assert "placa de prueba" not in todo                            # nada del sensor en vivo
        return
    assert len(lienzos) > n and _firma(lienzos[-1][1]) == antes        # la misma fuente que al abrir
    if url == "ecg":
        assert after.value == initial                                    # el control muestra lo que se dibuja


def test_un_estado_vacio_se_corrige_antes_de_dibujar_el_control():
    def _script():
        import streamlit as st
        from app.instruments.base import source_control
        st.session_state["_vista"] = source_control(st.container(), "Origen", ["a", "b"], key="k", default="b")

    at = AppTest.from_function(_script)
    at.session_state["k"] = None
    at.run()
    assert at.exception == [], at.exception
    assert at.button_group(key="k").value == "b" and at.session_state["_vista"] == "b"
    at.session_state["k"] = "z"                         # una opción que no existe
    at.run()
    assert at.button_group(key="k").value == "b" and at.session_state["_vista"] == "b"


def test_respiracion_sigue_con_su_lista_de_registros(lienzos, monkeypatch):
    at = _open("respiratorio", monkeypatch)
    assert [s for s in at.main.selectbox if s.label == "Registro real"]
    assert not at.main.button_group


# ── A lo angosto: la señal densa se desliza dentro del lienzo y lo dice ─────────────────────────────────────────────

def _free(seconds, fs=100.0):
    return sc.CanvasChannel("C", np.sin(np.arange(int(seconds * fs)) / 7.0), fs, "µV")


def test_un_minimo_de_pixeles_por_segundo_hace_que_el_papel_se_deslice_y_lo_diga():
    spec = sc.canvas_spec([_free(30)], system="cerebro", scale=sc.CanvasScale(None, None, "µV"), caption="EEG",
                          width_px=1100, min_px_per_s=25)
    assert spec["min_width_px"] == pytest.approx(750)
    assert not spec["scrolls"]                                  # a 1100 px no hace falta
    assert "los 30 s completos" in spec["scroll_hint"] and "deslízalo" in spec["scroll_hint"]
    narrow = sc.canvas_spec([_free(30)], system="cerebro", scale=sc.CanvasScale(None, None, "µV"), caption="EEG",
                            width_px=358, min_px_per_s=25)
    assert narrow["scrolls"] and narrow["width"] == pytest.approx(750)
    # Ningún dato se pierde: las columnas siguen teniendo el mínimo y el máximo de todas las muestras.
    assert sum(1 for c in narrow["channels"][0]["columns"] if c) == 750


def test_sin_minimo_el_papel_sin_escala_se_comporta_como_antes():
    spec = sc.canvas_spec([_free(30)], system="cerebro", scale=sc.CanvasScale(None, None, "µV"), caption="EEG",
                          width_px=358)
    assert spec["min_width_px"] == sc.MIN_WIDTH_PX and not spec["scrolls"]


def test_el_papel_del_ecg_tambien_dice_que_se_desliza():
    from app.utils import ecg_paper as P

    fs = 500
    sig = np.zeros(10 * fs)
    spec = P.strip_canvas_spec(sig, fs, start_s=0.0, filter_label="sin filtro", width_px=358)
    assert spec["scrolls"] and "10 s" in spec["scroll_hint"]


@pytest.mark.parametrize("url,minimo", [("eeg", True), ("respiratorio", True), ("hrv", True), ("ecg", False),
                                        ("emg", False)])
def test_los_laboratorios_densos_piden_su_minimo(url, minimo, lienzos, monkeypatch):
    _open(url, monkeypatch)
    spec = lienzos[-1][1]
    if minimo:
        assert spec["min_width_px"] > sc.MIN_WIDTH_PX
        assert spec["min_width_px"] <= 1100                     # en escritorio no se desliza
    assert spec["scroll_hint"]


def test_el_js_muestra_el_aviso_solo_si_el_papel_no_cabe():
    assert "scroll_hint" in sc._JS and "bc-lienzo-desliza" in sc._JS


# ── La barra de controles a lo angosto ─────────────────────────────────────────────────────────────────────────────

def test_a_lo_angosto_los_deslizadores_van_de_dos_en_dos(monkeypatch):
    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    ds.inject_global_theme()
    css = "".join(out)
    blocks = [b for b in re.findall(r"@media \(max-width: 640px\) \{(.*?)\n            \}", css, re.S)
              if "st-key-bc_lab_controls" in b]
    assert blocks, "sin regla de la barra de controles para el celular"
    assert "minmax(140px" in blocks[0] and "grid-template-columns" in blocks[0]


@pytest.mark.parametrize("seconds,text", [(10.0, "10 s"), (29.97, "30 s"), (7.5, "7.5 s"), (239.13, "4 min"),
                                          (300.0, "5 min"), (210.0, "3.5 min")])
def test_el_aviso_dice_la_duracion_redondeada(seconds, text):
    assert sc.duration_text(seconds) == text
    assert f"los {text} completos" in sc.scroll_hint(seconds)


def test_el_aviso_de_la_hrv_no_dice_centesimas(lienzos, monkeypatch):
    _open("hrv", monkeypatch)
    hint = lienzos[-1][1]["scroll_hint"]
    assert re.search(r"los \d+(\.\d)? (s|min) completos", hint), hint
