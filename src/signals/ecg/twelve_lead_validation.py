"""Lo que midió la validación del analizador de 12 derivaciones con PTB-XL (2026-12-02, Art. I).

Lee `data/reference_signals/ptbxl_12lead_validation.json`, que escribe `tools/validate_twelve_lead_ptbxl.py`: en
cuántos registros de cada declaración de PTB-XL se cumplió cada criterio y qué midió el analizador en los ECG
normales. Si el archivo no está, todo devuelve None y la página no inventa cifras.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Optional

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                    "data", "reference_signals", "ptbxl_12lead_validation.json")

# Criterio -> clases de PTB-XL cuya declaración dice lo mismo (o casi: PTB-XL llama bradicardia sinusal a < 60 lpm
# y el criterio de Kusumoto 2018 es < 50 lpm; los infartos son los del estadio I).
CRITERION_CLASSES = {
    "sinus_tachycardia": ("tachycardia",),
    "sinus_bradycardia": ("bradycardia",),
    "stemi": ("inferior_mi", "anterior_mi", "anterolateral_mi"),
    "rbbb": ("rbbb",),
    "lbbb": ("lbbb",),
    "lvh": ("lvh",),
    "qtc": ("long_qt",),
}
CLASS_ES = {
    "normal": "ECG normales", "tachycardia": "con taquicardia sinusal", "bradycardia": "con bradicardia sinusal",
    "inferior_mi": "con infarto inferior en estadio I", "anterior_mi": "con infarto anteroseptal en estadio I",
    "anterolateral_mi": "con infarto anterolateral en estadio I", "rbbb": "con bloqueo completo de rama derecha",
    "lbbb": "con bloqueo completo de rama izquierda", "lvh": "con hipertrofia ventricular izquierda",
    "af": "con fibrilación auricular", "flutter": "con flutter auricular", "wpw": "con Wolff-Parkinson-White",
    "long_qt": "con QT largo",
}


@lru_cache(maxsize=1)
def load() -> Optional[dict]:
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _of(n: int, total: int, cls: str) -> str:
    return f"{n} de {total} registros {CLASS_ES[cls]}" if cls != "normal" else f"{n} de {total} {CLASS_ES[cls]}"


def criterion_line(key: str) -> Optional[str]:
    """«Validación con PTB-XL: se cumplió en …» para un criterio, o None si no hay validación."""
    v = load()
    if v is None or key not in v["criteria"]:
        return None
    counts = v["criteria"][key]
    parts = []
    for cls in CRITERION_CLASSES.get(key, ()):
        if cls in counts:
            parts.append(_of(counts[cls][0], sum(counts[cls]), cls))
    if "normal" in counts:
        parts.append(_of(counts["normal"][0], sum(counts["normal"]), "normal"))
    if not parts:
        return None
    return (f"Validación con {v['dataset']} (lecturas de cardiólogos): el analizador lo marcó en "
            + "; en ".join(parts) + ".")


def normal_measures_line() -> Optional[str]:
    """Las medianas que midió el analizador en los ECG normales de la validación."""
    v = load()
    m = (v or {}).get("measures", {}).get("normal")
    if not m:
        return None
    return (f"En {m['n']} ECG normales de {v['dataset']}, el analizador midió (mediana): PR {m['pr_ms'][1]:.0f} ms, "
            f"QRS {m['qrs_ms'][1]:.0f} ms, QTc {m['qtc_ms'][1]:.0f} ms; el PR pasó de 200 ms en {m['pr_over_200']} y "
            f"el QTc quedó en 390 ms o menos en {m['qtc_le_390']}. Úsalo para saber cuánto confiar en el PR y el QT de "
            "este registro.")


def normal_count(field: str) -> Optional[tuple]:
    """(conteo, n) de un conteo de los ECG normales («pr_over_200», «qtc_le_390»)."""
    v = load()
    m = (v or {}).get("measures", {}).get("normal")
    return (m[field], m["n"]) if m and field in m else None
