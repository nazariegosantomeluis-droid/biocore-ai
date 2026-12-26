"""«Medir un tramo» (identidad v2, fase 3, tarea 2; docs/evolution/11_IDENTIDAD_V2.md §8.5).

`app/shell/tramo.py`: el control del tramo (la vía accesible, la única en pantallas táctiles), el trozo de señal
[a, b) con sus muestras que faltan y la fila de lecturas con su sello. El arrastre del lienzo se finge sustituyendo el
componente: un arrastre es un evento (llega en una sola ejecución), como `setTriggerValue`."""

from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec
from app.shell.tramo import segment, segment_by_time


def _lab():
    import numpy as np
    import streamlit as st

    from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas
    from app.shell.tramo import filas_base, render_tramo, segment, tramo_control, tramo_vigente

    fs, dur = st.session_state.get("_fs", 100.0), st.session_state.get("_dur", 10.0)
    values = np.arange(int(dur * fs), dtype=float)
    values[250:260] = np.nan
    scale = CanvasScale(mm_per_s=None, mm_per_unit=None, label="u")
    spec = canvas_spec([CanvasChannel("x", values, fs, "u")], system=None, scale=scale, caption="c",
                       tramo=tramo_vigente("medir", dur))
    st.session_state["_dibujado"] = spec["tramo"]
    arrastre = render_signal_canvas(spec, key="lienzo")
    a, b = tramo_control(dur, key="medir", canvas_tramo=arrastre)
    trozo, faltan = segment(values, fs, (a, b))
    st.session_state["_medida"] = (a, b, int(trozo.size), faltan)
    render_tramo(filas_base((a, b), faltan), key="filas")
    st.text_input("Después", key="despues")


@pytest.fixture
def lab(monkeypatch):
    import streamlit as st

    monkeypatch.setattr(sc, "_COMPONENT",
                        lambda **kw: SimpleNamespace(tramo=st.session_state.pop("_arrastre", None)))
    at = AppTest.from_function(_lab, default_timeout=60).run()
    assert not at.exception
    return at


def _drag(at, a, b):
    at.session_state["_arrastre"] = [a, b]
    at.run()
    assert not at.exception


def _text(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption])


def test_sin_tocar_nada_el_tramo_es_todo_el_registro_y_no_se_sombrea(lab):
    assert lab.slider[0].label == "Tramo a medir (s)"
    assert lab.slider[0].value == (0.0, 10.0)
    assert lab.session_state["_medida"] == (0.0, 10.0, 1000, 10)
    assert lab.session_state["_dibujado"] is None


def test_el_lienzo_y_el_control_dan_el_mismo_tramo(lab):
    lab.text_input[0].set_value("se queda").run()
    _drag(lab, 2.0, 4.0)
    assert lab.slider[0].value == (2.0, 4.0)                   # el control muestra lo arrastrado
    assert lab.session_state["_medida"] == (2.0, 4.0, 200, 10)
    assert lab.session_state["_dibujado"] == [2.0, 4.0]        # y el lienzo dibuja ese mismo tramo
    assert lab.text_input[0].value == "se queda"               # la repetición no borra lo de más abajo
    por_arrastre = lab.session_state["_medida"]

    lab.slider[0].set_value((1.0, 3.0)).run()                  # mover el control manda sobre lo arrastrado antes
    assert lab.session_state["_medida"] == (1.0, 3.0, 200, 10)
    assert lab.session_state["_dibujado"] == [1.0, 3.0]

    lab.slider[0].set_value((2.0, 4.0)).run()                  # el mismo tramo por el control: la misma medida
    assert lab.session_state["_medida"] == por_arrastre

    lab.slider[0].set_value((5.0, 6.0)).run()
    _drag(lab, 2.0, 4.0)                                       # repetir el mismo arrastre vuelve a contar
    assert lab.slider[0].value == (2.0, 4.0)
    assert lab.session_state["_medida"] == por_arrastre


def test_el_arrastre_fuera_de_la_rejilla_del_control_se_conserva_exacto(lab):
    _drag(lab, 1.234, 5.678)                                   # el lienzo redondea a la muestra (0.01 s aquí)
    assert lab.slider[0].value == (1.23, 5.68)
    assert lab.session_state["_medida"][:2] == (1.23, 5.68)


