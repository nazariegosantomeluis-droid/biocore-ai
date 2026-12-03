"""12 Derivaciones sobre registros reales (validación de simulaciones, 2026-12-02, Art. I).

Antes, estas pruebas comparaban el analizador con la «verdad» de un trazado sintético propio
(`twelve_lead_synth.py`, borrado: no implementaba un modelo publicado y validado). Ahora:
- El analizador corre sobre 13 registros reales de PTB-XL 1.0.3 (CC BY 4.0), cada uno elegido por una regla fija por
  su declaración de cardiólogo, y estas pruebas fijan lo que encuentra en cada uno.
- La validación (`tools/validate_twelve_lead_ptbxl.py`, 438 registros) dice cuánto acierta cada criterio; la página
  la muestra junto a cada hallazgo. Lo que la validación contradice no se juzga: el bloqueo AV de primer grado y el
  QT corto (la delineación automática de la P y del final de la T sale sesgada en registros reales).
- Lo que no se puede evaluar se sigue diciendo: derivaciones que faltan, bloqueo de rama (ESC 2023), HVI, QT con QRS
  ancho (Rautaharju 2009).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from src.signals.ecg.twelve_lead_measure import LEADS, POPULATIONS, analyze_twelve_lead
from src.signals.reference_recordings import ptbxl_12lead

ROOT = Path(__file__).resolve().parents[1]
NORMAL_WHEN_MET = {"sinus", "t_wave"}
D = ptbxl_12lead()


def _met(report):
    return {c.key for c in report.criteria if c.met is True} - NORMAL_WHEN_MET


def _pop(info):
    if info["sex"] == 1:
        return "mujer"
    return "hombre_40_o_mas" if info["age"] >= 40 else "hombre_menor_40"


def _rep(key, population="record", **leads_override):
    info = D["records"][key]
    leads = dict(info["leads"])
    pop = _pop(info) if population == "record" else population
    return analyze_twelve_lead(leads, D["fs"], population=pop)


# --- lo que encuentra en cada registro real -----------------------------------------------------------------

EXPECTED = {
    "normal": set(), "tachycardia": {"sinus_tachycardia"}, "bradycardia": {"sinus_bradycardia"},
    "inferior_mi": {"stemi", "axis_deviation"}, "anterior_mi": {"stemi"}, "lbbb": {"lbbb"}, "lvh": {"lvh"},
    "long_qt": {"qtc", "qtc_500"},
}


@pytest.mark.parametrize("key", sorted(EXPECTED))
def test_each_real_record_meets_what_its_cardiologist_statement_names(key):
    rep = _rep(key)
    assert rep.n_beats >= 5
    assert _met(rep) == EXPECTED[key], (key, sorted(_met(rep)))


def test_the_inferior_infarction_record_lifts_the_st_in_ii_iii_and_avf():
    rep = _rep("inferior_mi")
    assert all(rep.st_j_mv[ld] >= 0.1 for ld in ("II", "III", "aVF"))
    assert rep.st_j_mv["III"] > rep.st_j_mv["II"] and rep.st_j_mv["aVL"] < 0 and rep.st_j_mv["I"] < 0
    assert "II, III y aVF" in rep.criterion("stemi").detail


def test_st_threshold_in_v2_v3_depends_on_sex_and_age_on_the_anteroseptal_record():
    """V1 +1.3, V2 +2.1, V3 +1.8 mm: cumple para mujer y para hombre de 40 o más, no para hombre menor de 40."""
    mixed = _rep("anterior_mi", population=None).criterion("stemi")
    assert mixed.met is None and "cumple para mujer" in mixed.detail.lower() and "no cumple para hombre" in mixed.detail
    assert _rep("anterior_mi", population="mujer").criterion("stemi").met is True
    assert _rep("anterior_mi", population="hombre_40_o_mas").criterion("stemi").met is True
    assert _rep("anterior_mi", population="hombre_menor_40").criterion("stemi").met is False
    with pytest.raises(ValueError):
        analyze_twelve_lead(D["records"]["normal"]["leads"], D["fs"], population="otro")
    assert set(POPULATIONS) == {"mujer", "hombre_40_o_mas", "hombre_menor_40"}


def test_bundle_branch_block_and_lvh_make_the_st_not_evaluable_with_the_reason():
    lbbb = _rep("lbbb")
    stemi, qtc = lbbb.criterion("stemi"), lbbb.criterion("qtc")
    assert stemi.met is None and "ESC 2023" in stemi.detail and "IAMCEST" in stemi.detail
    assert "Byrne" in stemi.source and "3.2.1" in stemi.source
    assert qtc.met is None and "ajuste por la duración del QRS" in qtc.detail and "Rautaharju" in qtc.source
    lvh = _rep("lvh").criterion("stemi")
    assert lvh.met is None and "HVI" in lvh.detail


def test_preexcitation_is_left_to_the_reader_with_the_slow_onset_measured():
    import src.signals.ecg.twelve_lead_measure as M

    assert not hasattr(M, "DELTA_SLOW_MS")
    rep = _rep("wpw")
    c = rep.criterion("preexcitation")
    assert rep.pr_ms < 120 and rep.qrs_ms > 120
    assert c.met is None and "inicio lento del QRS" in c.detail and "criterio BIOCORE" not in c.detail
    assert rep.criterion("rbbb").met is None and rep.criterion("lbbb").met is None
    assert _rep("normal").criterion("preexcitation").met is False


def test_without_p_waves_the_rr_pattern_is_left_to_the_student_with_the_measured_cv():
    import src.signals.ecg.twelve_lead_measure as M

    assert not hasattr(M, "RR_REGULAR_CV")
    af = _rep("af")
    assert af.p_wave == "ausente" and af.regular is None and af.rr_cv > 0.1
    c = af.criterion("af")
    assert c.met is None and c.for_reader and "Coeficiente de variación" in c.detail and "heurística" not in c.detail
    assert _rep("normal").criterion("af").met is False


def test_flutter_is_not_called_anything_the_analyzer_cannot_identify():
    rep = _rep("flutter")
    assert rep.criterion("af").met is not True and rep.criterion("rhythm_unidentified").met is None
    assert "ondas F" in rep.criterion("rhythm_unidentified").detail


# --- lo que la validación con PTB-XL contradice no se juzga -------------------------------------------------

@pytest.mark.parametrize("key, criterion", [("bradycardia", "qt_short"), ("inferior_mi", "qt_short"),
                                            ("flutter", "qt_short"), ("rbbb", "av_block_1"),
                                            ("lvh", "av_block_1"), ("long_qt", "av_block_1")])
def test_first_degree_block_and_short_qt_are_measured_but_not_judged(key, criterion):
    c = _rep(key).criterion(criterion)
    assert c is not None and c.met is None and not c.for_reader
    assert "PTB-XL" in c.detail and "ECG normales" in c.detail and "ms" in c.detail


def test_the_validation_file_is_the_one_the_tool_writes():
    from src.signals.ecg import twelve_lead_validation as V
    from tools.build_ptbxl_references import WANTED
    from tools.validate_twelve_lead_ptbxl import EXTRA_RHYTHMS, OUT_NAME, PER_CLASS

    v = json.loads((ROOT / "data/reference_signals" / OUT_NAME).read_text(encoding="utf-8"))
    assert v["dataset"] == "PTB-XL 1.0.3" and v["per_class"] == PER_CLASS == 40
    assert [k for k, _, _ in WANTED + EXTRA_RHYTHMS] == list(v["classes"])
    for cls in v["classes"].values():
        assert cls["ecg_ids"] == sorted(cls["ecg_ids"]) and 0 < len(cls["ecg_ids"]) <= 40
    # lo que dice la validación y por qué se retiraron dos juicios
    assert v["measures"]["normal"]["pr_over_200"] >= 8 and v["measures"]["normal"]["qtc_le_390"] >= 15
    assert v["criteria"]["lbbb"]["normal"][0] == 0 and v["criteria"]["rbbb"]["normal"][0] == 0
    line = V.criterion_line("lbbb")
    assert line.startswith("Validación con PTB-XL 1.0.3") and "de 40 registros con bloqueo completo de rama izquierda" in line
    assert "de 40 ECG normales" in line
    assert "mediana" in V.normal_measures_line()


def test_without_the_validation_file_no_numbers_are_invented(monkeypatch, tmp_path):
    from src.signals.ecg import twelve_lead_validation as V

    monkeypatch.setattr(V, "PATH", str(tmp_path / "no.json"))
    V.load.cache_clear()
    try:
        assert V.criterion_line("lbbb") is None and V.normal_measures_line() is None
        c = _rep("rbbb").criterion("av_block_1")
        assert c.met is None and "PTB-XL" in c.detail and "de 40" not in c.detail
    finally:
        V.load.cache_clear()


# --- derivaciones que faltan y registros que no alcanzan -----------------------------------------------------

def test_only_lead_ii_says_what_cannot_be_evaluated():
    leads = D["records"]["normal"]["leads"]
    rep = analyze_twelve_lead({"II": leads["II"]}, D["fs"])
    assert rep.axis is None and rep.p_wave == "presente" and rep.criterion("sinus").met is None
    assert rep.criterion("rbbb").met is None and rep.criterion("lbbb").met is None
    assert rep.criterion("stemi").met is None and "contiguas" in rep.criterion("stemi").detail
    assert rep.criterion("lvh") is None and any("HVI" in u for u in rep.unavailable)
    full = _rep("normal")
    assert abs(rep.heart_rate_bpm - full.heart_rate_bpm) <= 2


def test_eight_independent_leads_are_completed_by_einthoven_and_goldberger():
    leads = D["records"]["inferior_mi"]["leads"]
    eight = {k: leads[k] for k in ("I", "II", "V1", "V2", "V3", "V4", "V5", "V6")}
    partial = analyze_twelve_lead(eight, D["fs"], population="mujer")
    assert partial.criterion("stemi").met is True
    assert any("III, aVR, aVL, aVF" in u for u in partial.unavailable)


def test_too_short_or_empty_records_do_not_invent_values():
    assert analyze_twelve_lead({}).n_beats == 0
    leads = {k: v[:1000] for k, v in D["records"]["normal"]["leads"].items()}       # 2 s
    rep = analyze_twelve_lead(leads, D["fs"])
    assert rep.n_beats == 0 and rep.criteria == () and rep.unavailable


def test_the_analyzer_never_reads_the_cardiologist_statements():
    src = (ROOT / "src/signals/ecg/twelve_lead_measure.py").read_text(encoding="utf-8")
    assert "ptbxl_12lead()" not in src and "scp_codes" not in src and "statements" not in src
    assert "twelve_lead_synth" not in src and "generador sintético" not in src


# --- lo que se ve ------------------------------------------------------------------------------------------

def test_the_report_view_separates_findings_from_measurements_cites_and_shows_the_validation():
    from app.supermodules.ecg_12.report_view import findings

    # la T negativa en I/V5–V6 del bloqueo de rama izquierda se mide y se muestra tal cual
    assert [c.key for c in findings(_rep("lbbb"))] == ["lbbb", "t_wave"]

    def _script():
        from src.signals.ecg.twelve_lead_measure import analyze_twelve_lead as analyze
        from src.signals.reference_recordings import ptbxl_12lead as load
        from app.supermodules.ecg_12.report_view import render_twelve_lead_report

        d = load()
        render_twelve_lead_report(analyze(d["records"]["lbbb"]["leads"], d["fs"], population="mujer"))

    at = AppTest.from_function(_script, default_timeout=120).run()
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Hallazgos automáticos:** Bloqueo de rama izquierda" in text
    assert "✅" not in text and "Recomendaciones" not in text
    captions = " ".join(c.value for c in at.caption)
    assert "Surawicz" in captions and "Validación con PTB-XL 1.0.3" in captions and "mediana" in captions
    assert not any("construyó el generador" in e.label for e in at.expander)


def _page():
    def _script():
        from app.supermodules.ecg_12.pages import render_views
        render_views()

    at = AppTest.from_function(_script, default_timeout=180).run()
    assert not at.exception, at.exception
    return at


def _select(at, part):
    box = next(b for b in at.selectbox if b.key == "ecglab_12_record")
    box.set_value(next(o for o in box.options if part.lower() in o.lower())).run()
    assert not at.exception, at.exception
    return at


def test_the_page_opens_on_the_real_normal_record_and_does_not_call_it_lbbb():
    at = _page()
    text = " ".join(m.value for m in at.markdown)
    assert "Hallazgos automáticos:** ninguno de los criterios evaluados se cumple" in text
    assert "LBBB" not in text and "pathological_q" not in text and "Recomendaciones Clínicas" not in text
    assert set(k for k in at.session_state["ecg_data"] if k != "time") == set(LEADS)
    assert not any(b.label.startswith("Generar") for b in at.button) and not at.slider
    assert any("PTB-XL" in c.value and "CC BY 4.0" in c.value for c in at.caption)


def test_the_page_finds_what_each_record_names():
    at = _page()
    for part, title in (("bloqueo completo de rama izquierda", "Bloqueo de rama izquierda"),
                        ("QT largo", "QTc prolongado"), ("taquicardia sinusal", "Taquicardia sinusal")):
        _select(at, part)
        summary = next(m.value for m in at.markdown if "Hallazgos automáticos" in m.value)
        assert title in summary, (part, summary)


def test_an_anonymized_age_is_not_shown_as_300_years():
    at = _select(_page(), "taquicardia sinusal")
    caption = next(c.value for c in at.caption if "ecg_id 108" in c.value)
    assert "300 años" not in caption and "más de 89 años" in caption


def test_the_old_analyzer_class_is_gone_and_the_axis_formula_stays():
    import src.signals.ecg.twelve_lead_analyzer as old

    assert not hasattr(old, "TwelveLeadEcgAnalyzer") and hasattr(old, "qrs_axis_from_net")
    page = (ROOT / "app/supermodules/ecg_12/page_content.py").read_text(encoding="utf-8")
    assert "TwelveLeadEcgGenerator(" not in page and "AdvancedEcgPatterns." not in page
    assert "generate_twelve_lead" not in page and not (ROOT / "src/signals/ecg/twelve_lead_synth.py").exists()
    assert np.isfinite(_rep("normal").axis.axis_degrees)
