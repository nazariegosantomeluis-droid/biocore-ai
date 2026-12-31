"""Instrumento primero (2026-12-23, `docs/evolution/10_INSTRUMENTO_PRIMERO.md`): la señal es lo primero de cada
laboratorio y los espacios tienen jerarquía. Estas pruebas fijan las piezas de interfaz; las medidas en pantalla (qué
parte de la primera pantalla ocupa la señal) se anotan en el §9 del diseño, medidas en un navegador."""

from __future__ import annotations

import re

import pytest

from app.utils import design_system as ds


@pytest.fixture
def global_css(monkeypatch):
    out: list = []
    monkeypatch.setattr(ds.st, "markdown", lambda body, **_kw: out.append(body))
    ds.inject_global_theme()
    return out[0]


def _rule(css: str, selector: str) -> str:
    """El cuerpo de la primera regla cuyo selector contiene `selector`."""
    m = re.search(re.escape(selector) + r"[^{]*\{([^}]*)\}", css)
    return m.group(1) if m else ""


# ── Tarea 1: el marco común ──────────────────────────────────────────────────────────────────────────────────────────


def test_global_css_hides_heading_anchors(global_css):
    assert "display: none" in _rule(global_css, '[data-testid="stHeaderActionElements"]')


def test_global_css_trims_the_empty_band_above_the_content(global_css):
    body = _rule(global_css, '[data-testid="stMainBlockContainer"]')
    m = re.search(r"padding-top:\s*(\d+)px", body)
    assert m, "el contenedor principal debe fijar su padding-top en px"
    assert int(m.group(1)) <= 64           # Streamlit trae 6rem (96 px) bajo una cabecera de 60 px



# ── Tarea 2: la tarjeta de métrica ───────────────────────────────────────────────────────────────────────────────────


def test_metric_card_value_and_detail_are_separate():
    data = ds.resolve_metric_card("Frecuencia respiratoria", "21.5 resp/min", provenance=ds.BADGES.MEASURED,
                                  citation="Count-orig: Schäfer 2008")
    html = ds.metric_card_to_html(data)
    assert "class='bc-metric-value'>21.5 resp/min<" in html
    detail = re.search(r"class='bc-metric-detail'>(.*)</div></div>", html).group(1)
    assert "Count-orig: Schäfer 2008" in detail
    # Lo que ya leen las pruebas y el exporte: la etiqueta en <strong> seguida de «: » y el borde izquierdo.
    assert "<strong>Frecuencia respiratoria</strong>: " in html
    assert re.search(r"<div class='biocore-metric'[^>]*border-left:4px solid [^;]+;[^>]*>.{0,20}Frecuencia", html)


def test_metric_card_css_hides_the_bare_colon(global_css):
    assert "font-size: 0" in _rule(global_css, ".biocore-metric")


# ── Tarea 3: los controles en cuadrícula ─────────────────────────────────────────────────────────────────────────────


def test_lab_controls_bar_is_a_grid(global_css):
    body = _rule(global_css, '[class*="st-key-bc_lab_controls"]:has(')
    assert "grid-template-columns" in body and "minmax(240px" in body


def test_wide_controls_span_the_whole_bar(global_css):
    for testid in ("stRadio", "stCaptionContainer", "stFileUploader", "stAlert", "stTextArea"):
        assert f':has([data-testid="{testid}"])' in global_css, testid
    assert "grid-column: 1 / -1" in global_css


# ── Tarea 4: el ECG en dos filas ─────────────────────────────────────────────────────────────────────────────────────


def _ecg(fs=500, seconds=10):
    from src.signals.ecg.dynamic_ecg_generator import DynamicECGGenerator
    return DynamicECGGenerator(fs=fs).generate(duration=seconds, hr=72), fs


def test_strip_two_rows_keeps_scale_ratio():
    from app.utils import ecg_paper
    sig, fs = _ecg()
    fig = ecg_paper.strip_figure(sig, fs, filter_label="x", rows=2)
    assert fig.layout.yaxis.scaleratio == ecg_paper.MM_PER_MV / ecg_paper.MM_PER_S
    lo, hi = fig.layout.xaxis.range
    assert hi - lo == pytest.approx(ecg_paper.STRIP_S / 2 + ecg_paper.LEAD_IN_S)


