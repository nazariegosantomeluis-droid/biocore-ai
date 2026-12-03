"""Clasificación de latidos de de Chazal, O'Dwyer y Reilly 2004 (validación de simulaciones, 2026-12-03; Art. I).

Fuente, leída del PDF que entregó Luis (no de memoria): de Chazal P, O'Dwyer M, Reilly RB. Automatic classification of
heartbeats using ECG morphology and heartbeat interval features. IEEE Trans Biomed Eng 2004;51(7):1196-206.
doi:10.1109/TBME.2004.827359 (PMID 15248536).

Lo que se implementa tal como lo describe el artículo:
- Clases AAMI (tabla I) y división DS1/DS2 de los 44 registros sin marcapasos (tabla II).
- Filtrado (sección IV-A): mediana de 200 ms y luego de 600 ms para estimar la línea de base, que se resta; un filtro FIR
  de 12 coeficientes de rizado igual con el punto de −3 dB en 35 Hz.
- Puntos fiduciales: las anotaciones de la base (sección IV-B), no un detector.
- Rasgos de intervalos RR (sección IV-D.1): RR previo, RR siguiente, RR promedio del registro y RR promedio local.
- Morfología de intervalo fijo, grupo 3 (sección IV-D.3.b): 10 muestras entre FP−50 ms y FP+100 ms (60 Hz) y 8 entre
  FP+150 ms y FP+500 ms (20 Hz), por interpolación lineal, en mV sin escalar.
- Discriminante lineal con verosimilitud ponderada (ecuaciones 2-4; w_k = 400/N_k si N_k > 400, si no 1), probabilidades
  previas 10/41 para N, S, V y F y 1/41 para Q (ecuación 5) y combinación de dos clasificadores por producto (ecuación 6).
- Medidas de la tabla V (VEB, SVEB y multiclase, estadísticas «gross»).

Lo que NO se implementa (y por qué): la configuración IX que el artículo evalúa en DS2 usa la segmentación de cada
latido (inicio y fin del QRS, fin de la T, presencia de P) del programa «ecgpuwave» de Laguna; BIOCORE no lo tiene. Por
eso aquí van las configuraciones sin segmentación: III (derivación A, FS3), VII (derivación B, FS7) y XI (A + B), que el
artículo sí reporta con validación cruzada por registro en DS1 (tabla VI). Lo que el texto no fija y BIOCORE eligió está
en `CHOICES`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

CITATION = ("de Chazal P, O'Dwyer M, Reilly RB. Automatic classification of heartbeats using ECG morphology and "
            "heartbeat interval features. IEEE Trans Biomed Eng 2004;51(7):1196-206. doi:10.1109/TBME.2004.827359")
PMID = "15248536"
FS = 360.0
CLASSES = ("N", "S", "V", "F", "Q")
# Tabla I: tipos de latido de MIT-BIH → clase AAMI.
AAMI = {"N": "N", "L": "N", "R": "N", "e": "N", "j": "N",
        "A": "S", "a": "S", "J": "S", "S": "S",
        "V": "V", "E": "V",
        "F": "F",
        "/": "Q", "f": "Q", "Q": "Q"}
# Anotaciones de latido de MIT-BIH (las de la tabla I más «B», «r», «n», «?» y «!»); el resto (ritmo, ruido, «x»…) no.
BEAT_SYMBOLS = frozenset("NLRBAaJSVrFejnE/fQ?!")
# Tabla II.
DS1 = (101, 106, 108, 109, 112, 114, 115, 116, 118, 119, 122, 124, 201, 203, 205, 207, 208, 209, 215, 220, 223, 230)
DS2 = (100, 103, 105, 111, 113, 117, 121, 123, 200, 202, 210, 212, 213, 214, 219, 221, 222, 228, 231, 232, 233, 234)
PRIORS = {"N": 10 / 41, "S": 10 / 41, "V": 10 / 41, "F": 10 / 41, "Q": 1 / 41}
WEIGHT_CAP = 400

CHOICES = (
    "El texto no da las bandas del FIR de 12 coeficientes, solo su punto de −3 dB (35 Hz): BIOCORE usa una transición "
    "de 40 Hz y mueve el borde de paso hasta que la ganancia en 35 Hz es 1/√2 (rizado de paso de ~5 %), y lo aplica "
    "centrado (media muestra de retraso).",
    "«El promedio de las diez RR que rodean al latido»: BIOCORE toma las 5 anteriores y las 5 siguientes.",
    "Latidos que entran: los de las 15 anotaciones de la tabla I con un latido antes y otro después y con sus dos "
    "ventanas dentro del registro; el RR se mide contra cualquier anotación de latido (también «!», aleteo "
    "ventricular), para no inventar pausas donde la base no marca latidos de la tabla I.",
)

# Tabla VI (validación cruzada por registro, DD1, 22 pliegues en DS1), en %.
PUBLISHED_DS1_CV = {
    "III": {"exactitud": 81.8, "especificidad": 86.5, "S": 56.5, "V": 39.1, "F": 16.1, "Q": 12.5},
    "VII": {"exactitud": 83.0, "especificidad": 88.1, "S": 30.4, "V": 39.9, "F": 32.1, "Q": 0.0},
    "XI": {"exactitud": 86.2, "especificidad": 91.2, "S": 54.7, "V": 40.0, "F": 26.0, "Q": 0.0},
}
# Tabla VII(a), fila «gross», configuración IX en DS2 (con segmentación: no se reproduce aquí), en %.
PUBLISHED_DS2_IX = {"SVEB": {"exactitud": 94.6, "sensibilidad": 75.9, "vpp": 38.5, "fpr": 4.7},
                    "VEB": {"exactitud": 97.4, "sensibilidad": 77.7, "vpp": 81.9, "fpr": 1.2}}
# Tabla II: latidos extraídos.
PUBLISHED_BEATS = {"DS1": 51020, "DS2": 49711}

CONFIGURATIONS = {"III": ("A",), "VII": ("B",), "XI": ("A", "B")}
RR_FEATURES = ("rr_previo_s", "rr_siguiente_s", "rr_promedio_s", "rr_local_s")
MORPH_FEATURES = tuple(f"qrs_{i}" for i in range(10)) + tuple(f"t_{i}" for i in range(8))


# --------------------------------------------------------------------------------------------- filtrado
FIR_TRANSITION_HZ = 40.0     # ancho de la transición (ver CHOICES)


def _fir_35hz(fs: float = FS) -> np.ndarray:
    """12 coeficientes, rizado igual (Parks-McClellan), con el borde de la banda de paso ajustado por bisección hasta
    que la ganancia en 35 Hz es 1/√2 (−3 dB)."""
    from scipy.signal import freqz, remez

    def design(fp):
        return remez(12, [0, fp, fp + FIR_TRANSITION_HZ, fs / 2], [1, 0], fs=fs)

    lo, hi = 15.0, 30.0
    for _ in range(50):
        mid = (lo + hi) / 2
        g = abs(freqz(design(mid), worN=[35.0], fs=fs)[1][0])
        lo, hi = (lo, mid) if g > 2 ** -0.5 else (mid, hi)
    return design((lo + hi) / 2)


def preprocess(x: np.ndarray, fs: float = FS) -> np.ndarray:
    """Sección IV-A: línea de base con dos medianas (200 y 600 ms) restada, y FIR de 12 coeficientes (−3 dB en 35 Hz)."""
    from scipy.ndimage import median_filter

    base = median_filter(median_filter(x, size=int(round(0.2 * fs)), mode="nearest"),
                         size=int(round(0.6 * fs)), mode="nearest")
    return np.convolve(x - base, _fir_35hz(fs), mode="same")


# --------------------------------------------------------------------------------------------- rasgos
@dataclass
class RecordBeats:
    record: int
    labels: np.ndarray                    # clase AAMI de cada latido extraído
    rr: np.ndarray                        # (n, 4) RR_FEATURES
    morph: Dict[str, np.ndarray]          # derivación -> (n, 18)
    samples: np.ndarray = field(default_factory=lambda: np.zeros(0, int))


def beat_features(signals: Dict[str, np.ndarray], ann_samples: Sequence[int], ann_symbols: Sequence[str],
                  record: int = 0, fs: float = FS) -> RecordBeats:
    """Rasgos de cada latido de un registro. `signals` = {"A": ..., "B": ...} en mV, ya preprocesadas."""
    # El RR se mide entre TODAS las anotaciones de latido (incluidas las de onda de aleteo ventricular «!», que no son
    # de la tabla I); solo se extraen los latidos de la tabla I.
    beats = [(int(s), AAMI.get(sym)) for s, sym in zip(ann_samples, ann_symbols) if sym in BEAT_SYMBOLS]
    pos = np.array([b[0] for b in beats], dtype=float)
    lab = np.array([b[1] or "" for b in beats])
    rr = np.diff(pos) / fs                                  # rr[i] = pos[i+1] - pos[i]
    rr_mean = float(rr.mean()) if len(rr) else np.nan
    n_sig = min(len(v) for v in signals.values())
    t_qrs = np.linspace(-0.050, 0.100, 10)
    t_t = np.linspace(0.150, 0.500, 8)
    keep, rows = [], []
    for i in range(1, len(pos) - 1):
        if not lab[i] or pos[i] + 0.500 * fs >= n_sig - 1 or pos[i] - 0.050 * fs < 0:
            continue
        lo, hi = max(0, i - 5), min(len(rr), i + 5)          # 5 RR antes (que terminan en este latido) y 5 después
        rows.append((rr[i - 1], rr[i], rr_mean, float(rr[lo:hi].mean())))
        keep.append(i)
    keep = np.array(keep, dtype=int)
    grid = np.arange(n_sig)
    morph = {}
    for lead, x in signals.items():
        idx = pos[keep][:, None] + np.concatenate([t_qrs, t_t])[None, :] * fs
        morph[lead] = np.interp(idx, grid, x[:n_sig]) if len(keep) else np.zeros((0, 18))
    return RecordBeats(record, lab[keep], np.array(rows).reshape(-1, 4), morph, pos[keep].astype(int))


def design_matrix(beats: Sequence[RecordBeats], lead: str) -> Tuple[np.ndarray, np.ndarray]:
    X = np.vstack([np.hstack([b.rr, b.morph[lead]]) for b in beats])
    y = np.concatenate([b.labels for b in beats])
    return X, y


# --------------------------------------------------------------------------------------------- discriminante lineal
@dataclass
class WeightedLDA:
    classes: Tuple[str, ...]
    means: np.ndarray
    cov: np.ndarray
    priors: np.ndarray
    weights: Dict[str, float]

    @classmethod
    def fit(cls, X: np.ndarray, y: np.ndarray) -> "WeightedLDA":
        present = tuple(c for c in CLASSES if (y == c).any())
        means, scatter, denom, weights = [], np.zeros((X.shape[1], X.shape[1])), 0.0, {}
        for c in present:
            Xc = X[y == c]
            n = len(Xc)
            w = WEIGHT_CAP / n if n > WEIGHT_CAP else 1.0       # ecuación de los pesos w_k
            mu = Xc.mean(axis=0)                               # ecuación 3
            d = Xc - mu
            scatter += w * d.T @ d                             # ecuación 4
            denom += w * n
            means.append(mu)
            weights[c] = w
        pri = np.array([PRIORS[c] for c in present])
        return cls(present, np.array(means), scatter / denom, pri / pri.sum(), weights)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Ecuación 5: y_k = -1/2 mu_k^T S^-1 mu_k + mu_k^T S^-1 x + log pi_k (S = covarianza común); P(k|x) = softmax. Columnas en el orden de CLASSES."""
        inv = np.linalg.pinv(self.cov)
        A = self.means @ inv
        y = X @ A.T - 0.5 * np.sum(A * self.means, axis=1) + np.log(self.priors)
        y -= y.max(axis=1, keepdims=True)
        p = np.exp(y)
        p /= p.sum(axis=1, keepdims=True)
        out = np.zeros((len(X), len(CLASSES)))
        for j, c in enumerate(self.classes):
            out[:, CLASSES.index(c)] = p[:, j]
        return out

    def to_dict(self) -> dict:
        return {"clases": list(self.classes), "medias": self.means.round(6).tolist(),
                "covarianza": self.cov.round(8).tolist(), "previas": self.priors.round(6).tolist(),
                "pesos": {k: round(v, 6) for k, v in self.weights.items()}}

    @classmethod
    def from_dict(cls, d: dict) -> "WeightedLDA":
        return cls(tuple(d["clases"]), np.array(d["medias"]), np.array(d["covarianza"]), np.array(d["previas"]),
                   dict(d["pesos"]))


