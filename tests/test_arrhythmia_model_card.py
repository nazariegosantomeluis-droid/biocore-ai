"""Tarjeta del modelo de la clasificación de latidos (2026-12-03, Art. I): de Chazal 2004 y la red bayesiana.

El panel muestra EXACTAMENTE las cifras de results.json; la evaluación usa registros que los modelos no vieron; las
medidas de la tabla V se comprueban con la matriz que publica el propio artículo (tabla VIII → tabla VII).
"""

import json
from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

from domain.physiology.ml import arrhythmia_evaluation as ae
from src.ml import dechazal2004 as D
from src.ml.beat_bayes_net import NODES, BeatBayesNet

RESULTS = json.loads(ae.RESULTS_PATH.read_text(encoding="utf-8"))


def _card_script():
    from app.main import render_arrhythmia_model_card

    render_arrhythmia_model_card()


def _card_missing_script():
    from app.main import render_arrhythmia_model_card

    render_arrhythmia_model_card("no/existe/results.json")


def _texts(at):
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [w.value for w in at.warning])


def _pct(v):
    return "no disponible" if v is None else f"{v:.1f} %"


def test_table_v_measures_reproduce_the_papers_table_vii_from_its_table_viii():
    cm = np.array([[38444, 1904, 303, 3509, 98], [173, 1395, 252, 16, 1], [117, 321, 2504, 176, 103],
                   [33, 1, 7, 347, 0], [4, 0, 3, 0, 0]])
    m = D.aami_measures(cm)
    for k in ("VEB", "SVEB"):
        for name in ("sensibilidad", "vpp", "fpr", "exactitud"):
            assert abs(m[k][name] - D.PUBLISHED_DS2_IX[k][name]) < 0.06, (k, name)   # 4.65 se publicó como 4.7


def test_the_panel_shows_exactly_the_numbers_of_results_json():
    at = AppTest.from_function(_card_script).run(timeout=60)
    assert not at.exception
    cv = at.dataframe[0].value.to_dict("records")
    for row, (cfg, v) in zip(cv, RESULTS["dechazal2004"]["validacion_cruzada_ds1"].items()):
        assert row["Configuración"] == cfg
        assert row["Exactitud"] == f"{_pct(v['medidas']['exactitud'])} ({_pct(v['publicado']['exactitud'])})"
    ds2 = at.dataframe[1].value.to_dict("records")
    assert ds2[0]["VEB sensibilidad"] == _pct(RESULTS["dechazal2004"]["ds2"]["medidas"]["VEB"]["sensibilidad"])
    assert ds2[1]["SVEB VPP"] == _pct(D.PUBLISHED_DS2_IX["SVEB"]["vpp"])
    assert ds2[2]["VEB VPP"] == _pct(RESULTS["red_bayesiana"]["ds2"]["medidas"]["VEB"]["vpp"])
    text = _texts(at)
    assert "No apto para diagnóstico" in text and "ecgpuwave" in text and "PMID 15248536" in text
    assert "Criterio BIOCORE" not in text


def test_the_network_answers_the_evidence_the_student_picks():
    at = AppTest.from_function(_card_script).run(timeout=60)
    net = BeatBayesNet.from_dict(RESULTS["red_bayesiana"]["red"])
    prior = [r["Probabilidad"] for r in at.dataframe[2].value.to_dict("records")]
    assert prior == [f"{100 * p:.1f} %" for p in net.posterior({})]
    at.selectbox(key="beat_bn_forma_qrs").set_value(4).run()
    post = [r["Probabilidad"] for r in at.dataframe[2].value.to_dict("records")]
    assert post == [f"{100 * p:.1f} %" for p in net.posterior({"forma_qrs": 4})] and post != prior