def test_strip_two_rows_has_two_calibration_pulses():
    from app.utils import ecg_paper
    sig, fs = _ecg()
    fig = ecg_paper.strip_figure(sig, fs, filter_label="x", rows=2)
    assert sum(1 for t in fig.data if t.name == "Calibración 1 mV") == 2
    # Los dos tramos juntos son los 10 s de la tira, sin huecos ni repeticiones.
    samples = sum(len(t.x) for t in fig.data if t.name != "Calibración 1 mV")
    assert samples == int(ecg_paper.STRIP_S * fs)


def test_strip_two_rows_doubles_height():
    from app.utils import ecg_paper
    sig, fs = _ecg()
    one = ecg_paper.strip_figure(sig, fs, filter_label="x").layout.height
    two = ecg_paper.strip_figure(sig, fs, filter_label="x", rows=2).layout.height
    assert two >= 1.8 * one


# ── Tarea 6: la variabilidad cardiaca con su señal ───────────────────────────────────────────────────────────────────


def test_hrv_page_draws_tachogram_first(monkeypatch):
    """La señal de la HRV va primero: la serie RR en el lienzo (fase 3; antes, una gráfica de Plotly)."""
    from types import SimpleNamespace

    from streamlit.testing.v1 import AppTest

    import app.shell.signal_canvas as sc

    drawn = []
    monkeypatch.setattr(sc, "_COMPONENT", lambda **kw: (drawn.append(kw["data"]), SimpleNamespace(tramo=None))[1])

    def _script():
        import app.main as m
        m.render_hrv_page()

    at = AppTest.from_function(_script)
    at.run(timeout=60)
    assert at.exception == [], at.exception
    assert at.tabs[0].label == "Serie RR"
    channel, = drawn[0]["channels"]
    assert channel["name"] == "Intervalo RR" and channel["unit"] == "ms"
    caption = " ".join(c.value for c in at.caption)
    n_peaks = int(re.search(r"(\d+) picos R detectados", caption).group(1))
    assert channel["n"] == n_peaks - 1                          # un intervalo por par de latidos consecutivos


# ── Tarea 7: los espacios con jerarquía ──────────────────────────────────────────────────────────────────────────────


def test_lab_thumbnails_only_for_real_recordings():
    from app.supermodules import hubs

    assert set(hubs.LAB_THUMBS) == {"ecg", "eeg", "respiratorio"}
    for url in hubs.LAB_THUMBS:
        svg = hubs.thumbnail_svg(url)
        assert svg.startswith("<svg") and "<polyline" in svg and ds.PALETTE.TRAZO in svg
        assert "Registro real" in hubs.thumbnail_caption(url)
    for url in ("emg", "hrv", "multisensor", "calculadoras", "no-existe"):
        assert hubs.thumbnail_svg(url) is None


def test_hub_rows_draw_icon_and_thumbnail_in_their_own_blocks():
    from streamlit.testing.v1 import AppTest

    def _script():
        from app.supermodules import hubs
        hubs.render_labs_hub()

    at = AppTest.from_function(_script)
    at.run(timeout=60)
    assert at.exception == [], at.exception
    blocks = [m.value for m in at.markdown]
    assert sum("bc-hub-thumb" in b for b in blocks) == 3
    # El ícono va en su caja (la imagen suelta dentro de un párrafo medía 28 px en una caja de 16 y tapaba el título).
    assert all("<div class='bc-hub-icon-box'>" in b for b in blocks if "bc-hub-icon" in b)


def test_hub_rows_css(global_css):
    bodies = re.findall(re.escape('[class*="st-key-bc_tile_"]') + r"\s*\{([^}]*)\}", global_css)
    assert any("grid-template-columns: 28px" in b for b in bodies)


# ── Tarea 8: Hoy ─────────────────────────────────────────────────────────────────────────────────────────────────────


