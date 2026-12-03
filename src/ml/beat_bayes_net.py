"""Red bayesiana de clases de latido, aprendida en DS1 y validada en DS2 de MIT-BIH (2026-12-03; Art. I).

Por qué existe: Luis pidió una red bayesiana validada; ninguna red fisiológica publicada traía tablas legibles (ver
`docs/evolution/04_INVENTARIO_VALIDACION.md`), así que se construye una que SÍ se puede validar con datos reales y con el
mismo protocolo de de Chazal 2004 (entrenar en DS1, medir en DS2, medidas AAMI de la tabla V). Su estructura es una
elección de BIOCORE y así se declara; sus probabilidades salen de los latidos de DS1 y su desempeño se mide, no se
supone.

Estructura (dirigida, sin ciclos):
    clase → prematuridad (RR previo / RR local)
    clase → pausa (RR siguiente / RR previo)        y   prematuridad → pausa
    clase → forma del QRS (distancia a la plantilla del registro)
    clase → forma de la T (distancia a la plantilla del registro)
Los cuatro rasgos usan solo la señal y los tiempos de los latidos: la plantilla de cada registro es la mediana de TODOS
sus latidos, sin mirar ninguna etiqueta. Cada rasgo se divide en 5 intervalos con los quintiles de DS1. Las tablas de
probabilidad condicional se estiman contando en DS1 con un a priori de Dirichlet uniforme (α = 1). Las probabilidades
previas de la clase son las de de Chazal 2004 (10/41 para N, S, V y F; 1/41 para Q), para que las dos se comparen igual.
La inferencia es exacta (enumeración sobre las 5 clases).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

import numpy as np

from src.ml.dechazal2004 import CLASSES, PRIORS, RecordBeats

NODES = ("prematuridad", "pausa", "forma_qrs", "forma_t")
NODE_LABELS = {"prematuridad": "Prematuridad (RR previo / RR local)",
               "pausa": "Pausa (RR siguiente / RR previo)",
               "forma_qrs": "Forma del QRS (distancia a la plantilla del registro)",
               "forma_t": "Forma de la T (distancia a la plantilla del registro)"}
PARENTS = {"prematuridad": ("clase",), "pausa": ("clase", "prematuridad"), "forma_qrs": ("clase",),
           "forma_t": ("clase",)}
N_BINS = 5
ALPHA = 1.0
STRUCTURE_NOTE = ("La estructura (qué nodo depende de cuál) es una elección de BIOCORE; las probabilidades se aprenden "
                  "de los latidos de DS1 y el desempeño se mide en DS2, registros que la red no vio.")


def _template_distance(window: np.ndarray) -> np.ndarray:
    """Distancia de cada latido a la mediana de todos los latidos del registro, en unidades del pico a pico de esa
    mediana. No usa etiquetas."""
    tpl = np.median(window, axis=0)
    scale = float(np.ptp(tpl)) or 1.0
    return np.sqrt(np.mean((window - tpl) ** 2, axis=1)) / scale


def node_values(b: RecordBeats, lead: str = "A") -> np.ndarray:
    pre, post, _avg, local = b.rr.T
    m = b.morph[lead]
    return np.column_stack([pre / local, post / pre, _template_distance(m[:, :10]), _template_distance(m[:, 10:])])


@dataclass
class BeatBayesNet:
    edges: Dict[str, List[float]]                 # cortes internos de cada nodo (N_BINS - 1)
    prior: Dict[str, float]
    cpt: Dict[str, list]                          # nodo -> tabla anidada [clase][(prematuridad)][bin]

    # ------------------------------------------------------------------ aprendizaje
    @classmethod
    def fit(cls, beats: Sequence[RecordBeats], lead: str = "A") -> "BeatBayesNet":
        V = np.vstack([node_values(b, lead) for b in beats])
        y = np.concatenate([b.labels for b in beats])
        edges = {n: np.quantile(V[:, j], np.linspace(0, 1, N_BINS + 1)[1:-1]).tolist() for j, n in enumerate(NODES)}
        net = cls(edges, dict(PRIORS), {})
        D = net.discretize(V)
        ci = np.array([CLASSES.index(c) for c in y])
        for j, n in enumerate(NODES):
            if PARENTS[n] == ("clase",):
                counts = np.full((len(CLASSES), N_BINS), ALPHA)
                np.add.at(counts, (ci, D[:, j]), 1)
            else:                                                         # pausa | clase, prematuridad
                counts = np.full((len(CLASSES), N_BINS, N_BINS), ALPHA)
                np.add.at(counts, (ci, D[:, NODES.index("prematuridad")], D[:, j]), 1)
            net.cpt[n] = (counts / counts.sum(axis=-1, keepdims=True)).round(6).tolist()
        return net

    def discretize(self, V: np.ndarray) -> np.ndarray:
        return np.column_stack([np.digitize(V[:, j], self.edges[n]) for j, n in enumerate(NODES)])

    # ------------------------------------------------------------------ inferencia
    def posterior(self, evidence: Dict[str, Optional[int]]) -> np.ndarray:
        """P(clase | evidencia) exacta. `evidence`: nodo -> intervalo (0..N_BINS-1) o None (sin observar)."""
        logp = np.log(np.array([self.prior[c] for c in CLASSES]))
        pre = evidence.get("prematuridad")
        for n in NODES:
            b = evidence.get(n)
            if b is None:
                continue
            t = np.array(self.cpt[n])
            if PARENTS[n] == ("clase",):
                logp += np.log(t[:, b])
            elif pre is not None:
                logp += np.log(t[:, pre, b])
            else:                                     # pausa observada sin prematuridad: se suma sobre ella
                tp = np.array(self.cpt["prematuridad"])
                logp += np.log((tp[:, :, None] * t).sum(axis=1)[:, b])
        p = np.exp(logp - logp.max())
        return p / p.sum()

    def predict(self, beats: Sequence[RecordBeats], lead: str = "A") -> np.ndarray:
        D = self.discretize(np.vstack([node_values(b, lead) for b in beats]))
        return np.array([CLASSES[int(self.posterior(dict(zip(NODES, map(int, row)))).argmax())] for row in D])

    def bin_labels(self, node: str) -> List[str]:
        e = self.edges[node]
        cuts = [f"{x:.2f}" for x in e]
        return [f"menos de {cuts[0]}"] + [f"{a} a {b}" for a, b in zip(cuts, cuts[1:])] + [f"{cuts[-1]} o más"]

    def to_dict(self) -> dict:
        return {"nodos": list(NODES), "padres": {k: list(v) for k, v in PARENTS.items()}, "cortes": self.edges,
                "previas": self.prior, "tablas": self.cpt, "alfa": ALPHA, "intervalos": N_BINS}

    @classmethod
    def from_dict(cls, d: dict) -> "BeatBayesNet":
        return cls({k: list(v) for k, v in d["cortes"].items()}, dict(d["previas"]), d["tablas"])
