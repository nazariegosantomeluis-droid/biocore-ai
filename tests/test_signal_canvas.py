"""Lienzo de señal (identidad v2, fase 3, tarea 1; docs/evolution/11_IDENTIDAD_V2.md §3.2 regla 3 y §5.4).

`app/shell/signal_canvas.py`: `canvas_spec` es pura (puntos reducidos por columna de píxel con su mínimo y su máximo,
huecos como `None`, papel del sistema, escala y `aria_label`) y `render_signal_canvas` monta el componente que solo
dibuja y devuelve el tramo arrastrado. Estas pruebas leen la especificación; el dibujo se revisa con una captura."""

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import app.shell.signal_canvas as sc
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec
from app.utils.design_system import PALETTE, SYSTEMS

ECG_SCALE = CanvasScale(mm_per_s=25.0, mm_per_unit=10.0, label="25 mm/s · 10 mm/mV · 500 muestras/s · sin filtro")
FREE_SCALE = CanvasScale(mm_per_s=None, mm_per_unit=None, label="µV, escala propia de cada canal")


def _finite_columns(channel):
    return [c for c in channel["columns"] if c is not None]


def test_envolvente_conserva_picos():
    fs = 1000.0
    values = np.zeros(10_000)                     # 10 s: muchas más muestras que columnas
    values[4321] = 1.7                            # un pico de UNA muestra
    values[7777] = -0.9                           # y un valle de una muestra
    spec = canvas_spec([CanvasChannel("II", values, fs, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="Derivación II", width_px=1100)
    ch = spec["channels"][0]
    assert len(ch["columns"]) <= 1100             # se redujo
    highs = [c[1] for c in _finite_columns(ch)]
    lows = [c[0] for c in _finite_columns(ch)]
    assert max(highs) == pytest.approx(1.7)       # el pico sobrevive
    assert min(lows) == pytest.approx(-0.9)
    # Cada columna trae su tiempo; el pico cae en la columna que contiene t = 4.321 s.
    i = int(np.argmax(highs))
    assert abs(ch["col_t"][i] - 4.321) < 10.0 / len(ch["columns"])


def test_pocas_muestras_no_inventan_columnas():
    values = np.sin(np.linspace(0, 6, 50))
    spec = canvas_spec([CanvasChannel("x", values, 5.0, "u")], system="respiracion", scale=FREE_SCALE,
                       caption="c", width_px=1100)
    ch = spec["channels"][0]
    assert len(ch["columns"]) == 50               # una columna por muestra, ninguna vacía ni rellenada
    assert all(c is not None and c[0] == c[1] for c in ch["columns"])


def test_huecos_no_se_unen():
    fs = 100.0
    values = np.sin(np.linspace(0, 20, 1000))     # 10 s, menos muestras que píxeles de 1100
    values[:30] = np.nan                          # al inicio
    values[400:450] = np.nan                      # en medio
    values[-25:] = np.nan                         # al final
    values[700] = np.nan                          # una muestra suelta
    spec = canvas_spec([CanvasChannel("C3", values, fs, "µV")], system="cerebro", scale=FREE_SCALE,
                       caption="EEG", width_px=1100)
    ch = spec["channels"][0]
    cols = ch["columns"]
    assert ch["missing"] == 30 + 50 + 25 + 1
    assert all(c is None for c in cols[:30])
    assert all(c is None for c in cols[400:450])
    assert all(c is None for c in cols[-25:])
    assert cols[700] is None
    assert cols[30] is not None and cols[399] is not None and cols[450] is not None
    # Ningún valor finito sale de la nada: cada columna con dato está dentro de los valores reales.
    finite = values[np.isfinite(values)]
    for c in _finite_columns(ch):
        assert finite.min() - 1e-12 <= c[0] <= c[1] <= finite.max() + 1e-12


def test_columnas_con_algun_nan_usan_las_muestras_finitas():
    fs = 1000.0
    values = np.ones(10_000)
    values[5000] = np.nan                         # un NaN dentro de una columna de ~9 muestras
    spec = canvas_spec([CanvasChannel("II", values, fs, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="II", width_px=1100)
    ch = spec["channels"][0]
    assert ch["missing"] == 1
    assert all(c == [1.0, 1.0] for c in ch["columns"])


def test_tramo_que_cruza_un_hueco_cuenta_las_muestras_faltantes():
    fs = 100.0
    values = np.zeros(1000)
    values[400:450] = np.nan
    spec = canvas_spec([CanvasChannel("x", values, fs, "u")], system="musculo", scale=FREE_SCALE,
                       caption="c", tramo=(3.5, 5.0))
    ch = spec["channels"][0]
    assert spec["tramo"] == [3.5, 5.0]
    assert ch["missing_in_tramo"] == 50
    assert "50 muestras faltan" in spec["aria_label"] or "faltan 50 muestras" in spec["aria_label"]


def test_ecg_mismos_pixeles_por_mm():
    fs = 500.0
    values = np.zeros(int(10 * fs))
    values[::250] = 1.2
    spec = canvas_spec([CanvasChannel("II", values, fs, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="II", width_px=1100)
    ch = spec["channels"][0]
    px_mm = spec["px_per_mm"]
    assert px_mm == pytest.approx(1100 / (10 * 25.0))
    # 0.04 s en horizontal y 0.1 mV en vertical ocupan los mismos píxeles (1 mm).
    assert spec["px_per_s"] * 0.04 == pytest.approx(ch["px_per_unit"] * 0.1)
    assert spec["px_per_s"] * 0.04 == pytest.approx(px_mm)
    # Cuadrícula en milímetros reales: 1 mm y 5 mm.
    assert spec["grid"]["minor_px"] == pytest.approx(px_mm)
    assert spec["grid"]["major_px"] == pytest.approx(5 * px_mm)
    # El carril mide un número entero de cuadros de 5 mm y el 0 mV cae sobre una línea gruesa.
    lane_mm = ch["lane_height"] / px_mm
    assert lane_mm == pytest.approx(round(lane_mm / 5) * 5)
    zero_y = ch["y_ref"] + ch["v_ref"] * ch["px_per_unit"]          # y del valor 0
    offset_mm = (zero_y - ch["lane_top"]) / px_mm
    assert offset_mm == pytest.approx(round(offset_mm / 5) * 5)
    assert 0 < offset_mm < lane_mm
    # Lo dibujado cabe en su carril.
    for c in _finite_columns(ch):
        for v in c:
            y = ch["y_ref"] - (v - ch["v_ref"]) * ch["px_per_unit"]
            assert ch["lane_top"] <= y <= ch["lane_top"] + ch["lane_height"]
    # Otro ancho: la proporción no cambia.
    narrow = canvas_spec([CanvasChannel("II", values, fs, "mV")], system="corazon", scale=ECG_SCALE,
                         caption="II", width_px=600)
    assert narrow["px_per_s"] / 25.0 == pytest.approx(narrow["channels"][0]["px_per_unit"] / 10.0)


def test_sin_escala_la_cuadricula_es_del_papel_y_la_escala_se_declara():
    spec = canvas_spec([CanvasChannel("C3", np.sin(np.arange(2560) / 10), 256.0, "µV")], system="cerebro",
                       scale=FREE_SCALE, caption="EEG")
    assert spec["px_per_mm"] is None
    assert spec["grid"]["major_px"] == pytest.approx(5 * spec["grid"]["minor_px"])
    assert FREE_SCALE.label in spec["scale"]["label"]


def test_colores_del_sistema_con_su_nombre():
    for key, system in SYSTEMS.items():
        spec = canvas_spec([CanvasChannel("x", np.zeros(100), 10.0, "u")], system=key, scale=FREE_SCALE,
                           caption="Señal")
        colors = spec["colors"]
        assert colors["paper"] == system.paper
        assert colors["grid_major"] == system.grid_major
        assert colors["grid_minor"] == system.grid_minor
        assert colors["label"] == system.text
        assert colors["ink"] == PALETTE.TRAZO             # la señal en tinta (regla 3)
        assert spec["system_name"] == system.name          # el color siempre con su nombre (regla 1)
        assert spec["title"].startswith(system.name)
        assert system.name in spec["aria_label"]
        palette_values = {v for k, v in vars(PALETTE).items() if k.isupper() and isinstance(v, str)}
        system_values = {system.strong, system.text, system.grid_major, system.grid_minor, system.paper}
        assert set(colors.values()) <= palette_values | system_values
    with pytest.raises(ValueError):
        canvas_spec([CanvasChannel("x", np.zeros(10), 10.0, "u")], system="rinon", scale=FREE_SCALE, caption="c")


def test_aria_label_dice_canal_duracion_escala():
    channels = [CanvasChannel(n, np.zeros(2560), 256.0, "µV") for n in ("Fp1", "C3", "O1")]
    spec = canvas_spec(channels, system="cerebro", scale=FREE_SCALE, caption="EEG CAP n16")
    label = spec["aria_label"]
    for name in ("Fp1", "C3", "O1"):
        assert name in label
    assert "10 s" in label
    assert FREE_SCALE.label in label
    assert "sin tramo marcado" in label
    marked = canvas_spec(channels, system="cerebro", scale=FREE_SCALE, caption="EEG", tramo=(2.0, 4.5))
    assert "tramo de 2 s a 4.5 s" in marked["aria_label"]


def test_tramo_se_recorta_al_registro():
    spec = canvas_spec([CanvasChannel("x", np.zeros(100), 10.0, "u", t0=1.0)], system="corazon",
                       scale=FREE_SCALE, caption="c", tramo=(-3.0, 20.0))
    assert spec["t_start"] == 1.0 and spec["t_end"] == 11.0
    assert spec["tramo"] == [1.0, 11.0]


def _two_canvases():
    import numpy as np
    import streamlit as st

    from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas

    scale = CanvasScale(None, None, "escala propia")
    a = canvas_spec([CanvasChannel("a", np.zeros(200), 20.0, "u")], system="corazon", scale=scale, caption="A")
    b = canvas_spec([CanvasChannel("b", np.ones(200), 20.0, "u")], system="cerebro", scale=scale, caption="B")
    st.session_state["_tramo_a"] = render_signal_canvas(a, key="lienzo_a")
    st.session_state["_tramo_b"] = render_signal_canvas(b, key="lienzo_b")
    st.write("fin")


def test_se_monta_dos_veces_en_una_pagina():
    at = AppTest.from_function(_two_canvases, default_timeout=60).run()
    assert not at.exception, at.exception
    assert at.session_state["_tramo_a"] is None
    assert at.session_state["_tramo_b"] is None
    assert any(m.value == "fin" for m in at.markdown)


def test_el_tramo_del_componente_se_limpia_en_python(monkeypatch):
    from types import SimpleNamespace

    from app.shell import signal_canvas as sc

    spec = canvas_spec([CanvasChannel("x", np.zeros(100), 10.0, "u")], system="corazon", scale=FREE_SCALE,
                       caption="c")
    for raw, expected in (([7.0, 2.0], (2.0, 7.0)), ([-5, 3], (0.0, 3.0)), ([3, 3], None), (None, None),
                          (["a", 1], None), ([1.0, float("nan")], None)):
        monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: SimpleNamespace(tramo=raw))
        assert sc.render_signal_canvas(spec, key="k") == expected


# ── Ronda 2 (revisión del 2026-12-25): legible a 390 px, tramo a la resolución de la muestra, papel neutro ──────────

def test_ecg_respeta_el_minimo_de_px_por_mm_y_se_desplaza_dentro():
    from app.shell.signal_canvas import MIN_PX_PER_MM

    assert MIN_PX_PER_MM >= 3.0
    values = np.zeros(5000)
    narrow = canvas_spec([CanvasChannel("II", values, 500.0, "mV")], system="corazon", scale=ECG_SCALE,
                         caption="II", width_px=300)
    assert narrow["px_per_mm"] == pytest.approx(MIN_PX_PER_MM)
    assert narrow["min_px_per_mm"] == pytest.approx(MIN_PX_PER_MM)
    assert narrow["width"] == pytest.approx(10 * 25.0 * MIN_PX_PER_MM)
    assert narrow["width"] > 300 and narrow["scrolls"] is True
    ch = narrow["channels"][0]
    assert narrow["px_per_s"] / 25.0 == pytest.approx(ch["px_per_unit"] / 10.0)    # misma escala en los dos ejes
    wide = canvas_spec([CanvasChannel("II", values, 500.0, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="II", width_px=1100)
    assert wide["scrolls"] is False and wide["width"] == pytest.approx(1100)


def test_sin_escala_cada_canal_tiene_alto_minimo_que_no_depende_del_ancho():
    from app.shell.signal_canvas import MIN_CHANNEL_HEIGHT_PX

    chans = [CanvasChannel(n, np.sin(np.arange(2560) / 9), 256.0, "µV") for n in ("Fp1", "C3")]
    for width in (300, 1100):
        spec = canvas_spec(chans, system="cerebro", scale=FREE_SCALE, caption="EEG", width_px=width)
        # La señal ocupa su alto mínimo; el carril suma la cabecera y el pie de los rótulos (revisión de la rama, I2).
        assert all(c["data_height"] == pytest.approx(MIN_CHANNEL_HEIGHT_PX) for c in spec["channels"])
        assert all(c["lane_height"] == pytest.approx(c["header_px"] + MIN_CHANNEL_HEIGHT_PX + c["footer_px"])
                   for c in spec["channels"])
        assert spec["height"] == pytest.approx(sum(c["lane_height"] for c in spec["channels"]))
        assert spec["scrolls"] is False


def test_rotulos_en_px_css_y_desplazamiento_dentro_del_lienzo():
    from app.shell import signal_canvas as sc

    spec = canvas_spec([CanvasChannel("x", np.zeros(100), 10.0, "u")], system="corazon", scale=FREE_SCALE,
                       caption="c")
    assert spec["label_font_px"] >= 12
    # El JS dibuja en píxeles CSS (viewBox = tamaño en pantalla) y toma el tamaño de letra de la especificación.
    assert "label_font_px" in sc._JS and "ResizeObserver" in sc._JS
    assert "overflow-x: auto" in sc._CSS


def test_el_tramo_arrastrado_se_redondea_a_la_muestra(monkeypatch):
    from types import SimpleNamespace

    from app.shell import signal_canvas as sc

    spec = canvas_spec([CanvasChannel("x", np.zeros(100), 10.0, "u", t0=0.05)], system="corazon",
                       scale=FREE_SCALE, caption="c")
    monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: SimpleNamespace(tramo=[0.1712, 2.9871]))
    a, b = sc.render_signal_canvas(spec, key="k")
    assert a == pytest.approx(0.15) and b == pytest.approx(2.95)     # múltiplos de 1/fs desde t0
    # Con dos canales manda la resolución más fina.
    two = canvas_spec([CanvasChannel("a", np.zeros(100), 10.0, "u"), CanvasChannel("b", np.zeros(1000), 100.0, "u")],
                      system="corazon", scale=FREE_SCALE, caption="c")
    monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: SimpleNamespace(tramo=[0.1712, 2.9871]))
    assert sc.render_signal_canvas(two, key="k") == (pytest.approx(0.17), pytest.approx(2.99))


def test_papel_neutro_sin_sistema():
    spec = canvas_spec([CanvasChannel("RR", np.ones(300), 4.0, "ms")], system=None, scale=FREE_SCALE,
                       caption="Variabilidad cardiaca")
    colors = spec["colors"]
    assert colors["paper"] == PALETTE.BACKGROUND
    assert colors["grid_major"] == PALETTE.BORDE           # ≥3:1, como la de 5 mm de cada sistema
    assert colors["grid_minor"] == PALETTE.GRID
    assert colors["ink"] == PALETTE.TRAZO
    assert spec["system"] is None and spec["system_name"] is None
    assert spec["title"] == "Variabilidad cardiaca"
    for system in SYSTEMS.values():
        assert system.name not in spec["aria_label"]
        assert not ({system.strong, system.text, system.grid_major, system.grid_minor, system.paper}
                    & set(colors.values()))


# ── Ronda 3 (revisión de la tarea): un hueco más corto que una columna tampoco se une ─────────────────────────────

def _joined_pairs(ch):
    """Pares de columnas consecutivas que el JS une con una línea (misma regla que `tracePath`)."""
    partial = set(ch["partial"])
    cols = ch["columns"]
    return {(i, i + 1) for i in range(len(cols) - 1)
            if cols[i] is not None and cols[i + 1] is not None and i not in partial and i + 1 not in partial}


def test_hueco_corto_a_1000_muestras_por_segundo_nunca_queda_unido():
    from app.shell import signal_canvas as sc

    fs = 1000.0
    values = np.sin(np.arange(10_000) / 30.0)
    values[5000:5010] = np.nan                    # 10 muestras: ≈ una columna de ≈ 9 muestras a 110 px/s
    spec = canvas_spec([CanvasChannel("II", values, fs, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="II", width_px=1100)
    ch = spec["channels"][0]
    n, ncols = values.size, len(ch["columns"])
    edges = (np.arange(ncols + 1) * n) // ncols
    gap_cols = {int(np.searchsorted(edges, i, side="right") - 1) for i in range(5000, 5010)}
    for c in gap_cols:                            # cada columna con una muestra que falta: hueco o parcial
        assert ch["columns"][c] is None or c in ch["partial"]
    joined = _joined_pairs(ch)
    for c in gap_cols:
        assert (c - 1, c) not in joined and (c, c + 1) not in joined
    assert ch["partial"], "el hueco de 10 muestras cae en columnas parciales"
    assert "partial" in sc._JS and "isPartial" in sc._JS
    assert "dibujadas como hueco" in spec["aria_label"]


def test_columnas_parciales_y_huecos_completos_no_se_confunden():
    values = np.zeros(1000)
    values[400:450] = np.nan                      # una muestra por columna: huecos completos, ninguna parcial
    spec = canvas_spec([CanvasChannel("x", values, 100.0, "u")], system="musculo", scale=FREE_SCALE, caption="c")
    assert spec["channels"][0]["partial"] == []


def test_el_tramo_queda_dentro_de_la_rejilla_tras_recortar(monkeypatch):
    from types import SimpleNamespace

    from app.shell import signal_canvas as sc

    # Dos canales: el más fino (100 muestras/s) empieza en 0.006 y el registro en 0. Redondear al más cercano llevaría
    # el inicio a -0.004, el segundo recorte lo dejaría en 0 (fuera de la rejilla); hacia dentro queda en 0.006.
    two = canvas_spec([CanvasChannel("a", np.zeros(100), 10.0, "u", t0=0.0),
                       CanvasChannel("b", np.zeros(999), 100.0, "u", t0=0.006)],
                      system="corazon", scale=FREE_SCALE, caption="c")
    monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: SimpleNamespace(tramo=[-1.0, 50.0]))
    a, b = sc.render_signal_canvas(two, key="k")
    assert a == pytest.approx(0.006) and b == pytest.approx(9.996)
    for t in (a, b):
        k = (t - 0.006) * 100
        assert k == pytest.approx(round(k))
    assert two["t_start"] <= a < b <= two["t_end"]


def test_la_letra_sale_del_kit():
    from app.shell import signal_canvas as sc
    from app.utils.design_system import TYPE, type_css

    assert type_css("cuerpo-lamina") in sc._CSS and type_css("leyenda") in sc._CSS
    assert sc.LABEL_FONT_PX == TYPE["leyenda"].size_px


# ── Rango dibujado de cada canal sin escala (tarea 4: la amplitud se sigue leyendo) ─────────────────────────────────

def test_cada_canal_sin_escala_dice_el_rango_dibujado_con_su_unidad():
    a = np.array([-52.349, 0.0, np.nan, 61.21] * 50)
    b = np.array([1234.4, 2500.0] * 100)                       # sin notación científica; el 0 queda fuera del rango
    c = np.array([0.00123456, 0.002] * 100)
    spec = canvas_spec([CanvasChannel("C3", a, 100.0, "µV"), CanvasChannel("R", b, 100.0, "cuentas"),
                        CanvasChannel("x", c, 100.0, "")], system="cerebro", scale=FREE_SCALE, caption="EEG")
    ra, rb, rc = (ch["range"] for ch in spec["channels"])
    assert ra["min"] == pytest.approx(-52.349) and ra["max"] == pytest.approx(61.21)   # las muestras, sin el aire
    assert (ra["max_label"], ra["min_label"], ra["zero"]) == ("máx 61.2 µV", "mín -52.3 µV", True)
    assert (rb["max_label"], rb["min_label"], rb["zero"]) == ("máx 2500 cuentas", "mín 1230 cuentas", False)
    assert (rc["max_label"], rc["min_label"]) == ("máx 0.002", "mín 0.00123")
    assert "C3 de -52.3 a 61.2 µV" in spec["aria_label"]
    assert "R de 1230 a 2500 cuentas" in spec["aria_label"]


def test_un_canal_solo_de_huecos_dice_sin_dato_en_vez_de_un_rango():
    spec = canvas_spec([CanvasChannel("C3", np.full(200, np.nan), 100.0, "µV"),
                        CanvasChannel("C4", np.zeros(200), 100.0, "µV")], system="cerebro", scale=FREE_SCALE,
                       caption="EEG")
    gap, flat = spec["channels"]
    assert gap["range"] == {"text": "sin dato"}                 # nunca el -1 a 1 con que se reserva el carril
    assert "C3 sin dato" in spec["aria_label"]
    assert flat["range"]["max_label"] == "máx 0 µV" and flat["range"]["min_label"] == "mín 0 µV"


def test_con_escala_del_papel_no_se_agrega_rango():
    spec = canvas_spec([CanvasChannel("II", np.sin(np.arange(1000.0)), 500.0, "mV")], system="corazon",
                       scale=ECG_SCALE, caption="II")
    assert spec["channels"][0]["range"] is None
    assert "Rango dibujado" not in spec["aria_label"]


# ── Marcas y línea de referencia (fase 3, tarea 5) ──────────────────────────────────────────────────────────────────

def _con_marcas(**kw):
    values = np.array([0.0, 1.0, 0.0, -1.0, 0.0, 2.0, 0.0, -1.0, 0.0, 0.0])
    ch = sc.CanvasChannel("Filtrada", values, 2.0, "mV", **kw)
    return sc.canvas_spec([ch], system="respiracion", scale=sc.CanvasScale(None, None, "mV"), caption="Prueba")


def test_sin_marcas_ni_referencia_no_cambia_nada():
    spec = _con_marcas()
    ch = spec["channels"][0]
    assert ch["marks"] == [] and ch["hline"] is None
    assert "sobre la señal" not in spec["aria_label"] and "referencia" not in spec["aria_label"]


def test_las_marcas_van_sobre_la_senal_y_se_dicen_con_palabras():
    spec = _con_marcas(marks=(0.5, 2.5, 99.0))
    ch = spec["channels"][0]
    assert ch["marks"] == [[0.5, 1.0], [2.5, 2.0]]              # la de fuera del registro no se dibuja
    assert "Filtrada: 2 marcas sobre la señal" in spec["aria_label"]


def test_una_marca_en_un_hueco_no_inventa_un_valor():
    values = np.array([0.0, np.nan, 1.0, 0.0])
    spec = sc.canvas_spec([sc.CanvasChannel("x", values, 1.0, "", marks=(1.0,))], system="respiracion",
                          scale=sc.CanvasScale(None, None, "s"), caption="c")
    assert spec["channels"][0]["marks"] == [[1.0, None]]


def test_la_referencia_entra_en_el_carril_y_en_el_rotulo_accesible():
    spec = _con_marcas(hline=(5.0, "umbral de prueba"))
    ch = spec["channels"][0]
    assert ch["hline"] == {"value": 5.0, "label": "umbral de prueba"}
    y = (ch["y_ref"] - (5.0 - ch["v_ref"]) * ch["px_per_unit"])
    assert ch["lane_top"] <= y <= ch["lane_top"] + ch["lane_height"]
    assert ch["range"]["max"] == 2.0                            # el rango escrito sigue siendo el de las muestras
    assert "Filtrada: línea punteada de referencia en 5 mV, umbral de prueba" in spec["aria_label"]


def test_una_referencia_que_no_es_un_numero_no_se_dibuja():
    assert _con_marcas(hline=(float("nan"), "umbral"))["channels"][0]["hline"] is None


def test_el_js_dibuja_las_marcas_y_la_referencia():
    assert "ch.marks" in sc._JS and "ch.hline" in sc._JS and "stroke-dasharray" in sc._JS


def test_el_rotulo_de_la_referencia_va_en_la_cabecera_del_canal():
    """A 390 px un fondo opaco sobre la línea tapaba la señal: el rótulo va junto al nombre del canal."""
    assert "ch.hline.label" in sc._JS and "drawReferenceLabel" not in sc._JS


# ── Tarea 6: un canal con tiempos explícitos (la serie RR no tiene muestreo uniforme) ────────────────────────────────

def _timed(values, times, **kw):
    ch = CanvasChannel("RR", np.array(values, float), None, "ms", times=np.array(times, float), **kw)
    return canvas_spec([ch], system=None, scale=FREE_SCALE, caption="c", width_px=1000)


def test_la_cuadricula_neutra_gruesa_contrasta_tres_a_uno():
    from app.utils.design_system import contrast_ratio

    spec = _timed([1, 2], [1.0, 2.0])
    assert contrast_ratio(spec["colors"]["grid_major"], spec["colors"]["paper"]) >= 3.0
    assert spec["colors"]["grid_minor"] == PALETTE.GRID


def test_cada_valor_va_en_su_propio_tiempo():
    spec = _timed([800, 900, 700], [0.8, 1.7, 9.0], end=10.0)
    ch, = spec["channels"]
    assert ch["col_t"] == [0.8, 1.7, 9.0] and ch["columns"] == [[800, 800], [900, 900], [700, 700]]
    assert ch["fs"] is None and ch["missing"] == 0                    # las columnas sin puntos no son huecos
    assert spec["t_start"] == 0.0 and spec["duration_s"] == 10.0


def test_sin_fin_declarado_el_registro_termina_en_el_ultimo_tiempo():
    assert _timed([1, 2], [1.0, 4.0])["t_end"] == 4.0


def test_la_envolvente_con_tiempos_reune_los_puntos_de_cada_columna():
    times = [0.0, 0.0001, 0.0002, 5.0, 10.0]
    ch, = _timed([1, 9, -3, 2, 4], times)["channels"]
    assert ch["columns"] == [[-3, 9], [2, 2], [4, 4]]
    assert ch["col_t"] == pytest.approx([0.0001, 5.0, 10.0])


def test_un_valor_que_falta_con_tiempos_es_un_hueco_y_se_cuenta_en_su_tramo():
    spec = _timed([800, np.nan, np.inf, 810], [1.0, 2.0, 3.0, 4.0], end=5.0)
    ch, = spec["channels"]
    assert ch["columns"] == [[800, 800], None, None, [810, 810]] and ch["missing"] == 2
    ch2, = canvas_spec([CanvasChannel("RR", np.array([800, np.nan, 810.0]), None, "ms",
                                      times=np.array([1.0, 2.0, 3.0]))], system=None, scale=FREE_SCALE,
                       caption="c", tramo=(2.0, 2.5))["channels"]
    assert ch2["missing_in_tramo"] == 1


@pytest.mark.parametrize("times, end", [([2.0, 1.0], None), ([1.0, np.nan], None), ([1.0], None), ([1.0, 2.0], 1.5),
                                        ([-1.0, 2.0], None)])
def test_tiempos_que_no_sirven_se_rechazan(times, end):
    with pytest.raises(ValueError):
        _timed([1, 2], times, end=end)


def test_el_arrastre_sobre_un_canal_con_tiempos_se_redondea_a_la_centesima(monkeypatch):
    from types import SimpleNamespace

    spec = _timed([1, 2], [1.0, 4.0], end=4.01)
    monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: SimpleNamespace(tramo=[1.23456, 9.0]))
    assert sc.render_signal_canvas(spec, key="k") == (1.23, 4.01)


# ── Revisión de la rama ─────────────────────────────────────────────────────────────────────────────────────────────

def _y(ch, v):
    return ch["y_ref"] - (v - ch["v_ref"]) * ch["px_per_unit"]


def test_sin_escala_los_rotulos_tienen_su_banda_y_ningun_dato_cae_en_ella():
    """I2: el nombre y el máximo van en una cabecera y el mínimo en un pie, reservados dentro del carril: ninguna
    columna de la señal, marca ni referencia se dibuja ahí (antes el rótulo opaco tapaba el inicio de la onda)."""
    from app.shell.signal_canvas import LABEL_FONT_PX

    rng = np.random.default_rng(3)
    a = rng.normal(0, 40, 3000)
    b = np.sin(np.arange(3000) / 7.0)
    b[100:140] = np.nan
    chans = [CanvasChannel("Fp1", a, 100.0, "µV"),
             CanvasChannel("Filtrada", b, 100.0, "u", marks=(1.0, 1.2, 12.0), hline=(0.4, "umbral"))]
    spec = canvas_spec(chans, system="cerebro", scale=FREE_SCALE, caption="EEG", width_px=390)
    for ch in spec["channels"]:
        assert ch["header_px"] >= 2 * LABEL_FONT_PX + 4          # dos líneas: el nombre y el máximo
        assert ch["footer_px"] >= LABEL_FONT_PX + 4              # una línea: el mínimo
        assert ch["data_top"] == pytest.approx(ch["lane_top"] + ch["header_px"])
        top, bottom = ch["data_top"], ch["data_top"] + ch["data_height"]
        assert bottom == pytest.approx(ch["lane_top"] + ch["lane_height"] - ch["footer_px"])
        ys = [_y(ch, v) for c in ch["columns"] if c is not None for v in c]
        ys += [_y(ch, v) for _, v in ch["marks"] if v is not None]
        if ch["hline"]:
            ys.append(_y(ch, ch["hline"]["value"]))
        assert ys and all(top - 1e-6 <= y <= bottom + 1e-6 for y in ys)


def test_con_escala_del_papel_no_hay_bandas_de_rotulos():
    spec = canvas_spec([CanvasChannel("II", np.sin(np.arange(1000.0)), 500.0, "mV")], system="corazon",
                       scale=ECG_SCALE, caption="II")
    ch = spec["channels"][0]
    assert ch["header_px"] == 0 and ch["footer_px"] == 0 and ch["data_top"] == ch["lane_top"]


def test_los_rotulos_van_debajo_de_la_senal_y_siguen_al_papel_al_deslizarlo():
    """I2: los rótulos se dibujan ANTES que el trazo (nunca encima de la señal) y, cuando el papel se desliza dentro de
    su marco, su grupo se traslada lo mismo que el desplazamiento: siguen a la vista en el borde izquierdo."""
    js = sc._JS
    assert js.index("svg.appendChild(labels)") < js.index("d: tracePath(ch, spec")
    assert "frame.scrollLeft" in js and "'scroll'" in js
    assert "drawRange(labels" in js


def test_cada_ejecucion_limpia_la_anterior():
    """M2: Streamlit 1.69 solo llama a la limpieza al desmontar; cada repetición dejaba un ResizeObserver sobre un marco
    que ya no estaba. La limpieza vive en la raíz y se llama al empezar cada ejecución."""
    js = sc._JS
    start = js.index("export default function")
    assert "root.__bcLimpiar" in js
    assert start < js.index("root.__bcLimpiar()") < js.index("root.textContent = ''", start)
    assert "observer.disconnect()" in js and "removeEventListener('scroll'" in js


def test_el_marco_que_se_desliza_se_alcanza_con_el_teclado():
    """M3: el marco que se desliza recibe el foco (tabindex 0), es una región y dice qué contiene."""
    spec = canvas_spec([CanvasChannel("II", np.zeros(5000), 500.0, "mV")], system="corazon", scale=ECG_SCALE,
                       caption="Derivación II")
    assert spec["frame_label"].startswith("Papel de la señal: Corazón · Derivación II")
    js = sc._JS
    assert "setAttribute('tabindex', '0')" in js and "setAttribute('role', 'region')" in js
    assert "spec.frame_label" in js


def test_el_arrastre_es_un_evento_de_una_sola_vez():
    """El contrato del arrastre: `setTriggerValue` (llega a Python en una sola ejecución), nunca `setStateValue` (que
    se quedaría puesto y volvería a imponerse sobre el control en cada repetición)."""
    assert "setTriggerValue('tramo'" in sc._JS
    assert "setStateValue" not in sc._JS
