"""Hilo del concepto (visión 2027, piloto C2/C3, 2026-12-09; decisión de Luis: «Hilo del concepto en el ECG»).

Cinco filas fijas, Aprende, Observa, Practica, Pregunta y Fuente, que salen del catálogo de temas (`ui_catalog.TOPICS`)
y de la Bibliografía; nada se escribe a mano. Una fila sin destino lo dice. «Pregunta» lleva a Pregunta a Biocore con
el concepto y una pregunta de partida guardados SOLO en la sesión (ni signos del paciente ni nada más), y cada fuente
lleva a su referencia en la Bibliografía.
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.supermodules import bibliography as B
from app.supermodules import concept_thread as T
from app.supermodules import ui_catalog as C

MAIN = str(Path("app/main.py").resolve())
ALL_KEYS = set(B.SIGNED_KEYS) | {r.key for r in B.METHODS} | set(B.HEMO_KEYS)


def test_las_cinco_filas_en_orden_para_ondas_e_intervalos():
    rows = T.thread_rows("ondas")
    assert [r.step for r in rows] == ["Aprende", "Observa", "Practica", "Pregunta", "Fuente"]
    learn, observe, practice, ask, source = rows
    assert learn.target == ("topic", "ondas") and learn.label == C.TOPIC_BY_KEY["ondas"].theory.title
    assert observe.target == ("page", "ecg")
    assert practice.target == ("lesson", "ECG Básico")
    assert ask.target == ("ask", "ondas") and ask.label == T.ASK_LABEL
    assert source.targets == (("ref", "MCM"),)


def test_cada_tema_tiene_sus_fuentes_en_la_bibliografia():
    for topic in C.TOPICS:
        source = T.thread_rows(topic.key)[-1]
        keys = [k for _, k in source.targets]
        assert keys, topic.key
        assert set(keys) <= ALL_KEYS, (topic.key, keys)


def test_las_fuentes_sin_clave_se_resuelven_a_la_referencia_correcta():
    by_key = {r.key: r for r in B.SIGNED}
    assert [k for _, k in T.thread_rows("patrones")[-1].targets] == ["B2012"]
    assert "Berry RB" in by_key["B2012"].text and "Berry RB" in C.TOPIC_BY_KEY["patrones"].theory.source
    assert [k for _, k in T.thread_rows("eeg_bandas")[-1].targets] == ["IFCN2017"]
    assert "Kane N" in by_key["IFCN2017"].text and "Kane N" in C.TOPIC_BY_KEY["eeg_bandas"].theory.source


def test_la_practica_sale_de_un_banco_que_existe_o_lo_dice():
    from educational.learning_engine import LESSON_CATEGORIES

    assert T.thread_rows("news2")[2].target == ("lesson", "NEWS2")
    assert T.thread_rows("eeg_bandas")[2].target == ("page", "cuestionarios")
    patterns = T.thread_rows("patrones")[2]
    assert patterns.target is None and patterns.note == T.NO_PRACTICE
    for topic in C.TOPICS:
        target = T.thread_rows(topic.key)[2].target
        if target and target[0] == "lesson":
            assert target[1] in LESSON_CATEGORIES


def test_la_fila_de_la_pagina_actual_se_marca_aqui():
    rows = T.thread_rows("ondas", here="ecg")
    assert [r.here for r in rows] == [False, True, False, False, False]
    assert [r.here for r in T.thread_rows("ondas", here="temas")][0] is True


def test_el_contexto_de_pregunta_solo_guarda_el_concepto_y_la_pagina():
    state = {}
    T.prepare_question(state, "ondas", "ecg")
    assert state[T.ASK_CONTEXT_KEY] == {"topic": "ondas", "from": "ecg"}
    assert state[T.QUESTION_KEY] == T.starter_question("ondas")
    assert set(state) == {T.ASK_CONTEXT_KEY, T.QUESTION_KEY}


def test_la_pregunta_de_partida_no_afirma_nada():
    q = T.starter_question("ondas")
    assert q.startswith("¿") and q.endswith("?") and "teoría firmada" in q


@pytest.fixture
def app():
    def _open(page, **state):
        at = AppTest.from_file(MAIN, default_timeout=60)
        at.session_state["biocore_start_page"] = page
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        assert not at.exception
        return at
    return _open


def _text(at):
    return " ".join(m.value for m in at.markdown) + " " + " ".join(c.value for c in at.caption)


def test_el_ecg_muestra_el_hilo_del_tema_elegido(app):
    at = app("ecg", **{C.SELECTED_TOPIC_KEY: "ondas"})
    text = _text(at)
    assert "Este concepto en Biocore" in text
    assert any(b.key == "bc_thread_ask" for b in at.button)
    assert any(b.key == "bc_thread_ref_MCM" for b in at.button)
    assert "Aquí" in text


def test_pregunta_llega_con_el_concepto(app):
    state = {}
    T.prepare_question(state, "ondas", "ecg")
    at = app("pregunta", **state)
    assert at.text_area(key=T.QUESTION_KEY).value == T.starter_question("ondas")
    assert "Llegas desde ECG" in _text(at) and C.TOPIC_BY_KEY["ondas"].theory.title in _text(at)


def test_pregunta_sin_ia_enlaza_cada_fuente_a_la_bibliografia(app):
    at = app("pregunta")
    at.text_area(key=T.QUESTION_KEY).input("¿Qué representa la onda P?").run()
    at.button(key="ask_biocore_submit").click().run()
    keys = [b.key for b in at.button if (b.key or "").startswith("bc_ask_ref_")]
    assert keys and all(k.removeprefix("bc_ask_ref_") in ALL_KEYS for k in keys)


def test_la_bibliografia_abre_en_la_referencia_pedida(app):
    at = app("bibliografia", **{T.BIBLIO_FOCUS_KEY: "MCM"})
    text = _text(at)
    assert "Llegas por [MCM]" in text
    assert text.index("Llegas por [MCM]") < text.index("[K2007]")


def test_pulsar_pregunta_en_el_ecg_abre_pregunta_con_el_concepto(app):
    at = app("ecg", **{C.SELECTED_TOPIC_KEY: "ondas"})
    at.button(key="bc_thread_ask").click().run()
    assert not at.exception
    assert at.text_area(key=T.QUESTION_KEY).value == T.starter_question("ondas")
    assert at.session_state[T.ASK_CONTEXT_KEY] == {"topic": "ondas", "from": "ecg"}


def test_pulsar_una_fuente_abre_la_bibliografia_en_ella(app):
    at = app("ecg", **{C.SELECTED_TOPIC_KEY: "ondas"})
    at.button(key="bc_thread_ref_MCM").click().run()
    assert not at.exception and "Llegas por [MCM]" in _text(at)


def test_temas_muestra_el_hilo_con_aprende_marcado(app):
    at = app("temas", **{C.SELECTED_TOPIC_KEY: "ondas"})
    assert "Este concepto en Biocore" in _text(at)
    assert any(b.key == "bc_thread_observa" for b in at.button)
