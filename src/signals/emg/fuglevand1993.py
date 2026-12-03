"""Modelo de reclutamiento, descarga y fuerza de un grupo de motoneuronas: Fuglevand, Winter y Patla 1993.

Validación de simulaciones (2026-12-02, Art. I; pedido de Luis: «modelo publicado y validado»). Implementa las
ecuaciones 1-20 del artículo, leídas del PDF que entregó Luis (no de memoria). Lo que NO implementa: el EMG de
superficie, que en el artículo sale del modelo de potencial de unidad motora de Fuglevand 1992, que no está en ese
PDF. Por eso este módulo da fuerza y descargas, nunca una señal de EMG.

Fuente: Fuglevand AJ, Winter DA, Patla AE. Models of recruitment and rate coding organization in motor-unit pools.
J Neurophysiol 1993;70(6):2470-88. doi:10.1152/jn.1993.70.6.2470 (PMID 8120594).

Ecuaciones (numeración del artículo):
- Umbral de reclutamiento (1): RTE(i) = exp(a·i), a = ln(RR)/n.
- Frecuencia de descarga (2): FR = g_e·(E − RTE) + MFR si E ≥ RTE, hasta PFR(i) (5): PFR(i) = PFR1 − PFRD·RTE(i)/RTE(n).
- Excitación máxima (8): Emax = RTE(n) + (PFR(n) − MFR)/g_e.
- Variabilidad del intervalo (7): t_j = t_(j−1) + μ + μ·cv·Z, Z normal truncada en ±3.9.
- Sacudida (11): f(t) = P·t/T·exp(1 − t/T); fuerza pico (13) P(i) = exp(b·i), b = ln(RP)/n; tiempo de contracción
  (14-15) T(i) = TL·(1/P(i))^(1/c), c = log_RT(RP).
- Ganancia no lineal (16-17): con r = T/ISI, g = 1 si r ≤ 0.4; si no, g = [S(r)/r] / [S(0.4)/0.4], S(r) = 1 − exp(−2r³).
- Fuerza (18-20): cada descarga suma g·f(t − t_j); la fuerza del músculo es la suma de las unidades.

Valores típicos del texto: n = 120, MFR = 8 imp/s, cv = 0.2, RP = 100, RT = 3, TL = 90 ms, PFR1 = 35 y PFRD = 10 (la
figura 5: de 35 imp/s en la unidad 1 a 25 en la 120). **Lo que el texto no da:** la ganancia g_e ni el rango de
reclutamiento RR de las figuras 5 y 6. Con g_e = 1 imp/s por unidad de excitación, RR = 15 reproduce el límite de
reclutamiento de la figura 5 (46.9 % de Emax) y RR = 50 el de la figura 6 (74.6 %); otras parejas (g_e = 0.5 con
RR = 30 y 100) también los reproducen. Es una elección de BIOCORE y así se declara (`PARAMETER_NOTE`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np

CITATION = ("Fuglevand AJ, Winter DA, Patla AE. Models of recruitment and rate coding organization in motor-unit "
            "pools. J Neurophysiol 1993;70(6):2470-88. doi:10.1152/jn.1993.70.6.2470")
PMID = "8120594"
GAIN_KNEE = 0.4          # (16-17): por debajo de T/ISI = 0.4 la ganancia es 1
Z_LIMIT = 3.9            # (7): Z normal truncada
PARAMETER_NOTE = ("El artículo no da la ganancia g_e ni el rango de reclutamiento de sus figuras; BIOCORE usa "
                  "g_e = 1 y RR = 15 (rango estrecho) o 50 (amplio), que reproducen los límites de reclutamiento "
                  "publicados (46.9 % y 74.6 % de la excitación máxima); elección firmada por Luis el 2026-12-03. No hay EMG de superficie: el artículo lo "
                  "calcula con un modelo de 1992 que no está en la fuente.")


@dataclass(frozen=True)
class PoolParameters:
    n: int = 120
    rr: float = 15.0          # rango de umbrales (1); ver PARAMETER_NOTE
    g_e: float = 1.0          # ganancia excitación-frecuencia (2); ver PARAMETER_NOTE
    mfr: float = 8.0          # frecuencia mínima, imp/s
    pfr1: float = 35.0        # frecuencia pico de la unidad 1 (5)
    pfrd: float = 10.0        # diferencia de frecuencia pico entre la unidad 1 y la n (5)
    cv: float = 0.2           # coeficiente de variación del intervalo (7)
    rp: float = 100.0         # rango de fuerzas de sacudida (13)
    rt: float = 3.0           # rango de tiempos de contracción (14)
    tl_ms: float = 90.0       # tiempo de contracción más largo (14)


NARROW = PoolParameters(rr=15.0)   # figura 5
BROAD = PoolParameters(rr=50.0)    # figura 6


def recruitment_thresholds(p: PoolParameters = NARROW) -> np.ndarray:
    i = np.arange(1, p.n + 1)
    return np.exp(np.log(p.rr) / p.n * i)


def peak_firing_rates(p: PoolParameters = NARROW) -> np.ndarray:
    rte = recruitment_thresholds(p)
    return p.pfr1 - p.pfrd * rte / rte[-1]


def max_excitation(p: PoolParameters = NARROW) -> float:
    rte, pfr = recruitment_thresholds(p), peak_firing_rates(p)
    return float(rte[-1] + (pfr[-1] - p.mfr) / p.g_e)


def firing_rates(excitation_fraction: float, p: PoolParameters = NARROW) -> np.ndarray:
    """Frecuencia de descarga de cada unidad (imp/s) con una excitación constante, en fracción de Emax; 0 = no
    reclutada."""
    e = excitation_fraction * max_excitation(p)
    rte = recruitment_thresholds(p)
    fr = np.minimum(p.g_e * (e - rte) + p.mfr, peak_firing_rates(p))
    return np.where(e >= rte, fr, 0.0)


def twitch_parameters(p: PoolParameters = NARROW) -> Tuple[np.ndarray, np.ndarray]:
    """(P, T): fuerza pico de la sacudida (unidades arbitrarias, P(1) = 1) y tiempo de contracción (s)."""
    i = np.arange(1, p.n + 1)
    peak = np.exp(np.log(p.rp) / p.n * i)
    c = np.log(p.rp) / np.log(p.rt)
    return peak, p.tl_ms / 1000.0 * (1.0 / peak) ** (1.0 / c)


def _s(r):
    return 1.0 - np.exp(-2.0 * np.asarray(r, dtype=float) ** 3)


def gain(contraction_time_s: float, isi_s: float) -> float:
    """Ganancia de la descarga (16-17) según la tasa normalizada r = T/ISI."""
    r = contraction_time_s / isi_s
    if r <= GAIN_KNEE:
        return 1.0
    return float((_s(r) / r) / (_s(GAIN_KNEE) / GAIN_KNEE))


def spike_times(rate_hz: float, duration_s: float, cv: float, rng: np.random.Generator) -> np.ndarray:
    """Descargas con intervalo medio 1/rate y variabilidad (7)."""
    if rate_hz <= 0:
        return np.array([])
    mu = 1.0 / rate_hz
    times, t = [], float(rng.uniform(0, mu))
    while t < duration_s:
        times.append(t)
        z = float(np.clip(rng.standard_normal(), -Z_LIMIT, Z_LIMIT))
        t += mu + mu * cv * z
    return np.asarray(times)


def unit_force(spikes: np.ndarray, peak: float, t_c: float, duration_s: float, fs: float) -> np.ndarray:
    """Fuerza de una unidad (18-19): suma de sacudidas con su ganancia por el intervalo previo."""
    t = np.arange(int(duration_s * fs)) / fs
    force = np.zeros_like(t)
    tail = 5.0 * t_c * 4          # la sacudida es despreciable después de ~20 tiempos de contracción
    for j, tj in enumerate(spikes):
        isi = spikes[j] - spikes[j - 1] if j > 0 else np.inf
        g = gain(t_c, isi) if np.isfinite(isi) else 1.0
        k0, k1 = int(tj * fs), min(len(t), int((tj + tail) * fs) + 1)
        dt = t[k0:k1] - tj
        dt = np.clip(dt, 0, None)
        force[k0:k1] += g * peak * dt / t_c * np.exp(1.0 - dt / t_c)
    return force


def muscle_force(excitation_fraction: float, p: PoolParameters = NARROW, duration_s: float = 10.0,
                 fs: float = 1000.0, seed: Optional[int] = 0) -> np.ndarray:
    """Fuerza del músculo (20) con excitación constante, en unidades arbitrarias."""
    rng = np.random.default_rng(seed)
    rates = firing_rates(excitation_fraction, p)
    peak, tc = twitch_parameters(p)
    total = np.zeros(int(duration_s * fs))
    for i in np.nonzero(rates)[0]:
        total += unit_force(spike_times(rates[i], duration_s, p.cv, rng), peak[i], tc[i], duration_s, fs)
    return total
