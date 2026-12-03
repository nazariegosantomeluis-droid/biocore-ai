"""Contrasta el analizador de 12 derivaciones con las lecturas de los cardiólogos de PTB-XL (2026-12-02, Art. I).

El analizador (`src/signals/ecg/twelve_lead_measure.py`) encuentra las ondas con umbrales técnicos propios de BIOCORE
que solo se habían probado contra el trazado sintético (borrado el 2026-12-02). Esta herramienta lo corre sobre
registros reales y cuenta, por criterio, en cuántos registros de cada declaración de PTB-XL se cumplió, y qué midió
en los ECG normales. El resultado queda en `data/reference_signals/ptbxl_12lead_validation.json`, que la página
muestra junto a cada hallazgo (`src/signals/ecg/twelve_lead_validation.py`).

Muestra (regla fija, sin mirar el trazado): para cada una de las 13 declaraciones de `build_ptbxl_references.WANTED`
(y para las dos taquicardias supraventriculares de `EXTRA_RHYTHMS`, que solo aportan su FC a los escenarios de
arritmia), los primeros `PER_CLASS` registros por `ecg_id` con la misma regla de limpieza y de declaración que eligió
el registro que se muestra (validados por una persona, sin ruido anotado). Cada .hea y .dat se compara con su línea de
SHA256SUMS.txt antes de leerlo. Los umbrales que dependen del sexo y la edad se aplican con el sexo y la edad que
anota PTB-XL (las edades de más de 89 años vienen como 300; cuentan como 40 o más).

Uso (la carpeta --raw contiene ptbxl_database.csv, scp_statements.csv, SHA256SUMS.txt y records500/ de PTB-XL 1.0.3):

    python tools/validate_twelve_lead_ptbxl.py --raw RUTA/ptb-xl/1.0.3 --out data/reference_signals

Es una comparación con etiquetas de diagnóstico, no con mediciones de referencia de cada intervalo: PTB-XL anota
qué ve el cardiólogo, no cuánto mide el PR o el QT.
"""

from __future__ import annotations

import argparse
import ast
import datetime
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.build_ptbxl_references import CITATION, NOISE_COLUMNS, WANTED, _sha256  # noqa: E402

PER_CLASS = 40
# Ritmos que no muestra la página pero que dan la FC citada de los escenarios de arritmia (2026-12-02, escenarios
# citados): taquicardia supraventricular (SVTAC) y paroxística (PSVT), con la misma regla de selección.
EXTRA_RHYTHMS = (("svt", "SVTAC", False), ("psvt", "PSVT", False))
OUT_NAME = "ptbxl_12lead_validation.json"


def select_sample(db, statements, per_class: int = PER_CLASS) -> dict:
    codes = db.scp_codes.apply(ast.literal_eval)
    clean = db[db[list(NOISE_COLUMNS)].isna().all(axis=1) & (db.validated_by_human == True)]  # noqa: E712
    rhythm = set(statements.index[statements.rhythm == 1.0])
    out = {}
    for key, code, acute in WANTED + EXTRA_RHYTHMS:
        c = codes.loc[clean.index]
        ok = c.apply(lambda d: code in d) if code in rhythm else c.apply(lambda d: d.get(code, 0) == 100)
        if acute:
            ok &= clean.infarction_stadium1 == "Stadium I"
        sel = clean[ok].sort_values("ecg_id").head(per_class)
        out[key] = {"code": code, "records": [
            {"ecg_id": int(r.ecg_id), "file": r.filename_hr, "sex": int(r.sex), "age": float(r.age)}
            for r in sel.itertuples()]}
    return out


def population(sex: int, age: float) -> str:
    if sex == 1:
        return "mujer"
    return "hombre_40_o_mas" if age >= 40 else "hombre_menor_40"


def _pct(values) -> list:
    v = np.asarray([x for x in values if x is not None], dtype=float)
    if v.size == 0:
        return [None, None, None, 0]
    return [round(float(p), 1) for p in np.percentile(v, [10, 50, 90])] + [int(v.size)]


def validate(raw: str, out_dir: str, per_class: int = PER_CLASS) -> dict:
    import pandas as pd
    import wfdb

    from src.signals.ecg.twelve_lead_measure import analyze_twelve_lead

    sums = {}
    with open(os.path.join(raw, "SHA256SUMS.txt"), encoding="utf-8") as f:
        for line in f:
            digest, path = line.split(maxsplit=1)
            sums[path.strip()] = digest
    for name in ("ptbxl_database.csv", "scp_statements.csv"):
        if _sha256(os.path.join(raw, name)) != sums[name]:
            raise SystemExit(f"{name} no coincide con SHA256SUMS.txt")
    db = pd.read_csv(os.path.join(raw, "ptbxl_database.csv"))
    statements = pd.read_csv(os.path.join(raw, "scp_statements.csv"), index_col=0)
    sample = select_sample(db, statements, per_class)

    criteria: dict = {}
    measures: dict = {}
    for key, cls in sample.items():
        pr, qrs, qtc, hr = [], [], [], []
        for r in cls["records"]:
            for ext in ("hea", "dat"):
                rel = f"{r['file']}.{ext}"
                if _sha256(os.path.join(raw, rel)) != sums[rel]:
                    raise SystemExit(f"{rel} no coincide con SHA256SUMS.txt")
            rec = wfdb.rdrecord(os.path.join(raw, r["file"]))
            leads = {n: rec.p_signal[:, i] for i, n in enumerate(rec.sig_name)}
            rep = analyze_twelve_lead(leads, float(rec.fs), population=population(r["sex"], r["age"]))
            hr.append(rep.heart_rate_bpm)
            pr.append(rep.pr_ms)
            qrs.append(rep.qrs_ms)
            qtc.append(rep.qtc_ms)
            for c in rep.criteria:
                counts = criteria.setdefault(c.key, {}).setdefault(key, [0, 0, 0])
                counts[{True: 0, None: 1, False: 2}[c.met]] += 1
        measures[key] = {
            "n": len(cls["records"]),
            "hr_bpm": _pct(hr), "pr_ms": _pct(pr), "qrs_ms": _pct(qrs), "qtc_ms": _pct(qtc),
            "pr_over_200": sum(1 for v in pr if v is not None and v > 200),
            "qtc_le_390": sum(1 for v in qtc if v is not None and v <= 390),
        }
    result = {
        "date": datetime.date.today().isoformat(),
        "dataset": "PTB-XL 1.0.3",
        "per_class": per_class,
        "rule": ("Primeros registros por ecg_id, validados por una persona, sin ruido anotado, con la declaración pedida "
                 "(ver tools/validate_twelve_lead_ptbxl.py)."),
        "classes": {k: {"code": v["code"], "ecg_ids": [r["ecg_id"] for r in v["records"]]} for k, v in sample.items()},
        "criteria": criteria,          # criterio -> clase -> [cumple, no evaluable, no cumple]
        "measures": measures,          # clase -> percentiles 10/50/90 y n de PR, QRS y QTc; conteos
        "citation": CITATION,
    }
    path = os.path.join(out_dir, OUT_NAME)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"- {OUT_NAME}: {sum(len(v['records']) for v in sample.values())} registros")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-class", type=int, default=PER_CLASS)
    args = ap.parse_args()
    validate(args.raw, args.out, args.per_class)
