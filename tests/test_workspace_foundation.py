"""Foundation Release del espacio de trabajo (2026-12-07; brief `docs/CLAUDE_BIOCORE_IMPLEMENTATION_BRIEF.md`, auditoría y
decisiones de Luis en `docs/evolution/07_AUDITORIA_WORKSPACE.md`).

Decisiones de Luis: «Dentro de Streamlit» y «Los del brief, en español»: el menú son siete espacios (Hoy, Paciente,
Laboratorios, Ruta, Biblioteca, Pregunta a Biocore y Ajustes). Se prueba:

- Cada página vive en su espacio, ninguna dirección vieja se rompe y las retiradas no se enlazan ni se buscan.
- La barra de contexto (el paciente activo con la procedencia de cada valor y el estado de la IA) está en todas las
  páginas menos Hoy, que es el contexto, y cambia entera al cambiar de paciente: nunca queda un valor del anterior.
- La paleta de comandos (Ctrl/Cmd + K) encuentra las páginas por nombre, espacio o descripción, sin acentos.
- El diagnóstico del sistema dice lo que lee en el momento; lo que no puede saber, lo dice.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.shell import palette, spaces

MAIN = str(Path("app/main.py").resolve())

SPACES = [("inicio", "Hoy"), ("paciente", "Paciente"), ("laboratorios", "Laboratorios"), ("ruta", "Ruta"),
          ("biblioteca", "Biblioteca"), ("pregunta", "Pregunta a Biocore"), ("ajustes", "Ajustes")]

DESIGN = {
    "inicio": [],
    "paciente": ["gemelo", "pacientes", "comparar", "modelo-3d"],
    "laboratorios": ["ecg", "multisensor", "respiratorio", "eeg", "emg", "hrv", "biomarcadores", "calculadoras"],
    "ruta": ["quiz", "caso-ciego", "desafio-ecg", "caso-guiado", "cuestionarios", "casos-simulador", "what-if",
             "detective", "mi-sesion"],
    "biblioteca": ["temas", "teoria", "referencias", "ecg-3d", "bibliografia"],
    "pregunta": [],
    "ajustes": ["sistema", "terminos", "privacidad"],
}
RETIRED = {"biomarcadores", "what-if"}
ALL_URLS = sorted(list(DESIGN) + [u for urls in DESIGN.values() for u in urls])


def _open(url, **state):
    at = AppTest.from_file(MAIN, default_timeout=240)
    at.session_state["biocore_start_page"] = url
    for key, value in state.items():
        at.session_state[key] = value
    at.run()
    assert at.exception == [], (url, at.exception)
    return at


def _links(at):
    return [(e.proto.page, e.proto.label) for e in at.main.get("page_link")]


# ── Los siete espacios ───────────────────────────────────────────────────────────────────────────────────────────────
def test_el_menu_son_los_siete_espacios_del_brief_en_espanol():
    import app.main as m

    assert list(spaces.SPACES) == SPACES and list(m.DESTINATIONS) == SPACES
    visible = [url for _s, url, *_ in m._page_specs() if m.is_destination(url)]
    assert visible == [url for url, _title in SPACES]
    titles = " ".join(title for _s, _u, title, *_ in m._page_specs())
    for word in (" AI", " OS", "Command Center", "Intelligence", "Research"):     # manual de marca v1.1, p. 7
        assert word not in titles, word


def test_cada_pagina_vive_en_su_espacio_y_ninguna_se_pierde():
    import app.main as m

    for space, urls in DESIGN.items():
        for url in urls:
            assert m.DESTINATION_OF[url] == space, url
    assert sorted(m.DESTINATION_OF) == ALL_URLS


@pytest.mark.parametrize("space", ["paciente", "laboratorios", "biblioteca", "ajustes"])
def test_cada_espacio_enlaza_sus_paginas_y_ninguna_retirada(space):
    at = _open(space)
    linked = {page for page, _label in _links(at)}
    assert set(DESIGN[space]) - RETIRED <= linked, sorted(set(DESIGN[space]) - RETIRED - linked)
    assert not RETIRED & linked


@pytest.mark.parametrize("url", ["gemelo", "ecg", "calculadoras", "teoria", "sistema", "detective"])
def test_una_pagina_dice_en_que_espacio_vive(url):
    import app.main as m

    at = _open(url)
    space = m.DESTINATION_OF[url]
    title = dict(SPACES)[space]
    assert any(page == space and label.startswith(f"{title} ›") for page, label in _links(at)), _links(at)[:3]


def test_las_descripciones_de_los_espacios_no_prometen_lo_retirado():
    """Art. I: Respiración ya no tiene apneas ni SpO₂ (registro real sin oximetría) y «¿Qué pasa si…?» está retirada."""
    from app.supermodules import hubs

    descriptions = {url: d for _h, cards in hubs.LAB_GROUPS + hubs.PATIENT_GROUPS + hubs.PRACTICE_GROUPS
                    for url, d in cards}
    assert "apneas" not in descriptions["respiratorio"] and "SpO" not in descriptions["respiratorio"]
    assert "what-if" not in descriptions


# ── Barra de contexto ────────────────────────────────────────────────────────────────────────────────────────────────
def _context_texts(at):
    return [m.value for m in at.main.markdown if m.value.startswith("<div class='bc-context'>")]


@pytest.mark.parametrize("url", ["paciente", "laboratorios", "biblioteca", "pregunta", "ajustes", "ecg", "teoria",
                                 "sistema", "quiz", "detective"])
def test_la_barra_de_contexto_esta_una_vez_en_cada_pagina(url):
    at = _open(url)
    bars = _context_texts(at)
    assert len(bars) == 1, (url, len(bars))
    assert "Sin paciente activo" in bars[0] and "IA apagada" in bars[0]


@pytest.mark.parametrize("url", ["inicio", "ruta"])
def test_hoy_y_la_ruta_no_la_repiten_porque_tienen_su_propio_contexto(url):
    """Hoy es el contexto; la Ruta tiene su franja fija abajo («Tu paciente ahora: …»)."""
    assert _context_texts(_open(url)) == []


PATIENT_KEY = "twin_shell_ups_patient_id"


@pytest.fixture(autouse=True)
def _no_env_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def _patient_with(signals: dict) -> str:
    """Un paciente con un snapshot del gemelo (simulación), en la base de pruebas (`tests/conftest.py`)."""
    from app.engines.digital_twin_organism import DigitalTwinOrganism
    from app.utils.physiological_state import persist_current_state
    from domain.physiology.state import create_patient, init_db, make_engine, make_session_factory

    engine = make_engine()
    init_db(engine)
    organism = DigitalTwinOrganism()
    organism.update_from_sensors(signals)
    with make_session_factory(engine)() as session:
        patient_id = create_patient(session, display_name="Paciente de prueba (barra de contexto)")
        persist_current_state(session, organism, patient_id, source_detail="twin_visual:prueba_barra")
    return patient_id


def test_la_barra_cambia_entera_al_cambiar_de_paciente():
    from app.utils.patient_banner import SHORT_ID_LEN

    first = _patient_with({"ecg": {"heart_rate": 88.0}, "respiratory": {"respiratory_rate": 18.0, "spo2": 97.0}})
    second = _patient_with({"ecg": {"heart_rate": 61.0}})
    at = _open("ecg", **{PATIENT_KEY: first})
    bar = _context_texts(at)[0]
    assert first[:SHORT_ID_LEN] in bar and "<b>88</b>" in bar and "<b>18</b>" in bar and "Simulación" in bar
    at.session_state[PATIENT_KEY] = second
    at.run()
    bar = _context_texts(at)[0]
    assert second[:SHORT_ID_LEN] in bar and "<b>61</b>" in bar
    assert first[:SHORT_ID_LEN] not in bar and "<b>88</b>" not in bar and "<b>18</b>" not in bar   # nada del anterior
    assert bar.count("Sin dato") == 2                                                              # FR y SpO₂


def test_la_barra_no_inventa_puntos_sin_dato():
    patient = _patient_with({"ecg": {"heart_rate": 120.0}})
    bar = _context_texts(_open("biblioteca", **{PATIENT_KEY: patient}))[0]
    assert "NEWS2 2" in bar                       # FC 120: 2 puntos (RCP 2017)
    assert bar.count("NEWS2") == 1                # sin FR ni SpO₂, ningún punto inventado


# ── Paleta de comandos ───────────────────────────────────────────────────────────────────────────────────────────────
def _urls(results):
    return [r.url for r in results]


def test_la_paleta_encuentra_por_nombre_sin_acentos_ni_mayusculas():
    assert "respiratorio" in _urls(palette.search("respiracion"))
    assert "hrv" in _urls(palette.search("VARIABILIDAD"))
    found = _urls(palette.search("ecg"))
    assert found[0] == "ecg" and {"desafio-ecg", "caso-guiado", "ecg-3d"} <= set(found)


def test_la_paleta_busca_tambien_en_la_descripcion_y_el_espacio():
    assert "hrv" in _urls(palette.search("espectro"))
    assert {"ecg", "eeg", "emg"} <= set(_urls(palette.search("laboratorios")))


def test_la_paleta_no_ofrece_paginas_retiradas():
    for query in ("biomarcadores", "que pasa si", ""):
        assert not RETIRED & set(_urls(palette.search(query)))


def test_sin_texto_la_paleta_ofrece_los_espacios():
    assert _urls(palette.search(""))[:len(SPACES)] == [url for url, _t in SPACES]


def test_cada_resultado_de_la_paleta_es_una_pagina_que_existe():
    import app.main as m

    urls = {u for _s, u, *_ in m._page_specs()}
    for query in ("", "ecg", "caso", "paciente", "teoria"):
        assert set(_urls(palette.search(query))) <= urls


def test_la_paleta_se_abre_con_ctrl_k_desde_el_menu():
    at = _open("biblioteca")
    button = next(b for b in at.sidebar.button if b.key == palette.OPEN_KEY)
    assert palette.SHORTCUT == "Mod+K" and button.proto.shortcut == "ctrl+k"   # Streamlit lo guarda así; en macOS es Cmd
    button.click().run()
    assert at.exception == []
    at.text_input(key=palette.QUERY_KEY).input("bibliografia").run()
    assert any(page == "bibliografia" for page, _label in _links(at))


# ── Diagnóstico del sistema ──────────────────────────────────────────────────────────────────────────────────────────
def test_el_diagnostico_dice_lo_que_lee_y_lo_que_no_sabe():
    at = _open("sistema")
    text = " ".join([m.value for m in at.main.markdown] + [c.value for c in at.main.caption])
    for item in ("Versión del código", "Base de datos", "Pacientes guardados", "IA", "Puertos serie"):
        assert item in text, item
    assert "IA apagada" in text


# ── Hoy como centro de mando ─────────────────────────────────────────────────────────────────────────────────────────
def _text(at):
    return " ".join([m.value for m in at.main.markdown] + [c.value for c in at.main.caption])


def test_hoy_muestra_los_cuatro_sistemas_y_dice_que_no_hay_paciente():
    text = _text(_open("inicio"))
    for word in ("Estado por sistema", "Cardiovascular", "Respiratorio", "Neurológico", "Muscular"):
        assert word in text, word
    assert text.count("Sin paciente activo") >= 1


def test_hoy_dice_cada_valor_con_su_sello_y_sin_dato_donde_no_hay():
    patient = _patient_with({"ecg": {"heart_rate": 88.0}, "respiratory": {"respiratory_rate": 18.0, "spo2": 97.0}})
    at = _open("inicio", **{PATIENT_KEY: patient})
    systems = next(m.value for m in at.main.markdown if m.value.startswith("<div class='bc-systems'>"))
    assert "Frecuencia cardiaca" in systems and "88 lpm" in systems and "Simulado" in systems
    assert "Frecuencia respiratoria" in systems and "SpO₂" in systems
    assert systems.count("Sin dato: el UPS no tiene valores de este sistema") == 2       # neurológico y muscular
    assert "heart_rate" not in systems and "news2_" not in systems                         # ningún nombre interno


def test_hoy_tiene_accesos_a_los_laboratorios_y_a_pregunta():
    linked = {page for page, _label in _links(_open("inicio"))}
    assert {"ecg", "eeg", "emg", "hrv", "respiratorio", "multisensor", "calculadoras", "pregunta"} <= linked
