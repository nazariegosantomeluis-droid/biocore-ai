"""Una placa de EMG en vivo falsa para las pruebas del laboratorio de EMG.

Validación de simulaciones (2026-12-02): la señal EMG demo se borró (sin modelo publicado y validado) y el repositorio no
trae un registro real de EMG, así que el laboratorio solo analiza un CSV o la placa en vivo. Las pruebas que necesitan
una señal la dan por aquí: `patch` reemplaza `biosensors.emg.render_emg_source` (con el `monkeypatch` de pytest, que lo
deshace al terminar) por una función que devuelve la señal que la prueba elige, como SENSOR_REAL y sin avisos de
calidad. Vive en `tests/`: no es parte de la app.
"""

import numpy as np

EMG_FS = 1000.0


def burst(duration_s, fs=EMG_FS, seed=0):
    """Ruido blanco con una envolvente que sube y baja: una señal de prueba con potencia en 20–450 Hz, no un modelo."""
    n = int(duration_s * fs)
    t = np.arange(n) / fs
    env = 0.6 + 0.3 * np.sin(2 * np.pi * 0.5 * t)
    return env * np.random.default_rng(seed).normal(0, 1, n)


def patch(monkeypatch, fn=burst, fs=EMG_FS, provenance=None, issues=()):
    from app.supermodules.biosensors import emg as E

    prov = provenance or E.SENSOR_REAL

    def _fake(duration_s):
        x = np.asarray(fn(duration_s, fs), dtype=float)
        return E.EmgLive(x, float(fs), "Sensor en vivo (placa de prueba)", prov, tuple(issues), None)

    monkeypatch.setattr(E, "render_emg_source", _fake)


def choose_live(at, area=None, key=None):
    """Elige el sensor en vivo en el control segmentado «Origen EMG» (en la página o, con `key`, el de una estación)."""
    from app.supermodules.biosensors import emg as E

    radio = at.button_group(key=key) if key else next(r for r in (area or at.main).button_group if r.label == "Origen EMG")
    radio.set_value(E.SOURCE_LABEL).run()
    return at