def test_posterior_is_a_distribution_and_marginalises_an_unobserved_parent():
    net = BeatBayesNet.from_dict(RESULTS["red_bayesiana"]["red"])
    for ev in ({}, {"pausa": 4}, dict(zip(NODES, (0, 4, 4, 4)))):
        p = net.posterior(ev)
        assert np.isclose(p.sum(), 1) and (p > 0).all()
    assert np.allclose(net.posterior({}), np.array([D.PRIORS[c] for c in D.CLASSES]))


def test_without_results_the_panel_says_not_available_and_does_not_fail():
    at = AppTest.from_function(_card_missing_script).run(timeout=60)
    assert not at.exception
    assert "Sin dato" in " ".join(m.value for m in at.markdown)
    assert not at.dataframe


def test_evaluation_records_are_not_in_the_training_records_and_counts_match():
    d = RESULTS["datos"]
    train, test = set(d["registros_entrenamiento"]), set(d["registros_evaluacion"])
    assert train == set(D.DS1) and test == set(D.DS2) and not train & test
    assert not (train | test) & set(ae.EXCLUDED_PACED)
    for key in ("dechazal2004", "red_bayesiana"):
        cm = RESULTS[key]["ds2"]["matriz_confusion"]
        assert sum(map(sum, cm)) == sum(d["latidos_evaluacion"].values())
    # Tabla II: BIOCORE extrae casi los mismos latidos que el artículo (diferencia < 0.2 %).
    for ds, key in (("DS1", "latidos_entrenamiento"), ("DS2", "latidos_evaluacion")):
        assert abs(sum(d[key].values()) - D.PUBLISHED_BEATS[ds]) / D.PUBLISHED_BEATS[ds] < 0.002


def test_weighted_lda_follows_equations_2_to_5():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (1000, 2)), rng.normal(3, 1, (50, 2))])
    y = np.array(["N"] * 1000 + ["V"] * 50)
    m = D.WeightedLDA.fit(X, y)
    assert m.weights == {"N": 0.4, "V": 1.0}                         # 400/N_k solo si N_k > 400
    assert np.allclose(m.means[0], X[:1000].mean(0))
    p = m.predict_proba(np.array([[0.0, 0.0], [3.0, 3.0]]))
    assert np.allclose(p.sum(1), 1) and p[0, 0] > 0.9 and p[1, 2] > 0.9
    assert np.allclose(D.combine([p, p]).sum(1), 1)


def test_no_personal_paths_in_the_card_results_or_code():
    for path in (ae.RESULTS_DIR / "MODEL_CARD.md", ae.RESULTS_PATH, Path(ae.__file__)):
        text = path.read_text(encoding="utf-8")
        assert "C:/Users" not in text and "luisn" not in text, path


def test_beat_features_follow_section_iv_d():
    fs = D.FS
    x = np.zeros(int(20 * fs))
    pos = (np.arange(1, 19) * fs).astype(int)
    pos[9] -= int(0.3 * fs)                                            # un latido prematuro
    for p in pos:
        x[p] = 1.0
    symbols = ["N"] * len(pos)
    symbols[9] = "A"
    b = D.beat_features({"A": x}, pos, symbols)
    k = list(b.samples).index(pos[9])
    assert b.labels[k] == "S"
    assert np.isclose(b.rr[k, 0], 0.7) and np.isclose(b.rr[k, 1], 1.3)            # RR previo y siguiente
    assert np.isclose(b.rr[k, 2], np.mean(np.diff(pos) / fs))                     # RR promedio del registro
    assert b.morph["A"].shape[1] == 18 and b.morph["A"][k, 3] == 1.0              # FP−50 ms + 3 × 16.7 ms = FP
    assert len(b.labels) == len(pos) - 2                                           # sin el primero ni el último
    y = D.preprocess(np.sin(2 * np.pi * 0.1 * np.arange(int(10 * fs)) / fs))      # deriva de 0.1 Hz
    assert abs(y[int(2 * fs):int(8 * fs)]).max() < 0.2                             # la línea de base lenta se va
