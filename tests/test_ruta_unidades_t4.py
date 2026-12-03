"""T4 de la ruta integrada (segunda parte, 2026-11-18): las unidades Respiración, Cerebro y Músculo.

Cada una monta su laboratorio convertido en instrumento (`app/instruments/respiracion.py`, `eeg.py`, `emg.py`) sobre
el paciente de la unidad, con su banco firmado y un cierre que dice lo que el sistema hace con el otro (o por qué no lo
calcula). Un recorrido por unidad, estación por estación, contra la base de pruebas.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

MAIN = str(Path("app/main.py").resolve())
PATIENT_KEY = "twin_shell_ups_patient_id"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⚠⛔⏱]")


def _texts(at, area=None):
    a = area or at.main
    parts = [m.value for m in a.markdown] + [c.value for c in a.caption] + [i.value for i in a.info]
    parts += [w.value for w in a.warning] + [s.value for s in a.success] + [e.value for e in a.error]
    return " ".join(parts)


def _open():
    at = AppTest.from_file(MAIN, default_timeout=300)
    at.session_state["biocore_start_page"] = "ruta"
    at.run()
    assert at.exception == [], at.exception
    return at


def _start(unit, scenario="healthy"):
    at = _open()
    at.radio(key="ruta_unit").set_value(unit).run()
    at.radio(key=f"ruta_{unit}_scenario").set_value(scenario).run()
    at.button(key=f"ruta_{unit}_start").click().run()
    assert at.exception == [], at.exception
    return at


def _go(at, unit, station):
    from app.supermodules.ruta import units

    index = [s.key for s in units.UNIT_BY_KEY[unit].stations].index(station)
    if at.session_state["ruta_progress"][unit]["station"] != index:
        at.button(key=f"ruta_node_{index}").click().run()
    assert at.exception == [], at.exception
    return at


def _composed(at):
    from app.utils.patient_session import get_shared_ups_engine
    from domain.physiology.state import get_composed_patient, make_session_factory

    with make_session_factory(get_shared_ups_engine())() as session:
        return get_composed_patient(session, at.session_state[PATIENT_KEY])


def _button(at, key):
    found = [b for b in at.button if b.key == key]
    return found[0] if found else None


# ── las cinco unidades ─────────────────────────────────────────────────────────────────────────────────────────────
def test_el_selector_tiene_las_cinco_unidades_en_el_orden_del_diseno():
    at = _open()
    assert at.radio(key="ruta_unit").options == ["Unidad Corazón", "Unidad Respiración", "Unidad Cerebro",
                                                 "Unidad Músculo", "Unidad Integración"]
    assert "(pendiente): falta" not in _texts(at)


def test_los_prefijos_de_las_unidades_no_se_pisan():
    """«Empezar de nuevo» borra las claves que empiezan con el prefijo de la unidad: un prefijo que fuera el comienzo
    de otro borraría el estado de la otra unidad (detalle diferido de la T4)."""
    from app.supermodules.ruta import cerebro, corazon, integracion, musculo, respiracion

    prefixes = [m.PREFIX for m in (corazon, respiracion, cerebro, musculo, integracion)]
    for a in prefixes:
        for b in prefixes:
            assert a == b or not b.startswith(a), (a, b)


@pytest.mark.parametrize("unit,scenario", [("respiracion", "hypoxia"), ("cerebro", "healthy"), ("musculo", "fatigue")])
def test_cada_estacion_se_dibuja_sin_emoji_ni_ingles(unit, scenario):
    from app.supermodules.ruta import units

    at = _start(unit, scenario)
    for station in units.UNIT_BY_KEY[unit].stations:
        _go(at, unit, station.key)
        text = _texts(at)
        assert not EMOJI.search(text), (station.key, EMOJI.findall(text))
        assert "bpm" not in text and "Unified Physiological State" not in text and " lab " not in text, station.key
        assert "No se pudo" not in text, station.key
    assert not at.sidebar.slider and not at.sidebar.number_input        # los controles van en la estación


# ── Unidad Respiración ─────────────────────────────────────────────────────────────────────────────────────────────
def test_respiracion_mide_es_un_registro_real_que_no_se_guarda_en_el_paciente():
    """Validación de simulaciones (2026-12-02): «Mide» ya no simula un patrón con los valores del paciente ni los
    guarda; muestra la respiración de un registro real con su FR contada por Count-orig."""
    at = _start("respiracion")
    before = _composed(at).state.respiratory.get("respiratory_rate")
    at = _go(at, "respiracion", "mide")
    text = _texts(at)
    assert "Registro real: Stress Recognition in Automobile Drivers" in text and "no la de tu paciente" in text
    assert "Count-orig" in text and "Sin dato: falta la SpO₂" in text
    assert not [b for b in at.button if "save_to_ups" in (b.key or "")]
    after = _composed(at).state.respiratory.get("respiratory_rate")
    assert (after.value, after.provenance) == (before.value, before.provenance)


def test_respiracion_cierre_muestra_los_puntos_news2_del_paciente():
    at = _go(_start("respiracion", "hypoxia"), "respiracion", "cierre")
    text = _texts(at)
    spo2 = round(_composed(at).state.respiratory.get("spo2").value)
    assert f"SpO₂ {spo2} %" in text and "NEWS2 (RCP 2017)" in text and "nunca un total" in text
    assert [p for p in at.main.get("page_link") if p.proto.page.endswith("detective")] or "Detective" in text


def test_respiracion_practica_registra_news2():
    at = _go(_start("respiracion"), "respiracion", "practica")
    radio = at.radio(key="ruta_respiracion_news2_q_0_choice")
    radio.set_value(radio.options[0]).run()
    at.button(key="ruta_respiracion_news2_q_0_check").click().run()
    assert at.session_state["session_learning_log"][-1]["concept"] == "news2"
    assert len(at.session_state["ruta_progress"]["respiracion"]["answers"]) == 1


# ── Unidad Cerebro ─────────────────────────────────────────────────────────────────────────────────────────────────
# Validación de simulaciones (2026-12-02): el EEG sintético se borró y «Mide» de la Unidad Cerebro es un registro real
# de otra persona que no se guarda. El EEG de un paciente solo entra desde un equipo en vivo; las pruebas lo escriben
# como lo escribiría ese equipo (SENSOR_REAL), con las potencias de banda de cada caso.
EEG_BANDS = {
    "Vigilia con arousal (alfa y beta)": {"delta_power": 1.0, "theta_power": 1.0, "alpha_power": 10.0,
                                          "beta_power": 25.0, "gamma_power": 1.0},          # BAR 2.5, vigilia
    "Beta (activo)": {"delta_power": 1.0, "theta_power": 1.0, "alpha_power": 0.25, "beta_power": 25.0,
                      "gamma_power": 1.0},                                                   # BAR 100: pasa el techo
    "Theta (sueño ligero)": {"delta_power": 5.0, "theta_power": 50.0, "alpha_power": 10.0, "beta_power": 25.0,
                             "gamma_power": 1.0},                                            # BAR 2.5, domina theta
}


def _save_eeg(at, pattern="Vigilia con arousal (alfa y beta)"):     # T6.1: BAR dentro del rango y del techo
    from app.engines.digital_twin_organism import DigitalTwinOrganism
    from app.utils.patient_session import get_shared_ups_engine
    from domain.physiology.state import Provenance, from_digital_twin_organism, make_session_factory, save_state

    o = DigitalTwinOrganism()
    o.update_from_sensors({"eeg": dict(EEG_BANDS[pattern])})
    state = from_digital_twin_organism(o, at.session_state[PATIENT_KEY], provenance=Provenance.SENSOR_REAL,
                                       source_detail="eeg_neuro_lab:canal=P4-O2:fuente=Hardware EEG en vivo (prueba)")
    with make_session_factory(get_shared_ups_engine())() as session:
        save_state(session, state)
    at.run()
    assert at.exception == [], at.exception
    return at


def test_cerebro_mide_es_un_eeg_real_que_no_se_guarda_en_el_paciente():
    at = _go(_start("cerebro"), "cerebro", "mide")
    assert at.radio(key="ruta_cerebro_mide__eeg_source").options == ["Registro real: CAP n16 (vigilia, 30 s)"]
    assert "Registro real: CAP Sleep Database" in _texts(at) and "No se guarda en tu paciente" in _texts(at)
    assert not [b for b in at.button if "save_to_ups" in (b.key or "")]
    assert _composed(at).state.neurological.get("bar") is None


def test_cerebro_cierre_muestra_la_regla_bar_con_su_fuente_y_su_confianza():
    """La composición en sí: `test_cerebro_compone_con_la_fc_medida_en_la_estacion` (con una FC medida en la unidad;
    la del escenario es una proyección y no se compone)."""
    at = _go(_save_eeg(_start("cerebro")), "cerebro", "cierre")
    text = _texts(at)
    assert "AROUSAL_TAQUICARDIA_BAR" in text and "Guyton" in text and "0.70" in text and "validada por su fuente" in text


def test_cerebro_cierre_sin_eeg_no_compone():
    """T6: sin botón «Componer»; sin EEG, la estación dice qué falta y no acopla nada."""
    at = _go(_start("cerebro"), "cerebro", "cierre")
    assert "BAR de tu paciente" in _texts(at) and "todavía no hay una medición guardada" in _texts(at)
    assert _composed(at).state.cardiovascular.get("heart_rate_acoplado") is None


def test_cerebro_cierre_en_estres_no_evalua_la_regla():
    at = _go(_save_eeg(_start("cerebro", "stress")), "cerebro", "cierre")
    assert "no se evalúa en el escenario Estrés" in _texts(at)
    assert _button(at, "ruta_cerebro_compose") is None


# ── Unidad Músculo ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_musculo_mide_solo_analiza_un_csv_y_no_guarda():
    """Validación de simulaciones (2026-12-02): la señal EMG demo se borró y no hay registro real de EMG; la estación
    ofrece un CSV (que no se guarda) y lo dice."""
    at = _go(_start("musculo", "fatigue"), "musculo", "mide")
    assert at.radio(key="ruta_musculo_mide__emg_source").options == ["CSV"]     # sin sensor en vivo ni simulación
    assert _button(at, "ruta_musculo_mide__emg_lab_save_to_ups") is None
    assert "no tenía un modelo publicado y validado" in _texts(at)
    assert _composed(at).state.muscular.get("activation") is None


def test_musculo_cierre_no_calcula_la_respuesta_de_la_fc_sin_firma():
    at = _go(_start("musculo", "fatigue"), "musculo", "cierre")
    text = _texts(at)
    assert "Respuesta de la FC a la contracción" in text and "está firmada" in text
    assert "no tiene un EMG guardado" in text
    assert "Pendiente: La respuesta de la FC a la contracción" in text   # en el riel


def test_musculo_practica_registra_emg():
    at = _go(_start("musculo"), "musculo", "practica")
    radio = at.radio(key="ruta_musculo_emg_q_0_choice")
    radio.set_value(radio.options[0]).run()
    at.button(key="ruta_musculo_emg_q_0_check").click().run()
    assert at.session_state["session_learning_log"][-1]["concept"] == "emg"


# ── Revisión final de la T4 (segunda parte) ───────────────────────────────────────────────────────────────────────
def _cierre_cerebro_con_fc_medida():
    at = _go(_save_eeg(_start("cerebro")), "cerebro", "cierre")
    _button(at, "ruta_cerebro_fc__hrv_lab_save_to_ups").click().run()
    assert at.exception == [], at.exception
    return at


def test_cerebro_no_compone_la_fc_proyectada_del_escenario():
    """La FC del escenario es la proyección del simulador (horizonte 7 días), no una medición de este momento."""
    at = _go(_save_eeg(_start("cerebro")), "cerebro", "cierre")
    assert "proyección del escenario, no cuenta como medición" in _texts(at)
    assert _composed(at).state.cardiovascular.get("heart_rate_acoplado") is None


def test_cerebro_compone_con_la_fc_medida_en_la_estacion():
    """T6: medir la FC basta (la regla se evalúa sola al guardar; ya no hay botón «Componer»)."""
    at = _cierre_cerebro_con_fc_medida()
    assert _button(at, "ruta_cerebro_compose") is None
    coupled = _composed(at).state.cardiovascular.get("heart_rate_acoplado")
    assert coupled is not None and coupled.provenance.name == "DERIVADO_ACOPLAMIENTO"   # «Beta (activo)»: BAR > 1.8
    assert "se aplicó" in _texts(at)


def test_cerebro_no_vuelve_a_componer_las_copias():
    """T6: con una FC nueva, la regla junta el BAR MEDIDO (el del EEG, simulación), nunca la copia de la evaluación
    anterior (que sería un arrastre); el dominio lo prueba en `test_t6_compositor_reglas.py`."""
    at = _cierre_cerebro_con_fc_medida()
    _button(at, "ruta_cerebro_fc__hrv_lab_save_to_ups").click().run()
    assert at.exception == [], at.exception
    result = at.session_state["ruta_cerebro_coupling_result"]
    assert result["condition"].startswith("BAR")
    assert "Arrastre" not in result["condition"]


def test_cerebro_estado_con_palabras_y_sin_csv():
    at = _cierre_cerebro_con_fc_medida()
    text = _texts(at)
    assert "simulacion" not in text and "validado_por_fuente" not in text and "arrastre_temporal" not in text
    at2 = _go(_start("cerebro"), "cerebro", "mide")
    assert at2.radio(key="ruta_cerebro_mide__eeg_source").options == ["Registro real: CAP n16 (vigilia, 30 s)"]


@pytest.mark.parametrize("unit,signal", [("cerebro", "EEG"), ("musculo", "EMG")])
def test_la_estacion_0_dice_que_el_escenario_no_genera_la_senal(unit, signal):
    at = _open()
    at.radio(key="ruta_unit").set_value(unit).run()
    assert f"no genera {signal}" in _texts(at)


def test_respiracion_epoc_no_puntua_la_spo2_con_la_escala_1():
    at = _go(_start("respiracion", "copd"), "respiracion", "cierre")
    text = _texts(at)
    assert "escala 2" in text and "SpO₂ (escala 1)" not in text



def test_cerebro_dice_el_rango_de_la_fuente_y_que_el_aumento_no_crece_con_el_bar():
    at = _cierre_cerebro_con_fc_medida()
    text = _texts(at)
    assert "basal 0.8–1.2" in text and "no crece con el BAR" in text


def test_musculo_dice_que_su_regla_esta_firmada_y_espera_la_calibracion():
    at = _go(_start("musculo"), "musculo", "cierre")
    text = _texts(at)
    assert "firmada" in text and "calibración" in text and "espera su firma" not in text


def test_respiracion_cierre_muestra_la_regla_de_hipoxia_firmada_y_por_que_no_se_evalua():
    """T6: la regla ya se evalúa en la ruta (`test_t6_acoplamientos_ruta.py`); con la FC del escenario, dice por qué
    no (es una proyección)."""
    at = _go(_start("respiracion"), "respiracion", "cierre")
    text = _texts(at)
    assert "HIPOXIA_TAQUICARDIA" in text and "Halliwill" in text and "se evalúa sola" in text
    assert "falta su compositor" not in text           # falso: el escenario ya guarda la SpO₂ y la FC juntas
    at2 = _go(_start("respiracion", "hypoxia"), "respiracion", "cierre")
    assert "no se evalúa en el escenario Hipoxia" in _texts(at2)