def test_tramo_fuera_de_rango_se_recorta_y_se_dice(lab):
    assert "se recortó" not in _text(lab)
    lab.slider[0].set_value((2.0, 9.0)).run()
    lab.session_state["_dur"] = 5.0                            # el registro ahora es más corto
    lab.run()
    assert lab.slider[0].value == (2.0, 5.0)
    assert lab.session_state["_medida"][:2] == (2.0, 5.0)
    assert "se recortó al registro (0 a 5 s)" in _text(lab)
    lab.run()
    assert "se recortó" in _text(lab)                          # sigue dicho mientras sea el tramo recortado
    lab.slider[0].set_value((1.0, 2.0)).run()
    assert "se recortó" not in _text(lab)

    lab.slider[0].set_value((3.0, 4.0)).run()
    lab.session_state["_dur"] = 2.0                            # el tramo queda entero fuera: todo el registro
    lab.run()
    assert lab.slider[0].value == (0.0, 2.0)
    assert "se recortó al registro (0 a 2 s)" in _text(lab)


def _control_con_arrastre_fuera():
    import streamlit as st

    from app.shell.tramo import tramo_control

    llega = st.session_state.pop("_llega", None)
    st.session_state["_t"] = tramo_control(10.0, key="m", canvas_tramo=llega)


def test_arrastre_fuera_de_rango_se_recorta_y_se_dice():
    at = AppTest.from_function(_control_con_arrastre_fuera, default_timeout=60).run()
    at.session_state["_llega"] = (-1.0, 50.0)
    at.run()
    assert not at.exception
    assert at.session_state["_t"] == (0.0, 10.0)
    assert "se recortó al registro (0 a 10 s)" in _text(at)


def test_segmento_cuenta_huecos():
    fs = 10.0
    values = np.arange(100, dtype=float)
    values[:3] = np.nan                  # al principio
    values[50:55] = np.nan               # en medio
    values[-2:] = np.nan                 # al final

    trozo, faltan = segment(values, fs, (0.0, 10.0))
    assert (trozo.size, faltan) == (100, 10)
    assert int(np.isnan(trozo).sum()) == 10                    # no se rellenan
    trozo, faltan = segment(values, fs, (5.2, 6.0))
    assert (trozo.size, faltan) == (8, 3)
    trozo, faltan = segment(values, fs, (1.0, 2.0))            # [a, b): la muestra de b queda fuera
    assert trozo.tolist() == list(range(10, 20)) and faltan == 0
    trozo, faltan = segment(values, fs, (101.0, 102.0), t0=100.0)
    assert trozo.tolist() == list(range(10, 20))
    trozo, faltan = segment(values, fs, (3.0, 3.0))
    assert (trozo.size, faltan) == (0, 0)
    trozo, faltan = segment(values, fs, (-5.0, 0.5))           # antes del registro no hay muestras que falten
    assert (trozo.size, faltan) == (5, 3)


def test_segmento_cuenta_lo_mismo_que_el_lienzo():
    fs = 360.0
    values = np.sin(np.linspace(0, 30, 3600))
    values[100:137] = np.nan
    values[1000] = np.nan
    spec = canvas_spec([CanvasChannel("II", values, fs, "mV")], system=None,
                       scale=CanvasScale(None, None, "mV"), caption="c", tramo=(0.3, 2.7777777778))
    assert segment(values, fs, spec["tramo"])[1] == spec["channels"][0]["missing_in_tramo"]


def test_segmento_cuenta_como_faltante_toda_muestra_no_finita():
    values = np.array([1.0, np.nan, np.inf, -np.inf, 2.0])
    trozo, faltan = segment(values, 1.0, (0.0, 5.0))
    assert faltan == 3 and trozo.size == 5
    spec = canvas_spec([CanvasChannel("x", values, 1.0, "u")], system=None, scale=CanvasScale(None, None, "u"),
                       caption="c", tramo=(0.0, 5.0))
    assert spec["channels"][0]["missing_in_tramo"] == faltan


def test_segmento_por_tiempos_toma_los_que_caen_en_el_tramo():
    values, times = np.array([1.0, np.inf, 3.0, 4.0]), np.array([1.0, 2.0, 3.0, 4.0])
    trozo, faltan = segment_by_time(values, times, (2.0, 4.0))          # [a, b)
    assert trozo.tolist() == [np.inf, 3.0] and faltan == 1


