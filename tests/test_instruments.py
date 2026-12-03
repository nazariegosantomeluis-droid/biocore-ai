"""T2 (2026-11-18): los laboratorios se vuelven instrumentos que una estación de la ruta puede montar.

Contrato (`app/instruments/base.py`): un `InstrumentContext` dice con qué prefijo se nombran las claves de los widgets
y dónde van los controles. En la página de siempre (`PAGE`) todo queda igual: mismas claves y controles en el menú
lateral. En una estación (`station_context`), las claves llevan el prefijo de la estación y los controles van en la
página, nunca en el menú lateral: así el mismo instrumento se puede montar dos veces sin chocar."""

from streamlit.testing.v1 import AppTest

from app.utils import ai_session as S


def test_page_usa_claves_de_siempre():
    from app.instruments.base import PAGE

    assert PAGE.k("hrv_lab_save_to_ups") == "hrv_lab_save_to_ups"
    assert PAGE.mode == "libre" and PAGE.controls is None


def _station_script():
    import streamlit as st

    from app.instruments.base import station_context

    ctx = station_context("corazon_e2")
    st.session_state["_clave"] = ctx.k("sel")
    st.session_state["_modo"] = ctx.mode
    ctx.panel.selectbox("Fuente", ["a", "b"], key=ctx.k("sel"))


def test_station_prefija_claves():
    at = AppTest.from_function(_station_script, default_timeout=60).run()
    assert not at.exception, at.exception
    assert at.session_state["_clave"] == "corazon_e2__sel"
    assert at.session_state["_modo"] == "estacion"


def test_station_controles_fuera_del_menu():
    at = AppTest.from_function(_station_script, default_timeout=60).run()
    assert not at.exception, at.exception
    assert len(at.sidebar.selectbox) == 0
    assert [s.key for s in at.main.selectbox] == ["corazon_e2__sel"]


def _two_narrators():
    from app.instruments.base import station_context
    from app.instruments.common import render_findings_narrator

    for prefix in ("e1", "e2"):
        render_findings_narrator("HRV", [("SDNN", "50 ms", "x")], ctx=station_context(prefix))


def test_narrador_se_monta_dos_veces_sin_choque():
    at = AppTest.from_function(_two_narrators, default_timeout=60)
    at.session_state[S.SESSION_KEY] = "sk-ant-prueba"
    at.run()
    assert not at.exception, at.exception
    assert sorted(b.key for b in at.button if "Explicar" in b.label) == [
        "e1__findings_narrator_HRV", "e2__findings_narrator_HRV"]


def test_main_reexporta_los_auxiliares():
    """Las pruebas viejas los importan de `app.main`: siguen ahí, y son los mismos objetos."""
    import app.main as main
    from app.instruments import common

    assert main.render_metric_explained is common.render_metric_explained
    assert main.render_findings_narrator is common.render_findings_narrator


# --------------------------------------------------------------------------------------------- Task 2: variabilidad
def _hrv_stations(save_in=None):
    """Los instrumentos de HRV montados dos veces, como dos estaciones de una misma página."""
    import streamlit as st

    from app.instruments import hrv
    from app.instruments.base import station_context

    for prefix in ("e1", "e2"):
        ctx = station_context(prefix)
        series = hrv.rr_source(ctx)
        assert series is not None
        t = hrv.tiempo(ctx, series)
        hrv.frecuencia(ctx, series)
        hrv.rsa(ctx, series)
        hrv.no_lineal(ctx, series)
        saved = hrv.guardar(ctx, series, t.values["sdnn"], t.values["mean_nn"])
        st.session_state[f"_t_{prefix}"] = dict(t.values)
        if saved.saved_snapshot_id:
            st.session_state[f"_saved_{prefix}"] = saved.saved_snapshot_id


def _short_stations(at):
    for prefix in ("e1", "e2"):          # 60 s de simulación por estación: la prueba no necesita 240
        at.session_state[f"{prefix}__hrv_duration"] = 60
    return at


def test_hrv_dos_montajes_en_una_pagina():
    at = _short_stations(AppTest.from_function(_hrv_stations, default_timeout=240)).run()
    assert not at.exception, at.exception
    assert set(at.session_state["_t_e1"]) == {"sdnn", "rmssd", "pnn50", "mean_nn"}
    keys = [b.key for b in at.button]
    assert "e1__hrv_lab_save_to_ups" in keys and "e2__hrv_lab_save_to_ups" in keys


