"""El reloj de una placa frente al de la computadora (laboratorio multisensor, 2026-12-03; Art. I).

Cada placa cuenta sus muestras (`seq`) con su propio cristal y la computadora anota a qué hora llegan. La hora de
llegada es la hora en que se tomó la muestra más un retardo que nunca es negativo (USB, búfer del sistema, el hilo de
lectura). Entonces la recta `hora = t0 + índice / fs` que mejor describe el reloj de la placa es la que queda POR DEBAJO
de todas las llegadas y, entre esas, la más cercana a ellas: el método de programación lineal de

    Moon SB, Skelly P, Towsley D. Estimation and removal of clock skew from network delay measurements. IEEE INFOCOM
    1999 (informe técnico UM-CS-1998-043, UMass Amherst).

Minimizar la suma de distancias a la recta con la recta por debajo de todos los puntos equivale a llevar la recta lo más
arriba posible en la media de los índices; la solución es el borde de la envolvente convexa inferior que contiene esa
media (se comprueba contra `scipy.optimize.linprog` en `tests/test_sync_clock.py`).

Lo que el ajuste da y lo que no (se declara así en la pantalla):
- SÍ: la frecuencia real de la placa (su deriva frente a la que declara) y la dispersión del retardo sobre la recta
  (la parte variable del retardo, como dice el artículo).
- NO: el retardo fijo. `t0` incluye el retardo mínimo de esa placa, y si dos placas tienen retardos fijos distintos,
  esa diferencia no se ve con el reloj de la computadora. No es una exactitud de alineación.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

CITATION = ("Moon SB, Skelly P, Towsley D. Estimation and removal of clock skew from network delay measurements. "
            "IEEE INFOCOM 1999 (informe técnico UM-CS-1998-043, UMass Amherst)")
MIN_SPAN_S = 5.0          # con menos de 5 s de llegadas la deriva no se distingue del retardo (elección de ingeniería)


@dataclass(frozen=True)
class ClockFit:
    ok: bool
    reason: str = ""                       # por qué no hay ajuste (vacío si lo hay)
    t0: Optional[float] = None             # hora de la computadora del índice 0 (incluye el retardo mínimo)
    fs: Optional[float] = None             # muestras por segundo medidas con el reloj de la computadora
    fs_nominal: Optional[float] = None     # las que declara la placa
    drift_ppm: Optional[float] = None
    spread_ms_median: Optional[float] = None
    spread_ms_p95: Optional[float] = None
    n_points: int = 0
    span_s: float = 0.0


def _lower_hull(x: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Índices (en el orden de x creciente) de la envolvente convexa inferior; x sin repetidos."""
    hull: list = []
    for i in range(x.size):
        while len(hull) >= 2:
            a, b = hull[-2], hull[-1]
            # b sobra si queda por encima (o sobre) la recta de a a i
            if (t[b] - t[a]) * (x[i] - x[a]) >= (t[i] - t[a]) * (x[b] - x[a]):
                hull.pop()
            else:
                break
        hull.append(i)
    return np.asarray(hull)


def fit_lower_line(index, arrival_s, fs_nominal: float, min_span_s: float = 0.0) -> ClockFit:
    """La recta bajo todas las llegadas (Moon 1999). `index`: índice de placa de la muestra que llegó; `arrival_s`: su
    hora de llegada en la computadora. Sin datos suficientes devuelve `ok=False` con el motivo."""
    x = np.asarray(index, dtype=float).ravel()
    t = np.asarray(arrival_s, dtype=float).ravel()
    if x.size == 0 or x.size != t.size:
        return ClockFit(False, "no hay llegadas que ajustar")
    order = np.argsort(x, kind="stable")
    x, t = x[order], t[order]
    ux, first = np.unique(x, return_index=True)
    if ux.size < 2:
        return ClockFit(False, "todas las llegadas traen un solo índice de placa", n_points=int(x.size))
    span_s = float((ux[-1] - ux[0]) / fs_nominal)
    if span_s < min_span_s:
        return ClockFit(False, f"solo hay {span_s:.1f} s de llegadas; se necesitan {min_span_s:g} s para separar la "
                               "deriva del retardo", n_points=int(x.size), span_s=span_s)
    ut = np.minimum.reduceat(t, first)        # para cada índice, la llegada más temprana (las demás quedan arriba)
    hull = _lower_hull(ux, ut)
    xm = float(x.mean())
    k = int(np.searchsorted(ux[hull], xm, side="right")) - 1
    k = min(max(k, 0), hull.size - 2)
    i, j = hull[k], hull[k + 1]
    slope = (ut[j] - ut[i]) / (ux[j] - ux[i])
    if not slope > 0:
        return ClockFit(False, "las llegadas no avanzan con el índice de la placa", n_points=int(x.size),
                        span_s=span_s)
    t0 = float(ut[i] - slope * ux[i])
    residual_ms = (t - (t0 + slope * x)) * 1000.0
    fs = 1.0 / slope
    return ClockFit(
        True, "", t0=t0, fs=float(fs), fs_nominal=float(fs_nominal),
        drift_ppm=float((fs / fs_nominal - 1.0) * 1e6),
        spread_ms_median=float(np.median(residual_ms)), spread_ms_p95=float(np.percentile(residual_ms, 95)),
        n_points=int(x.size), span_s=span_s,
    )


def host_time(fit: ClockFit, index) -> np.ndarray:
    """Hora de la computadora (s) de los índices de placa, con la recta del ajuste."""
    if not fit.ok:
        raise ValueError(f"sin ajuste del reloj: {fit.reason}")
    return fit.t0 + np.asarray(index, dtype=float) / fit.fs
