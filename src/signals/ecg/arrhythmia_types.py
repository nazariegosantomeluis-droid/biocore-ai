"""
Tipos de arritmia -- FUENTE ÚNICA (Unificación 1, 2026-10-31).

Reemplaza a "arritmia" genérico, que no es un diagnóstico sino una categoría
que promediaba fisiologías distintas, y a las cinco tablas paralelas que lo
simulaban con números propios (el preset "Arritmia" FC 95/HRV 15; el
`SimulationEngine` con FC ~ N(110, 30) sin semilla; ECG-12 con FA a 112 fijo;
el entrenador con FA a ~128; `fibrilacion_estres` 75->145). Este módulo es puro
(sin imports del proyecto) para que lo consuman todos sin ciclos:
`SimulationEngine`, `DigitalTwinOrganism`, ECG-12 y el entrenador ECG.
Cada consumidor puede dibujar su propia señal; la FC sale de aquí.

Variabilidad DECLARADA (opción B): cada tipo declara su rango de FC y si es
regular o irregular. Una "instancia" es el par (tipo, semilla): la FC es una
función determinista de la semilla dentro del rango declarado, y la UI muestra
rango, semilla y valor. Un tipo regular mantiene una sola FC durante todo el
episodio; uno irregular la cambia entre horizontes, siempre dentro del rango.
Ningún clic produce un paciente distinto sin que la semilla y el rango estén a
la vista.

ESTADO DE VALIDACIÓN (2026-12-02, escenarios citados): la FC de cada tipo es la mediana y el rango p10–p90 de la
FC medida en registros reales de PTB-XL con esa declaración de cardiólogo (`SOURCE`). Son ECG de reposo de un
hospital: la FA de PTB-XL es, sobre todo, FA con la frecuencia controlada. Antes eran rangos propuestos sin cita.

Extrasístoles (EV/EA) NO están: sus signos vitales son normales (la FC media no
cambia) y el UPS no tiene descriptor de ritmo, así que un escenario de signos
vitales no tendría nada que distinguirlo de "sano". Necesitan una forma de onda
con salvas prematuras, no una FC; se añaden con su propio generador si se firma.

LÍMITE DEL UPS (declarado): el UPS no modela ritmo, solo FC. El único evento que dispara
depende de la FC: `pulse_news2_3_points`, la banda de 3 puntos NEWS2 del pulso (≤ 40 o
≥ 131 lpm, `clinical.calculators.news2_pulse_score`; fase 0, 2026-11-13), así que
`ups_hr_event` describe cuándo ese evento acompaña al tipo, no un evento propio del tipo.
Los códigos `ARR_*_ON` propuestos requieren un descriptor de ritmo en el esquema del UPS
(decisión pendiente) y NO existen todavía. Un test verifica cada `ups_hr_event` contra el builder real.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

# Escenarios citados (2026-12-02, tanda R6): la FC de cada tipo es la mediana y el rango p10–p90 de la FC que el
# analizador midió en registros de PTB-XL 1.0.3 con esa declaración de cardiólogo (`tools/validate_twelve_lead_ptbxl.py`
# → `data/reference_signals/ptbxl_12lead_validation.json`, `measures[<clase>].hr_bpm`; una prueba lo compara). Antes eran
# rangos propuestos sin cita.
VALIDATION_STATUS = "PTBXL_MEASURED"
VALIDATION_LABEL = "FC medida en registros de PTB-XL"
SOURCE = ("PTB-XL 1.0.3 (Wagner P, et al. Sci Data 2020;7:154, doi:10.1038/s41597-020-0495-6; CC BY 4.0): FC medida "
          "por BIOCORE en ECG de reposo de 10 s con esa declaración de cardiólogo")

# `ups_hr_event`: cuándo el evento por FC del UPS acompaña a este tipo, dado su rango.
EVENT_ALWAYS = "siempre"
EVENT_DEPENDS_ON_HR = "segun_fc"
EVENT_NEVER = "nunca"


@dataclass(frozen=True)
class ArrhythmiaType:
    key: str
    label: str
    nominal_hr_bpm: float   # mediana de la FC medida en PTB-XL (la instancia de la semilla 0)
    hr_min_bpm: float       # percentil 10
    hr_max_bpm: float       # percentil 90
    n_records: int
    ptbxl_class: str        # clase de `ptbxl_12lead_validation.json`
    irregular: bool  # False: una sola FC por episodio; True: varía entre instantes dentro del rango
    morphology: str
    ups_hr_event: str
    reversal: str  # tratamiento / reversión que la plataforma puede simular

    @property
    def regularity_label(self) -> str:
        return "irregularmente irregular" if self.irregular else "regular"


ARRHYTHMIA_TYPES: Dict[str, ArrhythmiaType] = {
    t.key: t for t in (
        ArrhythmiaType(
            "afib", "Fibrilación auricular", 89.9, 58.0, 120.2, 40, "af", True,
            "sin onda P, línea de base temblorosa, RR irregularmente irregular",
            EVENT_NEVER, "control de frecuencia / cardioversión",
        ),
        ArrhythmiaType(
            "aflutter", "Flutter auricular", 140.4, 60.8, 156.6, 37, "flutter", False,
            "ondas F en sierra; la conducción (2:1, 3:1…) varía entre registros",
            EVENT_DEPENDS_ON_HR, "adenosina (revela las ondas F) / cardioversión",
        ),
        ArrhythmiaType(
            "svt", "Taquicardia supraventricular", 157.8, 127.3, 181.7, 22, "svt", False,
            "QRS estrecho",
            EVENT_DEPENDS_ON_HR, "maniobras vagales / adenosina",
        ),
        ArrhythmiaType(
            "sbrady", "Bradicardia sinusal", 48.5, 43.8, 57.9, 40, "bradycardia", False,
            "onda P antes de cada QRS, ritmo regular",
            EVENT_NEVER, "atropina / marcapasos",
        ),
    )
}

# Unificación 3 (2026-11-05): ritmos sinusales con FC canónica que NO son escenarios del simulador (el simulador y el
# juego diagnóstico de la Academia enumeran ARRHYTHMIA_TYPES). Mismo dataclass, misma `instance_hr`/`declare_instance`/
# `get_type`. Definición clínica: FC sinusal en reposo > 100 lpm.
SINUS_RHYTHM_TYPES: Dict[str, ArrhythmiaType] = {
    t.key: t for t in (
        ArrhythmiaType(
            "stachy", "Taquicardia sinusal", 108.2, 101.7, 121.5, 40, "tachycardia", False,
            "onda P antes de cada QRS, ritmo regular, QRS estrecho",
            EVENT_NEVER, "tratar la causa (fiebre, dolor, hipovolemia, ansiedad)",
        ),
    )
}

# Ritmo sinusal normal (no es una arritmia): FC de reposo del adulto, mismos cortes que usan
# `clinical/calculators.py` y el analizador de ECG-12 (60-100 lpm).
SINUS_NORMAL_RANGE_BPM: Tuple[float, float] = (60.0, 100.0)

_ALL_TYPES: Dict[str, ArrhythmiaType] = {**ARRHYTHMIA_TYPES, **SINUS_RHYTHM_TYPES}


def get_type(key: str) -> ArrhythmiaType:
    try:
        return _ALL_TYPES[key]
    except KeyError:
        raise ValueError(f"Tipo de ritmo desconocido: {key!r}. Disponibles: {sorted(_ALL_TYPES)}") from None


def instance_hr(key: str, seed: int = 0, slot: int = 0) -> float:
    """FC (lpm) de la instancia (tipo, semilla) en el instante `slot`. Semilla 0 = la mediana de PTB-XL; otra
    semilla, un valor dentro del rango p10–p90. Función pura: mismos argumentos, mismo valor. Un tipo regular ignora
    `slot`."""
    t = get_type(key)
    if int(seed) == 0 and int(slot) == 0:
        return t.nominal_hr_bpm
    entropy = [int(seed), int(slot)] if t.irregular else [int(seed)]
    return float(np.random.default_rng(entropy).uniform(t.hr_min_bpm, t.hr_max_bpm))


def declare_instance(key: str, seed: int, slots: Tuple[int, ...]) -> str:
    """Texto que la UI muestra: rango declarado, regularidad, semilla y la FC de esta instancia."""
    t = get_type(key)
    valores = sorted({round(instance_hr(key, seed, s)) for s in slots}) if t.irregular else [round(instance_hr(key, seed))]
    return (
        f"{t.label}: FC mediana {t.nominal_hr_bpm:.0f} lpm (p10–p90 {t.hr_min_bpm:.0f}–{t.hr_max_bpm:.0f}) en "
        f"{t.n_records} ECG de reposo de PTB-XL con esa declaración, {t.regularity_label}. "
        f"Esta instancia (semilla {seed}): {', '.join(str(v) for v in valores)} lpm. La semilla 0 es la mediana; otra "
        f"semilla da otro valor dentro del rango p10–p90. [{VALIDATION_LABEL}]"
    )