def test_hrv_estacion_sin_menu_lateral():
    at = _short_stations(AppTest.from_function(_hrv_stations, default_timeout=240)).run()
    assert not at.exception, at.exception
    assert len(at.sidebar.slider) == 0 and len(at.sidebar.radio) == 0 and len(at.sidebar.caption) == 0
    assert {s.key for s in at.main.slider} >= {"e1__hrv_duration", "e2__hrv_duration", "e1__hrv_hr_base"}


def test_hrv_estacion_movida_no_mueve_la_otra():
    at = _short_stations(AppTest.from_function(_hrv_stations, default_timeout=240)).run()
    next(s for s in at.main.slider if s.key == "e2__hrv_amplitude").set_value(12).run()
    assert not at.exception, at.exception
    amp = {s.key: s.value for s in at.main.slider if s.key.endswith("__hrv_amplitude")}
    assert amp == {"e1__hrv_amplitude": 5, "e2__hrv_amplitude": 12}


def test_hrv_estacion_guarda_al_paciente():
    from app.utils.patient_session import get_shared_ups_engine
    from domain.physiology.state import make_session_factory
    from domain.physiology.state.models import ValueRecord

    at = _short_stations(AppTest.from_function(_hrv_stations, default_timeout=240)).run()
    next(b for b in at.button if b.key == "e2__hrv_lab_save_to_ups").click().run()
    assert not at.exception, at.exception
    snapshot_id = at.session_state["_saved_e2"]
    assert "_saved_e1" not in at.session_state
    with make_session_factory(get_shared_ups_engine())() as session:
        rows = session.query(ValueRecord).filter_by(snapshot_id=snapshot_id, descriptor="heart_rate").all()
        assert len(rows) == 1 and rows[0].source_detail.startswith("hrv_lab:sdnn_desde_serie_rr:fuente=")


# ------------------------------------------------------------------------------------------ Task 3: trazo del ECG
def _ecg_stations():
    import streamlit as st

    from app.instruments import ecg_trazo
    from app.instruments.base import station_context

    for prefix in ("e1", "e2"):
        trace = ecg_trazo.render(station_context(prefix))
        st.session_state[f"_hr_{prefix}"] = None if trace is None else trace.values.get("hr")
        if trace is not None and trace.saved_snapshot_id:
            st.session_state[f"_saved_{prefix}"] = trace.saved_snapshot_id


def _ecg_at():
    return AppTest.from_function(_ecg_stations, default_timeout=240)


def test_ecg_dos_montajes_en_una_pagina():
    at = _ecg_at().run()
    assert not at.exception, at.exception
    assert {r.key for r in at.main.radio} == {"e1__ecg_monitor_source", "e2__ecg_monitor_source"}
    assert at.session_state["_hr_e1"] is not None and at.session_state["_hr_e2"] is not None   # la demo mide su FC


def test_ecg_estacion_sin_menu_lateral_ni_placa_en_vivo():
    at = _ecg_at().run()
    assert not at.exception, at.exception
    sb = at.sidebar
    assert not (sb.radio or sb.slider or sb.selectbox or sb.button or sb.caption or sb.info or sb.warning)
    for radio in at.main.radio:
        assert "Hardware ESP32 en vivo" not in radio.options
        assert "Simulación (sintética)" in radio.options and "Paciente activo (simulación a su FC)" in radio.options


def test_ecg_estacion_movida_no_mueve_la_otra():
    at = _ecg_at().run()
    next(s for s in at.main.slider if s.key == "e2__ecg_demo_hr").set_value(130).run()
    assert not at.exception, at.exception
    assert round(at.session_state["_hr_e2"]) == 130 and round(at.session_state["_hr_e1"]) == 72


def _value_rows():
    from app.utils.patient_session import get_shared_ups_engine
    from domain.physiology.state import make_session_factory
    from domain.physiology.state.models import ValueRecord

    with make_session_factory(get_shared_ups_engine())() as session:
        return session.query(ValueRecord).count()


