"""Extrae los 13 registros de PTB-XL que usa el laboratorio de 12 derivaciones (validación de simulaciones, 2026-12-02).

Sustituye al trazado sintético de `src/signals/ecg/twelve_lead_synth.py` (sin modelo publicado y validado: el modelo de
dipolo validado más cercano, Clifford 2010, no modela infartos ni bloqueos de rama).

Uso (con los archivos originales de PTB-XL 1.0.3 en --raw, la carpeta que contiene records500/):

    python tools/build_ptbxl_references.py --raw RUTA/ptb-xl/1.0.3 --out data/reference_signals

Antes de extraer, cada .hea y .dat se compara con su línea de SHA256SUMS.txt de PTB-XL 1.0.3; si una no coincide, se
detiene. Las señales se guardan SIN cambiar: PTB-XL las digitaliza a 1000 cuentas/mV en 16 bits, y el npz guarda esas
mismas cuentas (paso 0.001 mV), a 500 muestras/s, los 10 s completos.

Cómo se eligió cada registro (`select_records`, regla fija, sin mirar el trazado): de `ptbxl_database.csv`, los
registros validados por una persona (`validated_by_human`) sin ruido estático, ruido en ráfagas, deriva de la línea de
base, problemas de electrodos, latidos extra ni marcapasos anotados, que tienen la declaración pedida (las de ritmo,
que PTB-XL anota con verosimilitud 0, por presencia; las diagnósticas, con verosimilitud 100; los infartos, además, en
el estadio I de `infarction_stadium1`); de esos, el que tiene menos declaraciones además de la pedida y del ritmo
sinusal (SR) y, si empatan, el `ecg_id` menor.

Licencia: Creative Commons Attribution 4.0 International (leída en https://physionet.org/content/ptb-xl/ el
2026-12-02). Citas: Wagner P, Strodthoff N, Bousseljot RD, et al. PTB-XL, a large publicly available
electrocardiography dataset. Sci Data. 2020;7(1):154. doi:10.1038/s41597-020-0495-6 (PMID 32451379); y PhysioNet
doi:10.13026/kfzx-aw45.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os

import numpy as np

KEY = "ptbxl_12lead"
LICENSE = "CC BY 4.0"
CITATION = ("Wagner P, Strodthoff N, Bousseljot RD, Kreiseler D, Lunze FI, Samek W, Schaeffter T. PTB-XL, a large "
            "publicly available electrocardiography dataset. Sci Data. 2020;7(1):154. doi:10.1038/s41597-020-0495-6. "
            "PhysioNet (versión 1.0.3): doi:10.13026/kfzx-aw45.")
NOISE_COLUMNS = ("static_noise", "burst_noise", "baseline_drift", "electrodes_problems", "extra_beats", "pacemaker")

# (clave del escenario, declaración SCP de PTB-XL, solo infarto en estadio I)
WANTED = (
    ("normal", "NORM", False),
    ("tachycardia", "STACH", False),
    ("bradycardia", "SBRAD", False),
    ("inferior_mi", "IMI", True),
    ("anterior_mi", "ASMI", True),
    ("anterolateral_mi", "ALMI", True),
    ("rbbb", "CRBBB", False),
    ("lbbb", "CLBBB", False),
    ("lvh", "LVH", False),
    ("af", "AFIB", False),
    ("flutter", "AFLT", False),
    ("wpw", "WPW", False),
    ("long_qt", "LNGQT", False),
)


def select_records(db, statements) -> dict:
    """La regla del docstring. `db` = ptbxl_database.csv, `statements` = scp_statements.csv (índice = código)."""
    codes = db.scp_codes.apply(ast.literal_eval)
    clean = db[db[list(NOISE_COLUMNS)].isna().all(axis=1) & (db.validated_by_human == True)]  # noqa: E712
    rhythm = set(statements.index[statements.rhythm == 1.0])
    chosen = {}
    for key, code, acute in WANTED:
        c = codes.loc[clean.index]
        if code in rhythm:
            ok = c.apply(lambda d: code in d)
        else:
            ok = c.apply(lambda d: d.get(code, 0) == 100)
        if acute:
            ok &= clean.infarction_stadium1 == "Stadium I"
        cand = clean[ok].assign(extra=c[ok].apply(lambda d: len(set(d) - {"SR", code}))).sort_values(["extra", "ecg_id"])
        row = cand.iloc[0]
        chosen[key] = {"ecg_id": int(row.ecg_id), "code": code, "file": row.filename_hr, "n_candidates": int(len(cand))}
    return chosen


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def build(raw: str, out_dir: str) -> None:
    import pandas as pd
    import wfdb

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
    chosen = select_records(db, statements)
    by_id = db.set_index("ecg_id")
    arrays, records = {}, {}
    leads = None
    for key, sel in chosen.items():
        for ext in ("hea", "dat"):
            rel = f"{sel['file']}.{ext}"
            if _sha256(os.path.join(raw, rel)) != sums[rel]:
                raise SystemExit(f"{rel} no coincide con SHA256SUMS.txt")
        rec = wfdb.rdrecord(os.path.join(raw, sel["file"]), physical=False)
        if rec.fs != 500 or rec.sig_len != 5000 or any(g != 1000.0 for g in rec.adc_gain) or any(rec.baseline):
            raise SystemExit(f"{sel['file']}: formato inesperado")
        leads = leads or list(rec.sig_name)
        if list(rec.sig_name) != leads:
            raise SystemExit(f"{sel['file']}: derivaciones en otro orden")
        arrays[key] = rec.d_signal.astype(np.int16)
        row = by_id.loc[sel["ecg_id"]]
        codes = ast.literal_eval(row.scp_codes)
        records[key] = dict(sel, codes=codes,
                            statements={c: statements.loc[c, "description"] for c in codes if c in statements.index},
                            stadium=str(row.infarction_stadium1), age=float(row.age), sex=int(row.sex),
                            sha256_dat=sums[f"{sel['file']}.dat"])
    meta = {"title": "PTB-XL 1.0.3, 13 registros de 12 derivaciones", "fs": 500.0, "units": "mV", "step": 0.001,
            "leads": leads, "records": records, "citation": CITATION, "license": LICENSE,
            "detail": "Registros reales de 10 s, sin filtrar ni remuestrear; cada uno elegido por una regla fija (ver "
                      "tools/build_ptbxl_references.py). Las etiquetas son las declaraciones SCP de PTB-XL, validadas "
                      "por cardiólogos."}
    arrays["meta"] = np.frombuffer(json.dumps(meta, ensure_ascii=False).encode("utf-8"), dtype=np.uint8)
    path = os.path.join(out_dir, f"{KEY}.npz")
    np.savez_compressed(path, **arrays)
    print(f"- {KEY}: {os.path.getsize(path) / 1024:.0f} KB, {len(records)} registros")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.raw, args.out)