def test_seal_word_is_read_once_and_drawn_once():
    """La palabra del sello se ve una vez y se lee una vez: desde los sellos v2 es texto real, sin imagen ni copia para
    el lector de pantalla (antes, con el SVG, se llegó a ver «No disponible No disponible»)."""
    from app.supermodules import ui_home

    html = ui_home.seal_html("Simulado")
    assert html.count("Simulado") == 1
    assert "bc-sr-only" not in html and "<img" not in html


def test_sr_only_css(global_css):
    body = _rule(global_css, ".bc-sr-only")
    assert "position: absolute" in body and "clip" in body


# ── Revisión final: una señal más corta que la tira ──────────────────────────────────────────────────────────────────


def test_strip_two_rows_with_a_short_signal_draws_no_empty_row():
    """Un CSV de 4 s no debe dibujar una segunda fila vacía rotulada «5–10 s»."""
    from app.utils import ecg_paper
    sig, fs = _ecg(seconds=4)
    fig = ecg_paper.strip_figure(sig, fs, filter_label="x", rows=2)
    assert sum(1 for t in fig.data if t.name == "Calibración 1 mV") == 1
    labels = " ".join(a.text for a in fig.layout.annotations)
    assert "5–10" not in labels


def test_strip_second_row_label_says_the_time_it_shows():
    from app.utils import ecg_paper
    sig, fs = _ecg(seconds=7)
    fig = ecg_paper.strip_figure(sig, fs, filter_label="x", rows=2)
    labels = " ".join(a.text for a in fig.layout.annotations)
    assert "5–7 s" in labels


# ── Identidad v2, revisión final: los enlaces se distinguen del texto ─────────────────────────────────────────────────
# En el v2 el color de enlace es la tinta y página y panel son blancos: un enlace se reconoce por su subrayado, un chip
# por su borde de control y la barra de un laboratorio por el anillo.

_CONTENT = f".st-key-{ds.CONTENT_KEY}"


def _decorations(css: str) -> dict:
    """selector → `text-decoration-line` de las reglas que subrayan o quitan el subrayado de un enlace en reposo."""
    out = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        m = re.search(r"text-decoration(?:-line)?:\s*(underline|none)", body)
        if not m:
            continue
        if m.group(1) == "underline":
            assert "text-underline-offset" in body, selectors
        for selector in selectors.split(","):
            if ":hover" not in selector:
                out[" ".join(selector.split())] = m.group(1)
    return out


def test_page_links_are_underlined_in_content_and_sidebar_footer(global_css):
    deco = _decorations(global_css)
    assert deco.get(f"{_CONTENT} a") == "underline"
    assert deco.get(".st-key-bc_sidebar_tools a") == "underline"
    body = _rule(global_css, f"{_CONTENT} a,")
    assert "text-underline-offset: 3px" in body
    # El `<a>` de `st.page_link` no trae color: sin fijarlo, la raya sale en el azul por omisión del navegador.
    assert f"text-decoration-color: {ds.PALETTE.ACCENT_ON_DARK}" in body


def test_menu_and_tile_links_are_not_underlined(global_css):
    deco = _decorations(global_css)
    assert deco.get(f'{_CONTENT} [class*="st-key-bc_tile_"] a') == "none"
    assert deco.get(f'{_CONTENT} [class*="st-key-bc_node"] a') == "none"          # ya son botones con borde
    underlined = [s for s, d in deco.items() if d == "underline"]
    assert not [s for s in underlined if "bc_menu" in s or "bc_tile_" in s], underlined


def test_quick_access_chips_have_a_control_border(global_css):
    body = _rule(global_css, '.st-key-bc_quick [data-testid="stPageLink"] a, ')
    assert f"border: 1px solid {ds.PALETTE.BORDE}" in body


def test_lab_controls_bar_reads_as_a_panel(global_css):
    bodies = re.findall(re.escape('[class*="st-key-bc_lab_controls"]') + r"\s*\{([^}]*)\}", global_css)
    assert any(f"box-shadow: {ds.RING}" in body for body in bodies), bodies
