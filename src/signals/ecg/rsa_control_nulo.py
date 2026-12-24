"""Control nulo de la RSA: ¿la FC sigue a ESTA respiración más de lo que lo haría por azar? (2026-12-23, fase 2)

Qué responde. `detect_rsa()` mide la amplitud y la fase de la oscilación de la FC a la frecuencia respiratoria, pero
una FC que oscila a esa frecuencia por otra causa daría la misma lectura. Este control mide la coherencia cuadrada
entre la respiración y la FC instantánea a la frecuencia respiratoria y la compara con la de datos sustitutos: la misma
respiración desplazada en el tiempo (circularmente, al menos una ventana de análisis), que conserva el espectro de
las dos señales y rompe la relación de tiempo entre ellas [Lancaster2018]. La relación se reporta solo si la coherencia
real supera a la de los sustitutos (p ≤ α).

Qué no es. Es una ASOCIACIÓN observada, no una causa, y no es un índice de tono vagal ni un dato clínico. No escribe
en el UPS (eso espera la decisión K6 y su fila en `DERIVED_CONTRACT`).

Limitación medida (tests/test_rsa_control_nulo.py): con una respiración estrictamente periódica, como la del generador
sintético de `rsa.py`, desplazarla solo cambia la fase, la coherencia de los sustitutos es tan alta como la real y el
control no puede separar acoplamiento de coincidencia. Entonces no declara acoplamiento y lo dice en `note`. Con
respiración real, cuya frecuencia varía de un ciclo a otro, el control sí separa los casos.

α = 0.05 es la convención estadística del contraste, no un umbral clínico. La `seed` hace reproducible el resultado.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.signal import coherence, welch

from .rsa import HF_BAND_HZ, MIN_RSA_DURATION_S, RR_INTERP_FS_HZ

RSA_NULL_METHOD = 'rsa-control-nulo/1'
RSA_NULL_CITATION = (
    'Datos sustitutos para probar el acoplamiento, la sincronización y la coherencia entre sistemas [Lancaster2018]'
)
ALPHA = 0.05
N_SURROGATES = 199                # p mínimo = 1/200 = 0.005
_MIN_SEGMENTS = 8                 # segmentos de Welch (50 % de traslape) para que la coherencia no sea trivial
_NPERSEG_MAX, _NPERSEG_MIN = 256, 32


@dataclass(frozen=True)
class RsaNullResult:
    available: bool
    coherence: Optional[float] = None
    null_median: Optional[float] = None
    null_p95: Optional[float] = None
    p_value: Optional[float] = None
    exceeds_null: bool = False
    respiratory_freq_hz: Optional[float] = None
    n_surrogates: int = 0
    window_s: Optional[float] = None
    alpha: float = ALPHA
    seed: Optional[int] = None
    method: str = RSA_NULL_METHOD
    reason: Optional[str] = None
    note: str = ''


def _nperseg(n: int) -> Optional[int]:
    largo = _NPERSEG_MAX
    while largo >= _NPERSEG_MIN:
        if n >= (_MIN_SEGMENTS + 1) * largo / 2:
            return largo
        largo //= 2
    return None


def _coh_at(x: np.ndarray, y: np.ndarray, nperseg: int, f0: float) -> float:
    f, c = coherence(x, y, fs=RR_INTERP_FS_HZ, nperseg=nperseg)
    return float(c[np.argmin(np.abs(f - f0))])


def rsa_null_test(r_peak_times_s: np.ndarray, respiration: Optional[np.ndarray], resp_fs: float,
                  n_surrogates: int = N_SURROGATES, alpha: float = ALPHA, seed: int = 0) -> RsaNullResult:
    peaks = np.asarray(r_peak_times_s, dtype=float).ravel()
    duration_s = float(peaks[-1] - peaks[0]) if peaks.size >= 2 else 0.0

    def declined(reason: str, **partial) -> RsaNullResult:
        return RsaNullResult(available=False, reason=reason, alpha=alpha, seed=seed, **partial)

    if respiration is None or np.asarray(respiration).size < 2 or float(np.std(respiration)) < 1e-9:
        return declined('sin señal respiratoria simultánea -- el control compara la FC con la respiración')
    if peaks.size < 3:
        return declined(f'{peaks.size} latidos -- se necesitan al menos 3 para una serie RR')
    if duration_s < MIN_RSA_DURATION_S:
        return declined(f'{duration_s:.0f}s de latidos -- se necesitan al menos {MIN_RSA_DURATION_S:.0f}s, como en '
                        '`detect_rsa`')

    respiration = np.asarray(respiration, dtype=float)
    f_resp, p_resp = welch(respiration - respiration.mean(), fs=resp_fs, nperseg=respiration.size)
    resp_freq = float(f_resp[np.argmax(p_resp)])
    if not HF_BAND_HZ[0] <= resp_freq <= HF_BAND_HZ[1]:
        return declined(f'frecuencia respiratoria {resp_freq * 60:.1f} rpm fuera de la banda HF '
                        f'({HF_BAND_HZ[0] * 60:.0f}-{HF_BAND_HZ[1] * 60:.0f} rpm)', respiratory_freq_hz=resp_freq)

    # La misma rejilla que `detect_rsa`: cada RR fechado en el punto medio de su intervalo, spline cúbico a 4 Hz.
    beat_times = (peaks[:-1] + peaks[1:]) / 2.0
    beat_hr = 60.0 / np.diff(peaks)
    grid = np.arange(beat_times[0], beat_times[-1], 1.0 / RR_INTERP_FS_HZ)
    hr = CubicSpline(beat_times, beat_hr)(grid)
    resp = np.interp(grid, np.arange(respiration.size) / resp_fs, respiration)
    hr, resp = hr - hr.mean(), resp - resp.mean()

    # Ventanas de la mitad del registro, sin costura: el sustituto compara la FC de una ventana con la respiración de
    # otra, desplazada al menos `nperseg`. Un desplazamiento circular (np.roll) cose el final con el principio y ese
    # salto de fase baja la coherencia de los sustitutos aun sin acoplamiento (medido al escribir este módulo).
    largo = grid.size // 2
    nperseg = _nperseg(largo)
    if nperseg is None or grid.size - largo <= nperseg:
        return declined(f'{grid.size / RR_INTERP_FS_HZ:.0f}s de serie -- media ventana no alcanza para '
                        f'{_MIN_SEGMENTS} segmentos de coherencia', respiratory_freq_hz=resp_freq)

    real = _coh_at(resp[:largo], hr[:largo], nperseg, resp_freq)
    rng = np.random.default_rng(seed)
    nulos = np.empty(n_surrogates)
    for k in range(n_surrogates):
        d = int(rng.integers(nperseg, grid.size - largo + 1))
        if rng.random() < 0.5:                                    # respiración adelantada o atrasada
            nulos[k] = _coh_at(resp[d:d + largo], hr[:largo], nperseg, resp_freq)
        else:
            nulos[k] = _coh_at(resp[:largo], hr[d:d + largo], nperseg, resp_freq)
    p = float((1 + np.sum(nulos >= real)) / (1 + n_surrogates))
    exceeds = p <= alpha
    mediana, p95 = float(np.median(nulos)), float(np.percentile(nulos, 95))

    if exceeds:
        note = ('La FC sigue a esta respiración más que a la misma respiración desplazada: asociación observada, '
                'no una causa ni un índice de tono vagal.')
    elif mediana >= real * 0.9:
        note = ('Los sustitutos dan casi la misma coherencia que el registro: la respiración es tan regular que '
                'desplazarla no rompe la relación, y el control no puede separar acoplamiento de coincidencia.')
    else:
        note = 'La coherencia no supera a la de la respiración desplazada: no se reporta una relación.'

    return RsaNullResult(available=True, coherence=real, null_median=mediana, null_p95=p95, p_value=p,
                         exceeds_null=exceeds, respiratory_freq_hz=resp_freq, n_surrogates=n_surrogates,
                         window_s=nperseg / RR_INTERP_FS_HZ, alpha=alpha, seed=seed, note=note)
