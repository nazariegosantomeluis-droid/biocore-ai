"""Frecuencia respiratoria por conteo de respiraciones: «Count-orig» de Schäfer y Kratky 2008.

Validación de simulaciones (2026-12-02, Art. I). Sustituye, sobre registros reales, al detector que se había
calibrado con el generador respiratorio de BIOCORE (borrado: no implementaba un modelo publicado y validado). En el
registro drive02 ese detector daba intervalos con una desviación de 51 s; este método da la misma frecuencia que el
pico del espectro (prueba en `tests/test_breath_count.py`).

Método, tal como lo describe Charlton 2016 (tabla 2, técnica E_T4, y apartado 2.1). Schäfer y Kratky 2008 lo
aplicaron a señales de respiración de PhysioNet; Charlton 2016 lo evaluó sobre señales respiratorias sacadas del ECG y
del pulso, contra un sensor de presión oronasal, en 39 personas sanas:

1. Filtro pasabanda con cortes de −3 dB en 4 y 60 respiraciones por minuto (el mismo filtro de Charlton 2016).
2. Se quita la tendencia (media cero) y se buscan picos y valles.
3. Umbral = 0.2 × el percentil 75 de los valores de los picos; se ignoran los picos por debajo.
4. Una respiración válida = dos picos consecutivos separados por un solo valle, y ese valle por debajo de cero.
5. FR = 60 / la duración media de las respiraciones válidas.

Regla firmada D1 de la plataforma: con menos de 3 respiraciones la FR es «no disponible», nunca 0. El filtro es un
Butterworth de orden 2 aplicado ida y vuelta (`filtfilt`), que deja el corte de −3 dB en las frecuencias pedidas para
cada pasada en un solo sentido; Charlton 2016 no fija el tipo ni el orden del filtro.

Fuentes:
- Schäfer A, Kratky KW. Estimation of breathing rate from respiratory sinus arrhythmia: comparison of various methods.
  Ann Biomed Eng. 2008;36(3):476-85. doi:10.1007/s10439-007-9428-1 (PMID 18188703).
- Charlton PH, Bonnici T, Tarassenko L, et al. An assessment of algorithms to estimate respiratory rate from the
  electrocardiogram and photoplethysmogram. Physiol Meas. 2016;37(4):610-26. doi:10.1088/0967-3334/37/4/610
  (PMID 27027672).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.signal import butter, filtfilt

BAND_BPM = (4.0, 60.0)              # Charlton 2016, apartado 2.1
PEAK_THRESHOLD_FRACTION = 0.2       # Count-orig: 0.2 × percentil 75 de los picos
PEAK_THRESHOLD_PERCENTILE = 75.0
MIN_BREATHS = 3                     # regla D1 de la plataforma

METHOD_LABEL = "Count-orig de Schäfer y Kratky 2008, como lo implementó Charlton 2016"
CITATION = ("Schäfer A, Kratky KW. Ann Biomed Eng 2008;36(3):476-85, doi:10.1007/s10439-007-9428-1; "
            "Charlton PH, et al. Physiol Meas 2016;37(4):610-26, doi:10.1088/0967-3334/37/4/610")


@dataclass(frozen=True)
class BreathCount:
    """Resultado del conteo. `rate_bpm` es None (con `reason`) si hay menos de `MIN_BREATHS` respiraciones."""

    filtered: np.ndarray
    threshold: float
    breaths: tuple                  # pares (índice del pico inicial, índice del pico final)
    durations_s: np.ndarray
    rate_bpm: Optional[float]
    reason: str = ""

    @property
    def n_breaths(self) -> int:
        return len(self.breaths)

    @property
    def duration_sd_s(self) -> Optional[float]:
        """Desviación estándar muestral de las duraciones (descriptiva)."""
        return float(np.std(self.durations_s, ddof=1)) if len(self.durations_s) >= 2 else None


def bandpass(x: np.ndarray, fs: float) -> np.ndarray:
    lo, hi = (b / 60.0 for b in BAND_BPM)
    if hi >= fs / 2:
        raise ValueError(f"la frecuencia de muestreo ({fs:g}/s) no admite el corte de {BAND_BPM[1]:g} resp/min")
    b, a = butter(2, [lo, hi], btype="band", fs=fs)
    x = np.asarray(x, dtype=float)
    return filtfilt(b, a, x - np.mean(x))


def _extrema(y: np.ndarray):
    peaks = np.where((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:]))[0] + 1
    troughs = np.where((y[1:-1] < y[:-2]) & (y[1:-1] <= y[2:]))[0] + 1
    return peaks, troughs


def count_orig(x: np.ndarray, fs: float) -> BreathCount:
    """Cuenta respiraciones con Count-orig. `x` es la señal respiratoria cruda, `fs` su frecuencia de muestreo."""
    y = bandpass(x, fs)
    peaks, troughs = _extrema(y)
    empty = np.array([], dtype=float)
    if len(peaks) < 2:
        return BreathCount(y, float("nan"), (), empty, None, "la señal no tiene dos picos respiratorios")
    threshold = PEAK_THRESHOLD_FRACTION * float(np.percentile(y[peaks], PEAK_THRESHOLD_PERCENTILE))
    kept = peaks[y[peaks] > threshold]
    breaths = []
    for p0, p1 in zip(kept[:-1], kept[1:]):
        between = troughs[(troughs > p0) & (troughs < p1)]
        if len(between) == 1 and y[between[0]] < 0:
            breaths.append((int(p0), int(p1)))
    durations = np.array([(p1 - p0) / fs for p0, p1 in breaths], dtype=float)
    if len(breaths) < MIN_BREATHS:
        return BreathCount(y, threshold, tuple(breaths), durations, None,
                           f"se contaron {len(breaths)} respiraciones válidas; hacen falta al menos {MIN_BREATHS}")
    return BreathCount(y, threshold, tuple(breaths), durations, 60.0 / float(np.mean(durations)))


def round_half_up(x: float) -> int:
    """Redondeo con .5 hacia arriba (regla D1 antes de la banda NEWS2); no el redondeo bancario de `round()`."""
    return int(np.floor(x + 0.5))
