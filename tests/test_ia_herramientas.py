"""La IA con herramientas deterministas (contrato de herramienta 5.8 del Plan; 2026-12-03, Art. I).

El modelo no recalcula nada: pide herramientas (teoría firmada, puntos NEWS2, ECG de 12 derivaciones medido, signos
del paciente activo) y redacta con sus resultados. Estas pruebas usan un cliente falso con la forma de la API de
mensajes de Anthropic (bloques `text` y `tool_use`, `stop_reason`); no hay llamadas reales.
"""

from types import SimpleNamespace

import pytest

from domain.physiology.narrator import tools as T
from domain.physiology.narrator.errors import ProviderNotAllowedError
from educational import tool_tutor as tt


def _text(t):
    return SimpleNamespace(type="text", text=t)


def _use(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


class FakeClient:
    """Devuelve las respuestas del guion en orden y guarda lo que recibió en cada llamada."""

    def __init__(self, script, allows_personal_data=True):
        self.script = list(script)
        self.calls = []
        self.allows_personal_data = allows_personal_data
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        content, stop = self.script.pop(0)
        return SimpleNamespace(content=content, stop_reason=stop)


def test_every_tool_declares_the_contract_fields():
    for tool in tt.build_tools(vitals_reader=lambda: None):
        assert tool.name and tool.description and tool.source and tool.limitations and tool.errors
        assert tool.input_schema["type"] == "object"
        spec = tool.api_spec()
        assert set(spec) == {"name", "description", "input_schema"} and tool.limitations in spec["description"]


def test_news2_tool_is_the_platform_table_with_its_citation():
    from clinical.calculators import NEWS2_CITATION, news2_pulse_score, news2_spo2_scale1_score

    tool = {t.name: t for t in tt.build_tools()}["puntos_news2"]
    assert tool.run({"signo": "pulso", "valor": 110}) == {
        "signo": "pulso", "valor": 110, "puntos": news2_pulse_score(110), "fuente": NEWS2_CITATION}
    assert tool.run({"signo": "spo2_escala_1", "valor": 91})["puntos"] == news2_spo2_scale1_score(91) == 3
    assert "error" in tool.run({"signo": "temperatura", "valor": 37})


def test_ecg_tool_returns_what_the_analyzer_measures_and_hides_the_infarct_reading():
    from src.signals.ecg.twelve_lead_measure import analyze_twelve_lead
    from src.signals.reference_recordings import ptbxl_12lead

    tool = {t.name: t for t in tt.build_tools()}["medir_ecg_12_derivaciones"]
    keys = tool.input_schema["properties"]["registro"]["enum"]
    d = ptbxl_12lead()
    assert set(keys) == set(d["records"])
    out = tool.run({"registro": "normal"})
    rep = analyze_twelve_lead(d["records"]["normal"]["leads"], fs=d["fs"])
    assert out["frecuencia_cardiaca_lpm"] == round(rep.heart_rate_bpm, 1) and out["qrs_ms"] == round(rep.qrs_ms)
    assert out["eje_qrs_grados"] == round(rep.axis.axis_degrees)
    assert "PTB-XL" in out["fuente"]
    mi = next(k for k in keys if "mi" in k)
    assert "declaraciones" not in tool.run({"registro": mi})          # la cara del infarto no se le da a la IA
    assert "error" in tool.run({"registro": "no_existe"})


def test_patient_tool_says_no_data_without_a_patient():
    tool = {t.name: t for t in tt.build_tools(vitals_reader=lambda: None)}["leer_paciente_activo"]
    assert tool.run({}) == {"paciente": None, "motivo": tt.NO_PATIENT}
    assert "leer_paciente_activo" not in {t.name for t in tt.build_tools()}   # sin lector, la herramienta no existe


def test_the_loop_runs_the_tool_returns_its_result_and_keeps_the_trace():
    client = FakeClient([
        ([_text("Reviso la tabla."), _use("tu1", "puntos_news2", {"signo": "pulso", "valor": 135})], "tool_use"),
        ([_text("Una FC de 135 lpm suma 3 puntos de NEWS2 [H1].")], "end_turn"),
    ])
    run = T.run_with_tools(client, "sistema", "¿Cuántos puntos da 135?", tt.build_tools())
    assert run.text == "Una FC de 135 lpm suma 3 puntos de NEWS2 [H1]."
    assert [(c.label, c.name, c.output["puntos"]) for c in run.calls] == [("H1", "puntos_news2", 3)]
    second = client.calls[1]["messages"]
    assert second[-1]["content"][0]["type"] == "tool_result" and second[-1]["content"][0]["tool_use_id"] == "tu1"
    assert '"puntos": 3' in second[-1]["content"][0]["content"] and "[H1]" in second[-1]["content"][0]["content"]
    assert {t["name"] for t in client.calls[0]["tools"]} == {t.name for t in tt.build_tools()}
    assert T.verify(run).warnings == []


def test_verify_flags_invented_labels_numbers_and_theory_keys():
    client = FakeClient([
        ([_use("a", "puntos_news2", {"signo": "pulso", "valor": 135})], "tool_use"),
        ([_text("Suma 3 puntos [H1] y la mortalidad es 27 % [H4] [ZZ2020].")], "end_turn"),
    ])
    run = T.run_with_tools(client, "s", "q", tt.build_tools())
    w = " ".join(T.verify(run).warnings)
    assert "[H4]" in w and "27" in w and "[ZZ2020]" in w and "135" not in w


def test_an_unknown_tool_is_answered_with_an_error_not_invented():
    client = FakeClient([([_use("x", "inventada", {})], "tool_use"), ([_text("No pude.")], "end_turn")])
    run = T.run_with_tools(client, "s", "q", tt.build_tools())
    assert run.calls[0].error and "inventada" in run.calls[0].error


def test_the_loop_stops_after_its_round_limit_and_says_so():
    loop = [([_use(f"u{i}", "puntos_news2", {"signo": "pulso", "valor": 80})], "tool_use") for i in range(10)]
    run = T.run_with_tools(FakeClient(loop), "s", "q", tt.build_tools(), max_rounds=3)
    assert len(run.calls) == 3 and run.text == "" and run.stopped == T.STOPPED_ROUNDS


def test_the_free_tier_never_receives_the_question_and_text_only_clients_are_refused():
    with pytest.raises(ProviderNotAllowedError):
        T.run_with_tools(FakeClient([], allows_personal_data=False), "s", "q", tt.build_tools())
    text_only = SimpleNamespace(messages=SimpleNamespace(stream=lambda **k: None))
    with pytest.raises(T.ToolsNotSupportedError):
        T.run_with_tools(text_only, "s", "q", tt.build_tools())


def test_theory_tool_returns_signed_fragments_with_their_keys(tmp_path):
    tool = {t.name: t for t in tt.build_tools(kb_db_path=tmp_path / "kb.db")}["buscar_teoria_firmada"]
    out = tool.run({"consulta": "NEWS2 frecuencia respiratoria"})
    assert out["fragmentos"] and all(f["claves"] for f in out["fragmentos"] if f["capa"] != "sin_fuente")
    assert tool.run({"consulta": "xqzv"}) == {"fragmentos": [], "motivo": tt.kb.NO_DISPONIBLE}


def _page(mode="herramientas", ai=True):
    def script():
        import streamlit as st

        from app.supermodules.academia import ask
        from tests.ai_tools_fake import FakeClient, news2_script

        if st.session_state.get("_test_ai"):
            client = st.session_state.setdefault("_fake_client", FakeClient(news2_script()))
            ask.ai_client = lambda: client
            ask.ai_configured = lambda: True
        else:
            ask.ai_configured = lambda: False
        ask.render_ask_biocore()

    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(script, default_timeout=60)
    at.session_state["_test_ai"] = ai
    at.run()
    at.radio(key="ask_biocore_mode").set_value(mode).run()
    at.text_area(key="ask_biocore_question").input("¿Cuántos puntos NEWS2 da una FC de 135?").run()
    at.button(key="ask_biocore_submit").click().run()
    return at


def test_the_page_answers_with_tools_shows_the_trace_and_flags_what_has_no_source():
    at = _page()
    assert at.exception == []
    md = " ".join(m.value for m in at.markdown)
    assert "suma 3 puntos de NEWS2 [H1]" in md and "[H1] puntos_news2" in md
    warnings = " ".join(w.value for w in at.warning)
    assert "[H9]" in warnings and "40" in warnings
    from app.supermodules.academia.ask import TOOLS_PRIVACY_NOTE

    assert TOOLS_PRIVACY_NOTE in warnings


def test_without_ai_the_tools_mode_falls_back_to_the_signed_fragments():
    at = _page(ai=False)
    assert at.exception == [] and not [m for m in at.markdown if "[H1]" in m.value]
    assert any("Sin IA" in i.value for i in at.info)


def test_patient_tool_returns_each_vital_with_its_provenance_and_says_what_is_missing():
    from app.utils.patient_banner import ActiveVitals, vital_provenance_text
    from domain.physiology.state.schema import PhysiologicalDescriptor, Provenance

    hr = PhysiologicalDescriptor("heart_rate", 61.2, "bpm", Provenance.SIMULACION, 0.9, "escenario:healthy")
    vitals = ActiveVitals("abcdef123456", {"hr": hr, "rr": None, "spo2": None})
    tool = {t.name: t for t in tt.build_tools(vitals_reader=lambda: vitals)}["leer_paciente_activo"]
    out = tool.run({})
    assert out["signos"]["FC"] == {"valor": 61.2, "unidad": "bpm", "procedencia": vital_provenance_text(hr)}
    assert out["signos"]["FR"] == {"valor": None, "motivo": "el UPS no tiene este valor"}
    assert tool.origin.value == "desconocido"            # un sensor real podría estar detrás: cuenta como persona
