"""
Mu ERD Tanda 1 (2026-09-26) -- detector de desincronización relacionada a
evento (ERD) en banda mu (8-13 Hz), método de Hilbert (filtrado de banda +
envolvente analítica al cuadrado = potencia instantánea). Estándar de la
literatura ERD/BCI (Pfurtscheller & Lopes da Silva 1999, "Event-related
EEG/MEG synchronization and desynchronization: basic principles") -- más
simple que un CWT/Morlet completo, y sin dependencia nueva: el diagnóstico
de viabilidad confirmó que `scipy.signal.cwt`/`morlet2` fueron retirados de
scipy (1.17.1 instalado aquí) y que `pywt` no está instalado, pero
`scipy.signal.hilbert` sí, y es el método que la propia literatura ERD usa
con más frecuencia que Morlet para una sola banda bien definida.

GENÉRICO por diseño (mismo criterio que `spectral_model.py` en Arco 2B):
recibe una señal 1-D + `fs` genéricos, SIN importar `eeg_analyzer.py`
(salvo dos constantes de configuración del rechazo de artefactos, para no
duplicar el umbral calibrado de Arco 2A) ni acoplarse a un canal nombrado.
Un C3/C4 real futuro reutilizaría este módulo sin refactor -- el mismo
motivo por el que `spectral_model.py` toma `(freqs, power_spectrum)`
genéricos en vez de un `EegAnalyzer`. Tanda 1 (2026-09-26) lo dejó AISLADO
-- probado solo, sin importar desde ningún consumidor -- para validarlo
contra ground truth antes de mostrarlo. Tanda 2 (mismo día) lo conecta al
EEG Neuro Lab (el panel `mu_erd_panel.py`, borrado el 2026-12-02 con el EEG sintético), import
directo por módulo (mismo patrón que `spectral_model.py` -- nunca
reexportado desde `src/signals/eeg/__init__.py`, ver ese archivo). Sigue
SIN importarse desde `builder.py`/el UPS -- es una demostración de
fenómeno (Parte D, Tanda 2: `validation=None` del módulo mixto, no una
métrica clínica), no un escritor del organismo.

Fórmula ERD% (Pfurtscheller): ERD% = (potencia_baseline - potencia_evento)
/ potencia_baseline * 100 -- una caída de potencia se reporta como ERD%
POSITIVO; un aumento de potencia (ERS, sincronización) sale NEGATIVO, sin
recortar el signo -- el signo es información, no un error a esconder.

El "no colapsar el tiempo" del diagnóstico: `_welch_with_artifact_rejection`
(Arco 2A, `eeg_analyzer.py`) promedia el PSD de TODAS las ventanas limpias
de la señal COMPLETA en un solo número -- destruiría la distinción
antes/durante que un ERD necesita. Aquí el rechazo de artefactos (mismo
umbral de gradiente que 2A) se aplica DENTRO de cada ventana (baseline,
evento) por separado, sobre sub-ventanas de `ARTIFACT_WINDOW_S` -- una
sub-ventana contaminada se excluye de SU promedio local (baseline o
evento), nunca de un promedio global que mezclaría las dos fases.

NOTA DE HONESTIDAD (Art. I): `detect_mu_erd()` declara `available=False`
con motivo explícito ante baseline/evento insuficiente tras el rechazo de
artefactos, banda mu sin potencia detectable, o ventanas que se salen de la
señal -- nunca fabrica un ERD% de relleno. Calibrado y validado contra el
patrón `motor_imagery` de `tests/fake_eeg_signal.py` (antes `eeg_generator.py`) (evento SINTÉTICO, profundidad
conocida por construcción) -- su generalización a captura EEG real de
imaginación motora es trabajo futuro, cuando exista esa captura contra la
que calibrar (mismo límite que Arco 2A ya declaró para su propio rechazo de
artefactos).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
from scipy.signal import butter, filtfilt, hilbert

from .eeg_analyzer import ARTIFACT_GRADIENT_THRESHOLD_UV_PER_S, ARTIFACT_WINDOW_S
from .preprocessing import MIN_FILTERABLE_SAMPLES as _MIN_PREPROCESS_SAMPLES, min_filtfilt_samples, preprocess_eeg

# Banda mu -- el rango citado en toda la literatura ERD/BCI de mano
# (Pfurtscheller & Lopes da Silva 1999). No confundir con la banda "alpha"
# de `eeg_analyzer.py` (8.0-12.0 Hz, un poco más angosta, sin la connotación
# sensorimotora) -- son constructos distintos, aunque solapen en frecuencia.
MU_LOW_HZ: float = 8.0
MU_HIGH_HZ: float = 13.0

# Orden del pasa-banda mu -- más angosto que el 0.5-40Hz de
# `preprocessing.py` (orden 2), así que necesita más orden para separar la
# banda de 5Hz de ancho de sus vecinas sin una transición demasiado ancha.
_MU_FILTER_ORDER: int = 4

# Mínimo de muestras para poder filtrar (ver `min_filtfilt_samples()`):
# manda el más exigente de los dos filtros de `_mu_power()` (mu, orden 4 ->
# 28; `preprocess_eeg`, orden 2 -> 16). Por debajo no hay curva que
# calcular: se declina, no se crashea.
MIN_FILTERABLE_SAMPLES: int = max(min_filtfilt_samples(_MU_FILTER_ORDER), _MIN_PREPROCESS_SAMPLES)

# Mínimo de señal limpia (tras rechazo de artefactos) requerido en baseline
# y en la ventana de evento, cada uno por separado -- mismo espíritu que
# `MIN_CLEAN_EEG_DURATION_S` (Arco 2A) / `MIN_PLV_DURATION_S`
# (`biomarkers.py`): "necesito al menos esto de señal utilizable en CADA
# fase, o declaro indisponible", nunca un ERD sobre una fase casi vacía.
MIN_CLEAN_BASELINE_S: float = 1.0
MIN_CLEAN_EVENT_S: float = 1.0

# Cláusula de alcance -- viaja con el resultado desde su origen (Parte C),
# para que una tanda futura que muestre este dato no tenga que redescubrir
# el límite. Mismo patrón que `CHI_CITATION` lleva su cláusula de alcance
# ("índice de E/I cortical por analogía LFP, sobre EEG de superficie").
# Tanda de heurísticas (2026-11-19): la fórmula con su fuente, para la tarjeta del ERD%.
ERD_CITATION: str = (
    "ERD% = (potencia de referencia − potencia del evento) / potencia de referencia × 100, positivo cuando la potencia "
    "baja. Pfurtscheller G, Lopes da Silva FH. Event-related EEG/MEG synchronization and desynchronization: basic "
    "principles. Clin Neurophysiol 1999;110(11):1842–57, la escriben como (evento − referencia) / referencia × 100: el "
    "mismo número con el signo contrario"
)
MU_ERD_SCOPE_NOTE: str = (
    "ERD central temporal, sin localización espacial -- demuestra el fenómeno de "
    "desincronización, no discrimina lateralidad (requiere captura multi-canal real)."
)


@dataclass(frozen=True, eq=False)
class ErdResult:
    """Salida de `detect_mu_erd()`. Lleva `power_curve` (la potencia
    instantánea mu de la señal completa, para dibujarla) -- `None` solo
    cuando la señal es demasiado corta para filtrarse
    (`MIN_FILTERABLE_SAMPLES`), nunca una curva de relleno -- y las ventanas
    absolutas `[inicio, fin)` en segundos que el detector usó
    (`baseline_window`, `event_window`) -- quien dibuje la medición dibuja
    ESTAS ventanas, no las recalcula. `available=False` -> `erd_percent` es
    `None`, las potencias son `None` o parciales (lo que se alcanzó a medir
    antes de declinar) y `reason` explica por qué. `scope_note` es la
    cláusula de alcance de Parte C, presente en TODO resultado -- el límite
    no depende de si la medición salió bien.

    Construir con `ErdResult.measured(...)` / `ErdResult.declined(...)`."""

    available: bool
    t_event: float
    baseline_window: Tuple[float, float]
    event_window: Tuple[float, float]
    power_curve: Optional[np.ndarray]
    erd_percent: Optional[float] = None
    baseline_power: Optional[float] = None
    event_power: Optional[float] = None
    reason: Optional[str] = None
    scope_note: str = MU_ERD_SCOPE_NOTE

    @classmethod
    def measured(
        cls,
        *,
        t_event: float,
        baseline_window: Tuple[float, float],
        event_window: Tuple[float, float],
        power_curve: np.ndarray,
        baseline_power: float,
        event_power: float,
    ) -> "ErdResult":
        """ERD% de Pfurtscheller sobre las dos potencias medidas."""
        return cls(
            available=True, t_event=t_event,
            baseline_window=baseline_window, event_window=event_window, power_curve=power_curve,
            erd_percent=(baseline_power - event_power) / baseline_power * 100.0,
            baseline_power=baseline_power, event_power=event_power,
        )

    @classmethod
    def declined(
        cls,
        *,
        t_event: float,
        baseline_window: Tuple[float, float],
        event_window: Tuple[float, float],
        power_curve: Optional[np.ndarray],
        reason: str,
        baseline_power: Optional[float] = None,
        event_power: Optional[float] = None,
    ) -> "ErdResult":
        return cls(
            available=False, t_event=t_event,
            baseline_window=baseline_window, event_window=event_window, power_curve=power_curve,
            baseline_power=baseline_power, event_power=event_power, reason=reason,
        )


def _bandpass_mu(signal: np.ndarray, fs: float) -> np.ndarray:
    nyquist = 0.5 * fs
    low = MU_LOW_HZ / nyquist
    high = MU_HIGH_HZ / nyquist
    b, a = butter(_MU_FILTER_ORDER, [low, high], btype="band")
    return filtfilt(b, a, signal)


def _mu_power(signal: np.ndarray, fs: float) -> Tuple[np.ndarray, np.ndarray]:
    """La única cadena de potencia mu: `preprocess_eeg` (0.5-40Hz) ->
    pasa-banda mu -> |Hilbert|^2. Devuelve `(wideband, inst_power)`: la
    señal de banda ancha es la que el rechazo de artefactos necesita (el
    umbral de gradiente de Arco 2A se calibró post-bandpass -- sobre la
    señal cruda, el ruido blanco muestra-a-muestra dispararía falsos
    rechazos); la potencia instantánea es la curva completa, sin rechazo ni
    ventaneo, para que el estudiante vea también dónde quedaría un
    artefacto."""
    wideband = preprocess_eeg(signal, fs)[0]
    inst_power = np.abs(hilbert(_bandpass_mu(wideband, fs))) ** 2
    return wideband, inst_power


def _clean_window_mean_power(
    raw_signal: np.ndarray,
    inst_power: np.ndarray,
    fs: float,
    t_start: float,
    t_end: float,
    window_s: float,
) -> Tuple[Optional[float], float]:
    """Segmenta `[t_start, t_end)` en sub-ventanas de `window_s`; descarta
    las que excedan `ARTIFACT_GRADIENT_THRESHOLD_UV_PER_S` de gradiente
    (medido sobre la señal YA pasada por `preprocess_eeg()`, 0.5-40Hz --
    mismo criterio que Arco 2A: un artefacto de banda ancha sobrevive ese
    filtro y se ve en su gradiente, mientras que el ruido blanco muestra-a-
    muestra ya quedó atenuado, evitando falsos rechazos); promedia la
    potencia instantánea (Hilbert, señal filtrada además a banda mu) SOLO
    de las sub-ventanas limpias.

    Devuelve `(potencia_media_o_None, segundos_limpios)`. Este promedio es
    LOCAL a la ventana pedida (baseline o evento) -- nunca se mezcla con la
    otra fase ni con el resto de la señal (ver NOTA sobre "no colapsar el
    tiempo" en el docstring del módulo)."""
    i_start = max(0, int(round(t_start * fs)))
    i_end = min(len(raw_signal), int(round(t_end * fs)))
    if i_end <= i_start:
        return None, 0.0

    window_samples = max(1, int(round(window_s * fs)))
    n_windows = (i_end - i_start) // window_samples
    if n_windows == 0:
        return None, 0.0

    clean_powers = []
    for w in range(n_windows):
        s = i_start + w * window_samples
        e = s + window_samples
        raw_segment = raw_signal[s:e]
        gradient = float(np.max(np.abs(np.diff(raw_segment))) * fs) if raw_segment.shape[0] > 1 else 0.0
        if gradient > ARTIFACT_GRADIENT_THRESHOLD_UV_PER_S:
            continue
        clean_powers.append(float(np.mean(inst_power[s:e])))

    if not clean_powers:
        return None, 0.0
    return float(np.mean(clean_powers)), len(clean_powers) * window_samples / fs


def detect_mu_erd(
    signal: np.ndarray,
    fs: float,
    t_event: float,
    baseline_duration_s: float = 2.0,
    event_offset_s: float = 0.5,
    event_duration_s: float = 2.0,
    window_s: float = ARTIFACT_WINDOW_S,
    min_clean_baseline_s: float = MIN_CLEAN_BASELINE_S,
    min_clean_event_s: float = MIN_CLEAN_EVENT_S,
) -> ErdResult:
    """Genérico 1-D: `signal` es cualquier traza de un solo canal + `fs` --
    NO depende de `EegAnalyzer` ni de un nombre de canal (ver docstring de
    módulo). `t_event` es el instante CONOCIDO del evento (un disparador
    real de ensayo en captura futura; el `MotorImageryEvent.t_event` inyectado por
    `tests/fake_eeg_signal.EegSignalGenerator` en el banco de pruebas de esta
    tanda) -- este detector nunca lo descubre por sí mismo, igual que
    ningún análisis ERD real descubre el momento de la señal de aviso.

    Ventanas: baseline = `[t_event - baseline_duration_s, t_event)`
    (reposo inmediatamente antes del evento); evento =
    `[t_event + event_offset_s, t_event + event_offset_s +
    event_duration_s)` -- el `event_offset_s` por defecto (0.5s) deja fuera
    la transición del propio evento (que en captura real sería la latencia
    fisiológica de inicio del ERD, aquí la rampa del generador), para medir
    la meseta ya asentada, no la pendiente.

    Degradación honesta (`available=False`, nunca un ERD fabricado):
    señal más corta que `MIN_FILTERABLE_SAMPLES` (sin `power_curve`);
    baseline pedido antes del inicio de la señal; ventana de evento después
    del final de la señal; baseline o evento con menos de
    `min_clean_baseline_s`/`min_clean_event_s` de señal limpia tras el
    rechazo de artefactos; potencia mu de baseline indistinguible de cero
    (ERD% indefinido sobre un denominador nulo, mismo criterio que
    `beta_alpha_ratio()` declara `None` en vez de forzar un infinito)."""
    signal = np.asarray(signal, dtype=float)
    if signal.ndim != 1:
        signal = signal.flatten()

    total_duration_s = len(signal) / fs
    baseline_window = (t_event - baseline_duration_s, t_event)
    event_window = (t_event + event_offset_s, t_event + event_offset_s + event_duration_s)
    baseline_start, baseline_end = baseline_window
    event_start, event_end = event_window

    if len(signal) < MIN_FILTERABLE_SAMPLES:
        return ErdResult.declined(
            t_event=t_event, baseline_window=baseline_window, event_window=event_window, power_curve=None,
            reason=f"señal de {len(signal)} muestras -- se necesitan al menos {MIN_FILTERABLE_SAMPLES} para "
            "filtrar la banda mu; no hay curva de potencia que calcular",
        )

    wideband, inst_power = _mu_power(signal, fs)
    common = dict(
        t_event=t_event, baseline_window=baseline_window, event_window=event_window, power_curve=inst_power,
    )

    if baseline_start < 0.0:
        return ErdResult.declined(
            **common,
            reason=f"la ventana de baseline pedida [{baseline_start:.2f}s, {baseline_end:.2f}s) "
            "empieza antes del inicio de la señal -- se necesita más reposo antes de t_event",
        )
    if event_end > total_duration_s:
        return ErdResult.declined(
            **common,
            reason=f"la ventana de evento pedida [{event_start:.2f}s, {event_end:.2f}s) excede la "
            f"duración de la señal ({total_duration_s:.2f}s)",
        )

    baseline_power, baseline_clean_s = _clean_window_mean_power(
        wideband, inst_power, fs, baseline_start, baseline_end, window_s
    )
    if baseline_power is None or baseline_clean_s < min_clean_baseline_s:
        return ErdResult.declined(
            **common, baseline_power=baseline_power,
            reason=f"baseline insuficiente tras rechazo de artefactos: {baseline_clean_s:.1f}s limpios "
            f"de {baseline_duration_s:.1f}s pedidos (mínimo {min_clean_baseline_s:.1f}s)",
        )
    if baseline_power <= 0.0:
        return ErdResult.declined(
            **common, baseline_power=baseline_power,
            reason="potencia de banda mu en baseline indistinguible de cero -- ERD% indefinido sobre "
            "un denominador nulo",
        )

    event_power, event_clean_s = _clean_window_mean_power(
        wideband, inst_power, fs, event_start, event_end, window_s
    )
    if event_power is None or event_clean_s < min_clean_event_s:
        return ErdResult.declined(
            **common, baseline_power=baseline_power, event_power=event_power,
            reason=f"ventana de evento insuficiente tras rechazo de artefactos: {event_clean_s:.1f}s "
            f"limpios de {event_duration_s:.1f}s pedidos (mínimo {min_clean_event_s:.1f}s)",
        )

    return ErdResult.measured(**common, baseline_power=baseline_power, event_power=event_power)
