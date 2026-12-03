"""Evaluación del clasificador de latidos: de Chazal 2004 y la red bayesiana de BIOCORE (2026-12-03; Art. I).

Reemplaza la evaluación del clasificador LightGBM de 8 rasgos de amplitud (F1 macro 0.30 entre pacientes; decisión de
Luis del 2026-12-03: «Método de de Chazal 2004»). Dos modelos, el mismo protocolo del artículo:

* `src/ml/dechazal2004.py`: el discriminante lineal ponderado de de Chazal, O'Dwyer y Reilly 2004 en sus
  configuraciones sin segmentación del latido (III, VII y XI). Se compara con la tabla VI del artículo (validación
  cruzada por registro en DS1) y se mide en DS2. La configuración IX del artículo (la que mide en DS2) necesita la
  segmentación de «ecgpuwave», que BIOCORE no tiene: sus cifras se muestran como referencia, no como reproducción.
* `src/ml/beat_bayes_net.py`: una red bayesiana discreta aprendida en DS1 y medida en DS2.

Medidas: tabla V del artículo (VEB, SVEB y multiclase, «gross»). Datos: MIT-BIH Arrhythmia Database (PhysioNet
`mitdb`, ODC-By 1.0), fuera de git en CACHE_DIR/mitdb (variable BIOCORE_CACHE_DIR o `.cache/biocore`); los 144
archivos se comprueban contra SHA256SUMS.txt antes de usarse.

Reproducir:  python -m domain.physiology.ml.arrhythmia_evaluation
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = Path(os.environ.get("BIOCORE_CACHE_DIR") or (REPO_ROOT / ".cache" / "biocore"))
RESULTS_DIR = REPO_ROOT / "docs" / "validation" / "arrhythmia_classifier"
RESULTS_PATH = RESULTS_DIR / "results.json"
EXCLUDED_PACED = (102, 104, 107, 217)
DS2_CONFIGURATION = "XI"          # la configuración sin segmentación con mejor exactitud en la tabla VI


def _verify_checksums(mitdb_dir: Path, records) -> None:
    sums = {}
    for line in (mitdb_dir / "SHA256SUMS.txt").read_text().splitlines():
        h, _, name = line.partition(" ")
        sums[name.strip()] = h
    for r in records:
        for ext in ("dat", "hea", "atr"):
            name = f"{r}.{ext}"
            got = hashlib.sha256((mitdb_dir / name).read_bytes()).hexdigest()
            if sums.get(name) != got:
                raise ValueError(f"{name}: la suma SHA-256 no coincide con SHA256SUMS.txt")


def load_beats(mitdb_dir: Path, records):
    import wfdb

    from src.ml import dechazal2004 as D

    out = {}
    for r in records:
        path = str(mitdb_dir / str(r))
        rec, ann = wfdb.rdrecord(path), wfdb.rdann(path, "atr")
        sig = {"A": D.preprocess(rec.p_signal[:, 0]), "B": D.preprocess(rec.p_signal[:, 1])}
        out[r] = D.beat_features(sig, ann.sample, ann.symbol, record=r)
    return out


def _r(x):
    return None if x is None else round(float(x), 1)


def _measures(cm) -> dict:
    from src.ml.dechazal2004 import aami_measures

    return {k: {kk: _r(vv) for kk, vv in v.items()} for k, v in aami_measures(np.asarray(cm)).items()}


def evaluate(mitdb_dir: Path, out_dir: Path = RESULTS_DIR) -> dict:
    import scipy

    from src.ml import dechazal2004 as D
    from src.ml.beat_bayes_net import STRUCTURE_NOTE, BeatBayesNet

    assert not set(D.DS1) & set(D.DS2), "DS1 y DS2 deben ser disjuntos"
    _verify_checksums(mitdb_dir, D.DS1 + D.DS2)
    beats = load_beats(mitdb_dir, D.DS1 + D.DS2)
    ds1, ds2 = [beats[r] for r in D.DS1], [beats[r] for r in D.DS2]
    y2 = np.concatenate([b.labels for b in ds2])

    cv = {}
    for config in D.CONFIGURATIONS:
        cm = D.cross_validate_by_record(ds1, config)
        cv[config] = {"matriz_confusion": cm.tolist(), "medidas": _measures(cm)["multiclase"],
                      "publicado": D.PUBLISHED_DS1_CV[config]}
    models = D.fit_configuration(ds1, DS2_CONFIGURATION)
    cm_ds2 = D.confusion(y2, D.predict_configuration(models, ds2))

    cm_bn_cv = np.zeros((5, 5), dtype=int)
    for i, held in enumerate(ds1):
        cm_bn_cv += D.confusion(held.labels, BeatBayesNet.fit([b for j, b in enumerate(ds1) if j != i]).predict([held]))
    net = BeatBayesNet.fit(ds1)
    cm_bn = D.confusion(y2, net.predict(ds2))

    counts = lambda bs: {c: int(sum((b.labels == c).sum() for b in bs)) for c in D.CLASSES}
    results = {
        "fecha": _dt.date.today().isoformat(),
        "uso_previsto": "Educativo. No apto para diagnóstico ni para decisiones clínicas.",
        "datos": {
            "base": "MIT-BIH Arrhythmia Database (PhysioNet mitdb), 360 muestras/s, dos derivaciones",
            "registros_entrenamiento": list(D.DS1), "registros_evaluacion": list(D.DS2),
            "registros_excluidos_marcapasos": list(EXCLUDED_PACED),
            "latidos_entrenamiento": counts(ds1), "latidos_evaluacion": counts(ds2),
            "latidos_publicados": D.PUBLISHED_BEATS,
            "verificacion": "los 144 archivos coinciden con SHA256SUMS.txt (cinco espejos independientes coinciden "
                            "en esas sumas)",
        },
        "dechazal2004": {
            "cita": D.CITATION, "pmid": D.PMID,
            "codigo": "src/ml/dechazal2004.py",
            "elecciones_de_biocore": list(D.CHOICES),
            "no_reproducido": "La configuración IX (la que el artículo mide en DS2) necesita la segmentación de cada "
                              "latido con «ecgpuwave»; BIOCORE no la tiene. Sus cifras van solo como referencia.",
            "validacion_cruzada_ds1": cv,
            "ds2": {"configuracion": DS2_CONFIGURATION, "matriz_confusion": cm_ds2.tolist(),
                    "medidas": _measures(cm_ds2)},
            "publicado_ds2_configuracion_IX": D.PUBLISHED_DS2_IX,
            "modelo": {lead: m.to_dict() for lead, m in models.items()},
        },
        "red_bayesiana": {
            "codigo": "src/ml/beat_bayes_net.py",
            "estructura": STRUCTURE_NOTE,
            "validacion_cruzada_ds1": {"matriz_confusion": cm_bn_cv.tolist(), "medidas": _measures(cm_bn_cv)["multiclase"]},
            "ds2": {"matriz_confusion": cm_bn.tolist(), "medidas": _measures(cm_bn)},
            "red": net.to_dict(),
        },
        "versiones": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return results


def load_results(path: Path = RESULTS_PATH) -> dict | None:
    """Lee results.json; None si no existe (la UI dice «no disponible» con el motivo)."""
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mitdb", type=Path, default=CACHE_DIR / "mitdb", help="carpeta con los registros de mitdb")
    ap.add_argument("--out", type=Path, default=RESULTS_DIR)
    a = ap.parse_args()
    r = evaluate(a.mitdb, a.out)
    print(json.dumps({"dechazal_ds2": r["dechazal2004"]["ds2"]["medidas"],
                      "red_bayesiana_ds2": r["red_bayesiana"]["ds2"]["medidas"]}, ensure_ascii=False, indent=1))