def test_ecg_estacion_no_guarda_demo():
    """La compuerta de siempre en una estación: la demo no ofrece guardar (y no escribe nada); un caso clínico sí, y
    solo escribe la estación cuyo botón se pulsó."""
    at = _ecg_at().run()
    assert not at.exception, at.exception
    assert not [b for b in at.button if b.key and b.key.endswith("ecg_lab_save_to_ups")]
    assert any("Fuente simulada -- nunca escribe" in i.value for i in at.info)          # antes «Fuente demo» (2026-11-19)

    before = _value_rows()
    at.radio(key="e1__ecg_monitor_source").set_value("Caso clínico (61 disponibles)").run()
    assert not at.exception, at.exception
    assert _value_rows() == before
    at.button(key="e1__ecg_lab_save_to_ups").click().run()
    assert not at.exception, at.exception
    assert "_saved_e2" not in at.session_state
    if "_saved_e1" in at.session_state:          # la compuerta clínica puede declinar el caso; si escribe, es de e1
        assert _value_rows() > before
    else:
        assert any("Escritura declinada" in w.value for w in at.warning)


def test_monitoreo_avisa_una_sola_vez_si_faltan_los_modulos_src():
    """Revisión final de la T2: la página volvía a importar los módulos de `src` tras el instrumento y, sin ellos, el
    aviso salía dos veces (antes de la T2, una)."""
    def _script():
        import streamlit as st

        import app.instruments.ecg_trazo as E
        import app.main as m

        def fake():
            st.warning("SRC-FALTA")
            return {}, False

        original = E.safe_import_src_modules       # los módulos se comparten entre pruebas: se restaura siempre
        E.safe_import_src_modules = m.safe_import_src_modules = fake
        try:
            m.render_ecg_monitor_page()
        finally:
            E.safe_import_src_modules = m.safe_import_src_modules = original

    at = AppTest.from_function(_script, default_timeout=240).run()
    assert not at.exception, at.exception
    assert [w.value for w in at.warning].count("SRC-FALTA") == 1


# --------------------------------------------------------------------------- T3, Task 1: detalles menores de la T2
def test_contexto_de_estacion_sin_prefijo_falla():
    """Sin prefijo, `auto_key` deja los widgets sin clave y dos montajes chocarían: el contrato lo impide."""
    import pytest

    from app.instruments.base import MODE_STATION, InstrumentContext

    with pytest.raises(ValueError):
        InstrumentContext(mode=MODE_STATION)


def _hrv_without_plotly(fail_after_bands=False):
    import streamlit as st

    from app.instruments import hrv
    from app.instruments.base import station_context

    rr = hrv.RRSeries(rr_ms=__import__("numpy").array([800.0, 820, 790, 810, 805, 815, 795, 800] * 10),
                      source="Serie RR manual")
    saved = (hrv.PLOTLY_OK, hrv.st.write)
    hrv.PLOTLY_OK = False
    if fail_after_bands:
        def boom(*a, **k):
            raise ValueError("falla al dibujar")
        hrv.st.write = boom
    try:
        for prefix in ("e1", "e2"):
            st.session_state[f"_bands_{prefix}"] = hrv.frecuencia(station_context(prefix), rr).values
    finally:
        hrv.PLOTLY_OK, hrv.st.write = saved


def test_respaldo_sin_plotly_se_monta_dos_veces():
    at = AppTest.from_function(_hrv_without_plotly, default_timeout=120).run()
    assert not at.exception, at.exception
    assert set(at.session_state["_bands_e2"]) == {"lf", "hf"}


def test_frecuencia_conserva_las_bandas_si_falla_despues():
    at = AppTest.from_function(_hrv_without_plotly, kwargs={"fail_after_bands": True}, default_timeout=120).run()
    assert not at.exception, at.exception
    assert set(at.session_state["_bands_e1"]) == {"lf", "hf"}


def test_ecg_estacion_con_el_paciente_activo_no_guarda():
    from app.engines.digital_twin_organism import DigitalTwinOrganism
    from app.utils.patient_session import get_shared_ups_engine
    from app.utils.physiological_state import persist_current_state
    from domain.physiology.state import create_patient, make_session_factory

    organism = DigitalTwinOrganism()
    organism.update_from_sensors({"ecg": {"heart_rate": 90.0}})
    with make_session_factory(get_shared_ups_engine())() as session:
        pid = create_patient(session, display_name="estación")
        persist_current_state(session, organism, pid, source_detail="twin_visual:prueba_t3")
    at = _ecg_at()
    at.session_state["twin_shell_ups_patient_id"] = pid
    at.run()
    assert not at.exception, at.exception
    assert at.radio(key="e1__ecg_monitor_source").value == "Paciente activo (simulación a su FC)"
    assert not [b for b in at.button if b.key and b.key.endswith("ecg_lab_save_to_ups")]
    assert any("guardarla no añadiría" in i.value for i in at.info)


