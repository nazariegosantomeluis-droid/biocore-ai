"""Un equipo de EEG en vivo falso para las pruebas que guardan al gemelo.

Validación de simulaciones (2026-12-02): el EEG sintético se borró y solo un equipo en vivo escribe al gemelo. Las
pruebas del camino de guardado (χ, contrato del UPS, informe, tarjetas) usan este falso: reemplaza
`live_source.render_live_source` por una función que devuelve la señal que la prueba elige, como SENSOR_REAL. Vive en
`tests/`: no es parte de la app.

Uso (AppTest corre la página en este mismo proceso, así que basta con el `monkeypatch` de pytest, que deshace el
cambio al terminar la prueba):

    F.patch(monkeypatch, lambda duration, fs: señal(duration, fs))
    ...  # abrir la página
    F.choose_live(at, duration=90)
"""

import numpy as np

LEADS = ("Fp1", "Fp2", "C3", "C4")


def make_fake(fn, fs=256.0, n=None):
    """`fn(duration_s, fs) -> np.ndarray`; `n` fija el número de muestras (una señal corta, p. ej.)."""
    from app.supermodules.eeg_neuro_lab import live_source as L

    def _fake(duration, panel=None):          # 2026-12-09: la fuente recibe el panel de la página
        x = np.asarray(fn(duration, fs), dtype=float)
        if n is not None:
            x = x[:n]
        t = np.arange(len(x)) / fs
        eeg = {lead: x.copy() for lead in LEADS}
        return L.LiveData(eeg, t, float(fs), "Hardware EEG en vivo (equipo de prueba)", L.SENSOR_REAL,
                          "equipo de prueba", {})

    return _fake


def patch(monkeypatch, fn, fs=256.0, n=None):
    from app.supermodules.eeg_neuro_lab import live_source as L

    monkeypatch.setattr(L, "render_live_source", make_fake(fn, fs, n))


def choose_live(at, duration=None):
    """Elige la fuente en vivo en el menú lateral (y la duración, si se da) y vuelve a dibujar."""
    from app.supermodules.eeg_neuro_lab import live_source as L

    next(r for r in at.main.button_group if r.label == "Origen de datos").set_value(L.SOURCE_LABEL).run()
    if duration is not None:
        next(s for s in at.main.slider if s.label == "Duración (segundos)").set_value(duration).run()
    return at


def colored(seed=321, exponent=1.5, scale=15.0):
    """Ruido 1/f^exponente, la señal que ya usaban las pruebas de χ."""
    from tests.test_eeg_chi_production_elevation import generate_colored_noise

    return lambda duration, fs: generate_colored_noise(exponent, duration, fs, seed=seed) * scale


def alpha_signal(duration, fs, seed=321):
    """Ruido 1/f^1.5 (el de las pruebas de χ) más un ritmo de 10 Hz: todas las bandas con potencia, así DAR, TBR,
    BAR y χ tienen con qué calcularse. Es una señal de prueba, no un modelo del EEG."""
    from src.signals.eeg.spectral_model import generate_colored_noise

    t = np.arange(int(duration * fs)) / fs
    return generate_colored_noise(1.5, duration, fs, seed=seed) * 15.0 + 20.0 * np.sin(2 * np.pi * 10.0 * t)
