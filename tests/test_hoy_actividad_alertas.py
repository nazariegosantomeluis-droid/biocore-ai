"""Cierre de la Fase 1 de la Foundation Release (2026-12-07): Hoy dice la actividad reciente y las alertas del UPS.

Brief §5.1 y auditoría §12: dos piezas pendientes del centro de mando. Solo leen el UPS (los snapshots guardados del
paciente activo y los eventos de su paciente compuesto); nada se calcula ni se rellena:
- Actividad reciente: cada guardado con cuándo, qué valores trae (por su nombre en español) y su procedencia en palabras.
  Nunca el `source_detail` crudo (son códigos internos).
- Alertas y estado del UPS: los eventos que el UPS emitió (palabra de severidad + descripción citada + procedencia),
  o un vacío honesto que dice qué eventos existen; y cuántos valores hay de cada procedencia.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from streamlit.testing.v1 import AppTest

from app.engines.digital_twin_organism import DigitalTwinOrganism
from app.supermodules import ui_home
from domain.physiology.state import (
    DomainState,
    EventType,
    PhysiologicalDescriptor,
    Provenance,
    UnifiedPhysiologicalState,
    create_patient,
    from_digital_twin_organism,
    get_composed_patient,
    init_db,
    make_engine,
    make_session_factory,
    save_state,
)
from tests.test_fase1_t2_pulido import MAIN, _strip


@pytest.fixture
def factory(tmp_path):
    engine = make_engine(tmp_path / "ups.db")
    init_db(engine)
    return make_session_factory(engine)


@pytest.fixture
def pid(factory):
    with factory() as s:
        patient_id = create_patient(s, display_name="Hoy (prueba)")
        s.commit()
    return patient_id


def _d(name, value, unit="", prov=Provenance.SIMULACION, detail="escenario:sano"):
    return PhysiologicalDescriptor(name, float(value), unit, prov, 0.6, detail)


def _save(factory, pid, cv=(), resp=(), ts=None):
    state = UnifiedPhysiologicalState(
        patient_id=pid, timestamp=ts or datetime.now(timezone.utc),
        cardiovascular=DomainState("cardiovascular", {d.name: d for d in cv}),
        respiratory=DomainState("respiratory", {d.name: d for d in resp}), events=[])
    with factory() as s:
        return save_state(s, state)


def _save_organism(factory, pid, signals):
    organism = DigitalTwinOrganism()
    organism.update_from_sensors(signals)
    with factory() as s:
        return save_state(s, from_digital_twin_organism(organism, pid, provenance=Provenance.SIMULACION,
                                                        source_detail="twin_shell_sliders"))


# ── Actividad reciente ────────────────────────────────────────────────────────────────────────────────────────────


def test_sin_paciente_la_actividad_lo_dice():
    text = _strip(ui_home.activity_html(None, []))
    assert "Sin paciente activo" in text and "no hay guardados" in text


def test_actividad_lista_los_guardados_del_mas_nuevo_al_mas_viejo(factory, pid):
    now = datetime.now(timezone.utc)
    _save(factory, pid, cv=[_d("heart_rate", 72, "bpm")], ts=now - timedelta(minutes=10))
    _save(factory, pid, resp=[_d("respiratory_rate", 16, "breaths/min", prov=Provenance.SENSOR_REAL),
                              _d("spo2", 97, "%", prov=Provenance.SENSOR_REAL)], ts=now - timedelta(minutes=2))
    with factory() as s:
        items = ui_home.recent_activity(s, pid)
    assert [i.names for i in items] == [["Frecuencia respiratoria", "SpO₂"], ["Frecuencia cardiaca"]]
    assert items[0].provenances == ["Medido"] and items[1].provenances == ["Simulado"]
    assert 100 <= items[0].age_s < 200 and 550 <= items[1].age_s < 700


def test_actividad_respeta_el_limite_y_cuenta_el_total(factory, pid):
    now = datetime.now(timezone.utc)
    for k in range(7):
        _save(factory, pid, cv=[_d("heart_rate", 70 + k, "bpm")], ts=now - timedelta(minutes=7 - k))
    with factory() as s:
        items = ui_home.recent_activity(s, pid)
    assert len(items) == ui_home.ACTIVITY_SHOWN == 5
    text = _strip(ui_home.activity_html(pid, items, total=7))
    assert "y 2 guardados anteriores" in text


def test_actividad_no_muestra_el_detalle_interno_y_nombra_lo_que_no_tiene_nombre(factory, pid):
    _save(factory, pid, cv=[_d("heart_rate", 80, "bpm", detail="horizonte:normoxia"),
                            _d("rare_internal_metric", 3.0, detail="horizonte:normoxia")])
    with factory() as s:
        items = ui_home.recent_activity(s, pid)
    text = _strip(ui_home.activity_html(pid, items, total=1))
    assert "horizonte:normoxia" not in text and "rare_internal_metric" not in text
    assert "Frecuencia cardiaca" in text and "y 1 valor más" in text and "Simulado" in text and "hace" in text


def test_actividad_marca_las_copias_para_una_regla(factory, pid):
    from domain.physiology.state.repository import COPY_FOR_RULE_MARK

    _save(factory, pid, cv=[_d("heart_rate", 80, "bpm", prov=Provenance.ARRASTRE_TEMPORAL,
                               detail=f"FC del snapshot abc {COPY_FOR_RULE_MARK}HIPOXIA_TAQUICARDIA")])
    with factory() as s:
        items = ui_home.recent_activity(s, pid)
    assert items[0].rule_copy
    assert "regla de acoplamiento" in _strip(ui_home.activity_html(pid, items, total=1))


def test_actividad_sin_guardados(pid):
    text = _strip(ui_home.activity_html(pid, [], total=0))
    assert "Todavía no hay guardados" in text


# ── Alertas y estado del UPS ──────────────────────────────────────────────────────────────────────────────────────


def test_cada_evento_del_catalogo_tiene_su_explicacion():
    assert set(ui_home.EVENT_RULE_ES) == set(EventType)


def test_sin_paciente_no_hay_alertas_que_evaluar():
    text = _strip(ui_home.alerts_html(None))
    assert "Sin paciente activo" in text


def test_sin_eventos_el_vacio_dice_que_eventos_existen(factory, pid):
    _save(factory, pid, cv=[_d("heart_rate", 72, "bpm")])
    with factory() as s:
        composed = get_composed_patient(s, pid)
    text = _strip(ui_home.alerts_html(composed))
    assert "Sin alertas" in text
    for rule in ui_home.EVENT_RULE_ES.values():
        assert rule in text
    assert "no es una evaluación clínica" in text


def test_un_evento_del_ups_sale_con_su_severidad_su_descripcion_y_su_procedencia(factory, pid):
    _save_organism(factory, pid, {"ecg": {"heart_rate": 140.0}, "respiratory": {"respiratory_rate": 16.0, "spo2": 97.0}})
    with factory() as s:
        composed = get_composed_patient(s, pid)
    assert any(e.event_type == EventType.PULSE_NEWS2_3_POINTS for e in composed.state.events)
    text = _strip(ui_home.alerts_html(composed))
    assert "Advertencia" in text and "Pulso en la banda de 3 puntos NEWS2" in text and "Simulado" in text
    assert "Sin alertas" not in text


def test_estado_del_ups_cuenta_los_valores_por_procedencia(factory, pid):
    now = datetime.now(timezone.utc)
    _save(factory, pid, cv=[_d("heart_rate", 72, "bpm")], ts=now - timedelta(minutes=5))
    _save(factory, pid, resp=[_d("respiratory_rate", 16, "breaths/min", prov=Provenance.SENSOR_REAL)], ts=now)
    with factory() as s:
        composed = get_composed_patient(s, pid)
    text = _strip(ui_home.alerts_html(composed))
    assert "1 medido" in text and "1 de un guardado anterior" in text


# ── En la página ──────────────────────────────────────────────────────────────────────────────────────────────────


def test_hoy_sin_paciente_dice_un_solo_vacio_y_ofrece_crearlo():
    """Experiencia visual (2026-12-09): sin paciente, un solo estado vacío en el monitor (antes el mismo «sin paciente»
    se repetía en siete lugares) con la acción para tenerlo; la actividad y las alertas no se dibujan vacías."""
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.run()
    assert at.exception == []
    # La barra compacta que aparece al bajar (`bc-mini`) repite el estado a propósito: no se cuenta.
    texts = [_strip(m.value) for m in at.markdown if not str(m.value).startswith("<div class='bc-mini'>")]
    assert sum(t.count("Sin paciente activo") for t in texts) == 1
    assert not any("Actividad reciente" in t or "Alertas y estado del UPS" in t for t in texts)
    assert at.button(key="bc_continue").label.startswith("Empezar la Ruta")
    assert "gemelo" in [link.proto.page for link in at.main.get("page_link")]


def test_hoy_con_paciente_muestra_la_actividad_y_las_alertas(factory, pid, monkeypatch):
    _save_organism(factory, pid, {"ecg": {"heart_rate": 140.0}, "respiratory": {"respiratory_rate": 16.0, "spo2": 97.0}})
    from app.utils import patient_session

    monkeypatch.setattr(patient_session, "get_active_session_factory", lambda: factory)
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["twin_shell_ups_patient_id"] = pid
    at.session_state["twin_shell_ups_session_factory"] = factory
    at.run()
    assert at.exception == []
    text = " ".join(_strip(m.value) for m in at.markdown)
    assert "Actividad reciente" in text and "Alertas y estado del UPS" in text
    assert "Advertencia" in text and "Pulso en la banda de 3 puntos NEWS2" in text