def _filas():
    from app.shell.tramo import TramoRow, filas_base, render_tramo

    render_tramo(list(filas_base((1.0, 3.5), 4)) + [
        TramoRow("FC media", None, "lpm", "Cálculo directo", "hacen falta al menos 2 latidos"),
        TramoRow("RMS", "0.12", "mV", "Cálculo directo", None),
        TramoRow("Raro <x>", "1 < 2", "", "Cálculo directo", None),
    ], key="filas")


def test_fila_sin_dato_dice_el_motivo():
    at = AppTest.from_function(_filas, default_timeout=60).run()
    assert not at.exception
    html = _text(at)
    assert "Sin dato: falta FC media — hacen falta al menos 2 latidos" in html
    assert "Duración del tramo" in html and "2.50" in html
    assert "Muestras que faltan" in html and ">4<" in html
    assert "0.12" in html and "mV" in html
    # Cada valor con su sello en palabras; la fila sin dato no lleva sello.
    assert html.count("class='bc-seal") == 4
    fila = [f for f in html.split("<div class='bc-tramo-fila'") if "FC media" in f][0]
    assert "bc-seal" not in fila and "lpm" not in fila
    assert "Raro &lt;x&gt;" in html and "1 &lt; 2" in html


def _control_de_una_parte():
    import streamlit as st

    from app.shell.tramo import tramo_control

    llega = st.session_state.pop("_llega", None)
    st.session_state["_t"] = tramo_control(10.0, key="m", canvas_tramo=llega, ambito="la tira que se ve")


def test_el_aviso_nombra_el_ambito_del_control():
    """Si el control recorre solo una parte (la tira del ECG), el aviso de recorte nombra esa parte, no el registro."""
    at = AppTest.from_function(_control_de_una_parte, default_timeout=60).run()
    at.session_state["_llega"] = (-0.3, 2.0)
    at.run()
    assert not at.exception
    assert at.session_state["_t"] == (0.0, 2.0)
    assert "se salía de la tira que se ve: se recortó a la tira que se ve (0 a 10 s)" in _text(at)
    assert "registro" not in _text(at)


# ── Revisión de la rama ─────────────────────────────────────────────────────────────────────────────────────────────

def test_un_arrastre_se_redondea_hacia_dentro_a_la_rejilla_del_control(monkeypatch):
    """M5: el lienzo redondea a la muestra (1/256 s aquí) y el control va de 0.01 en 0.01 s. El tramo adoptado se
    redondea HACIA DENTRO a la rejilla del control: el control muestra exactamente lo que se mide, y las flechas del
    teclado siguen en la rejilla después de un arrastre."""
    import streamlit as st

    monkeypatch.setattr(sc, "_COMPONENT",
                        lambda **kw: SimpleNamespace(tramo=st.session_state.pop("_arrastre", None)))
    at = AppTest.from_function(_lab, default_timeout=60)
    at.session_state["_fs"] = 256.0
    at.run()
    _drag(at, 1.234, 5.678)                    # a la muestra: 1.234375 y 5.6796875
    assert at.slider[0].value == (1.24, 5.67)
    assert at.session_state["_medida"][:2] == (1.24, 5.67)
    assert at.session_state["_dibujado"] == [1.24, 5.67]
    _drag(at, 3.0, 50.0)                       # el final del registro se queda en su final
    assert at.slider[0].value == (3.0, 10.0)


def _fila_con_cita():
    from app.shell.tramo import TramoRow, render_tramo

    render_tramo([TramoRow("RMS", "0.12", "mV", "Validado por fuente", None,
                           citation="RMS: el valor recomendado [DL1997] (tema A5)")], key="filas")


def test_una_fila_validada_por_fuente_lleva_su_cita():
    """M4: como la tarjeta de la página, el sello con la cita corta y, debajo, la cita completa."""
    from app.utils.design_system import seal_html

    at = AppTest.from_function(_fila_con_cita, default_timeout=60).run()
    assert not at.exception
    html = _text(at)
    assert seal_html("Validado por fuente", "RMS: el valor recomendado [DL1997] (tema A5)") in html
    assert "RMS: el valor recomendado [DL1997] (tema A5)" in html
