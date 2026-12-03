"""Las señales de varias placas en la hora de la computadora, con sus avisos (laboratorio multisensor, 2026-12-03).

Cada placa se lleva a la hora de la computadora con la recta de su reloj (`clock.fit_lower_line`, Moon 1999), sin
remuestrear: cada señal conserva su frecuencia y sus muestras. Una muestra perdida (salto del índice de la placa) queda
como hueco, no como señal corrida.

Avisos de sincronía (texto listo para la pantalla). Los umbrales de `SyncHeuristics` son de ingeniería de los equipos
(cuándo dejar de confiar en la alineación), no juicios fisiológicos:
- sin alinear: el ajuste no tiene suficientes llegadas (y por qué);
- no manda datos desde hace N s;
- muestras perdidas;
- desincronía: las llegadas recientes quedan antes de lo que permite la recta ajustada con las anteriores (una llegada
  no puede adelantarse a su muestra: la placa se reinició o se saltó muestras sin contarlas);
- la frecuencia medida está lejos de la que declara la placa.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np

from hardware.sync.clock import ClockFit, fit_lower_line, host_time


@dataclass(frozen=True)
class SyncHeuristics:
    min_span_s: float = 10.0        # llegadas necesarias para separar la deriva del retardo
    stale_s: float = 2.0            # sin datos por más de esto: la placa dejó de mandar
    below_line_ms: float = 5.0      # llegadas antes de la recta por más de esto: desincronía
    rate_mismatch: float = 0.01     # frecuencia medida a más de 1 % de la declarada


@dataclass(frozen=True)
class AlignedStream:
    key: str
    name: str
    unit: str
    t_rel_s: np.ndarray             # segundos respecto de `now` (≤ 0), con NaN en los huecos
    values: np.ndarray              # (n,) o (canales, n), con NaN en los huecos
    fit: ClockFit
    issues: Tuple[str, ...]


def _insert_gaps(idx: np.ndarray, t: np.ndarray, v: np.ndarray):
    gaps = np.flatnonzero(np.diff(idx) > 1)
    if gaps.size == 0:
        return t, v
    t = np.insert(t, gaps + 1, (t[gaps] + t[gaps + 1]) / 2.0)
    v = np.insert(v, gaps + 1, np.nan, axis=1)
    return t, v


def _desync(index: np.ndarray, arrival: np.ndarray, fs_nominal: float, heur: SyncHeuristics) -> Optional[str]:
    cut = index.min() + (index.max() - index.min()) * 2.0 / 3.0
    old, new = index <= cut, index > cut
    if new.sum() == 0:
        return None
    fit_old = fit_lower_line(index[old], arrival[old], fs_nominal, min_span_s=heur.min_span_s)
    if not fit_old.ok:
        return None
    ahead_ms = float((host_time(fit_old, index[new]) - arrival[new]).max() * 1000.0)
    if ahead_ms > heur.below_line_ms:
        return (f"desincronía: las llegadas recientes quedan {ahead_ms:.0f} ms antes de lo que permite el reloj "
                "ajustado de la placa (pudo reiniciarse o saltarse muestras sin contarlas)")
    return None


def align_stream(key: str, name: str, unit: str, values, indices, clock_points: Sequence[Tuple[float, int]],
                 fs_nominal: float, now: float, window_s: float, last_data_age_s: Optional[float] = None,
                 lost: int = 0, heuristics: SyncHeuristics = SyncHeuristics()) -> AlignedStream:
    """Las últimas `window_s` de una placa en la hora de la computadora (`now`, el mismo reloj de `clock_points`)."""
    v = np.asarray(values, dtype=float)
    one_channel = v.ndim == 1
    v = v[None, :] if one_channel else v
    idx = np.asarray(indices, dtype=np.int64)
    issues = []
    if last_data_age_s is not None and last_data_age_s > heuristics.stale_s:
        issues.append(f"no manda datos desde hace {last_data_age_s:.0f} s")
    if lost:
        issues.append(f"{lost} muestras perdidas (saltos del contador de la placa); en la gráfica quedan como hueco")

    if clock_points:
        arrival, last = (np.asarray(a, dtype=float) for a in zip(*clock_points))
    else:
        arrival, last = np.zeros(0), np.zeros(0)
    fit = fit_lower_line(last, arrival, fs_nominal, min_span_s=heuristics.min_span_s)
    empty = np.zeros((v.shape[0], 0))
    if not fit.ok or idx.size == 0 or idx.size != v.shape[1]:
        reason = fit.reason if not fit.ok else "las muestras no traen su índice de placa"
        issues.insert(0, f"sin alinear: {reason}")
        return AlignedStream(key, name, unit, np.zeros(0), empty[0] if one_channel else empty, fit, tuple(issues))

    if abs(fit.fs / fs_nominal - 1.0) > heuristics.rate_mismatch:
        issues.append(f"la placa toma {fit.fs:.0f} muestras/s y declara {fs_nominal:g}")
    jump = _desync(last, arrival, fs_nominal, heuristics)
    if jump:
        issues.append(jump)

    t_rel = host_time(fit, idx) - now
    keep = t_rel >= -window_s
    t_rel, v_keep = _insert_gaps(idx[keep], t_rel[keep], v[:, keep])
    return AlignedStream(key, name, unit, t_rel, v_keep[0] if one_channel else v_keep, fit, tuple(issues))