# ------------------------------------------------------------------ T3, Task 2: «¿Qué pasa si…?» como instrumento
def _what_if_page_and_station():
    from app.instruments.base import PAGE, station_context
    from app.supermodules import what_if as W

    W.render_what_if_page(PAGE)
    W.render_what_if_page(station_context("ruta"), cases=tuple(c for c in W.CASES if c.scenario == "healthy"))


def test_what_if_filtra_los_casos():
    at = AppTest.from_function(_what_if_page_and_station, default_timeout=120).run()
    assert not at.exception, at.exception
    assert at.selectbox(key="ruta__what_if_case").options == ["sano_fc_50", "sano_fc_120"] or \
        len(at.selectbox(key="ruta__what_if_case").options) == 2
    assert len(at.selectbox(key="what_if_case").options) == 4


def test_what_if_en_estacion_no_comparte_estado_con_la_pagina():
    at = AppTest.from_function(_what_if_page_and_station, default_timeout=120).run()
    for r in [r for r in at.radio if r.key and r.key.startswith("ruta__what_if_pred_")]:
        r.set_value("sube")
    at.run()
    at.button(key="ruta__what_if_send_sano_fc_50").click().run()
    assert not at.exception, at.exception
    assert at.session_state["ruta__what_if_state"]["submitted"] is True
    assert at.session_state["what_if_state"]["submitted"] is False          # la página no se enteró
    assert len(at.session_state["session_learning_log"]) == 3                # una vez por intento, 3 salidas
    at.run()
    assert len(at.session_state["session_learning_log"]) == 3


# ── T4 (segunda parte): Respiración, EEG y EMG como instrumentos ──────────────────────────────────────────────────
def _two_respiration():
    from app.instruments import respiracion as R
    from app.instruments.base import station_context

    for prefix in ("r1", "r2"):
        ctx = station_context(prefix)
        run = R.registro(ctx)
        R.valores(ctx, run)
        R.senales(ctx, run)


def _two_eeg():
    from app.instruments import eeg as E
    from app.instruments.base import station_context

    for prefix in ("c1", "c2"):
        ctx = station_context(prefix)
        series = E.fuente(ctx)
        E.senales(ctx, series)
        E.guardar(ctx, series, E.metricas(ctx, series))


def _two_emg():
    from app.instruments import emg as E
    from app.instruments.base import station_context

    for prefix in ("m1", "m2"):
        ctx = station_context(prefix)
        sig = E.fuente(ctx)
        E.guardar(ctx, sig, E.trazo(ctx, sig))


def _run_twice(script):
    at = AppTest.from_function(script, default_timeout=120).run()
    assert not at.exception, at.exception
    assert not at.sidebar.selectbox and not at.sidebar.slider and not at.sidebar.number_input and not at.sidebar.radio
    return at


def test_respiracion_se_monta_dos_veces_sin_choque():
    at = _run_twice(_two_respiration)
    assert sorted(s.key for s in at.selectbox) == ["r1__resp_record", "r2__resp_record"]
    assert not at.button                      # 2026-12-02: un registro real de otra persona no se guarda al gemelo


def test_eeg_se_monta_dos_veces_sin_choque_y_sin_fuente_en_vivo():
    at = _run_twice(_two_eeg)
    assert not at.button                      # 2026-12-02: el registro real de otra persona no se guarda al gemelo
    assert at.radio(key="c1__eeg_source").options == ["Registro real: CAP n16 (vigilia, 30 s)"]   # ni en vivo ni CSV


def test_emg_se_monta_dos_veces_sin_choque_y_sin_sensor_en_vivo():
    at = _run_twice(_two_emg)
    assert sorted(b.key for b in at.button) == ["m1__emg_lab_save_to_ups", "m2__emg_lab_save_to_ups"]
    assert at.radio(key="m1__emg_source").options == ["Simulación", "CSV"]