def combine(probas: Sequence[np.ndarray]) -> np.ndarray:
    """Ecuación 6: producto de las posteriores normalizado."""
    p = np.prod(np.stack(probas), axis=0)
    s = p.sum(axis=1, keepdims=True)
    return np.divide(p, s, out=np.full_like(p, 1 / p.shape[1]), where=s > 0)


def fit_configuration(train: Sequence[RecordBeats], config: str) -> Dict[str, WeightedLDA]:
    return {lead: WeightedLDA.fit(*design_matrix(train, lead)) for lead in CONFIGURATIONS[config]}


def predict_configuration(models: Dict[str, WeightedLDA], test: Sequence[RecordBeats]) -> np.ndarray:
    probas = [m.predict_proba(design_matrix(test, lead)[0]) for lead, m in models.items()]
    return np.array(CLASSES)[combine(probas).argmax(axis=1)]


# --------------------------------------------------------------------------------------------- medidas (tabla V)
def confusion(y_true: Sequence[str], y_pred: Sequence[str]) -> np.ndarray:
    cm = np.zeros((5, 5), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[CLASSES.index(t), CLASSES.index(p)] += 1
    return cm


def _ratio(a, b) -> Optional[float]:
    return None if b == 0 else 100.0 * a / b


def aami_measures(cm: np.ndarray) -> dict:
    """Tabla V(a), (b) y (c), «gross»."""
    N, S, V, F, Q = range(5)
    tp_v, fn_v = cm[V, V], cm[V, [N, S, F, Q]].sum()
    fp_v = cm[N, V] + cm[S, V]
    tn_v = cm.sum() - cm[V, :].sum() - cm[:, V].sum() + cm[V, V]  # todo lo que no está en la fila ni en la columna V
    tp_s, fn_s = cm[S, S], cm[S, [N, V, F, Q]].sum()
    fp_s = cm[N, S] + cm[V, S] + cm[F, S]
    tn_s = cm.sum() - cm[S, :].sum() - cm[:, S].sum() + cm[S, S]  # ni la fila ni la columna S (Qs no cuenta)
    total = cm.sum()
    return {
        "VEB": {"sensibilidad": _ratio(tp_v, tp_v + fn_v), "vpp": _ratio(tp_v, tp_v + fp_v),
                "fpr": _ratio(fp_v, tn_v + fp_v), "exactitud": _ratio(tp_v + tn_v, tp_v + tn_v + fp_v + fn_v)},
        "SVEB": {"sensibilidad": _ratio(tp_s, tp_s + fn_s), "vpp": _ratio(tp_s, tp_s + fp_s),
                 "fpr": _ratio(fp_s, tn_s + fp_s), "exactitud": _ratio(tp_s + tn_s, tp_s + tn_s + fp_s + fn_s)},
        "multiclase": {"exactitud": _ratio(np.trace(cm), total), "especificidad": _ratio(cm[N, N], cm[N].sum()),
                       **{c: _ratio(cm[i, i], cm[i].sum()) for i, c in enumerate(CLASSES) if c != "N"}},
    }


def cross_validate_by_record(beats: Sequence[RecordBeats], config: str) -> np.ndarray:
    """DD1 (sección IV-J): un pliegue por registro; devuelve la matriz de confusión agregada."""
    cm = np.zeros((5, 5), dtype=int)
    for i, held in enumerate(beats):
        models = fit_configuration([b for j, b in enumerate(beats) if j != i], config)
        cm += confusion(held.labels, predict_configuration(models, [held]))
    return cm
