"""«Medir un tramo» (identidad v2, fase 3; docs/evolution/11_IDENTIDAD_V2.md §8.5).

Un tramo es medio abierto, [a, b), en segundos desde el inicio del registro: la muestra i entra si a <= t < b, con
t = t0 + i/fs. Se elige de dos maneras que escriben el mismo estado:

- el control (`tramo_control`), la vía con teclado y la única en pantallas táctiles (ahí el dedo desplaza el papel);
- el arrastre del ratón sobre el lienzo (`render_signal_canvas`), que el control adopta.

Uso en un laboratorio:

    spec = canvas_spec(canales, ..., tramo=tramo_vigente("ecg_tramo", duracion))
    arrastre = render_signal_canvas(spec, key="ecg_lienzo")
    a, b = tramo_control(duracion, key="ecg_tramo", canvas_tramo=arrastre)
    trozo, faltan = segment(valores, fs, (a, b))
    render_tramo(filas_base((a, b), faltan) + filas_del_laboratorio, key="ecg_tramo_filas")

Aquí solo se calculan la duración y las muestras que faltan; cada laboratorio aporta sus medidas con sus funciones.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np
import streamlit as st

from app.shell.signal_canvas import _clamp_tramo, _fmt_s, _sample_range, faltan_muestras
from app.utils.design_system import BADGES, FONT_NUMBERS, PALETTE, SPACE, no_data_html, seal_html, type_css

ETIQUETA_CONTROL = "Tramo a medir (s)"
# Paso del control: una centésima de segundo. Un arrastre se adopta redondeado HACIA DENTRO a esta rejilla (revisión de
# la rama, M5): el control muestra exactamente lo que se mide y las flechas del teclado siguen en la rejilla.
PASO_S = 0.01

Tramo = Tuple[float, float]


@dataclass(frozen=True)
class TramoRow:
    """Una lectura del tramo. `value=None` es «sin dato»: `reason` dice por qué y no lleva sello. `wide`: ocupa su
    propia fila (una lectura larga, como las cinco potencias de un canal de EEG). `citation`: la cita de un valor
    «Validado por fuente», la misma que lleva su tarjeta en la página (el sello con la cita corta y, debajo, completa)."""

    label: str
    value: Optional[str]
    unit: str
    badge: str
    reason: Optional[str] = None
    wide: bool = False
    citation: Optional[str] = None


def _ajustar(tramo, duration_s: float) -> Tuple[Tramo, bool]:
    """El tramo dentro del registro y si hubo que recortarlo. Si no queda nada dentro, el registro entero."""
    a, b = sorted(float(t) for t in tramo)
    if 0.0 <= a and b <= duration_s:
        return (a, b), False
    dentro = _clamp_tramo((a, b), 0.0, duration_s)
    return (tuple(dentro) if dentro else (0.0, duration_s)), True


def _hacia_dentro(tramo: Tramo, duration_s: float) -> Optional[Tramo]:
    """El tramo en la rejilla del control (`PASO_S`), redondeado hacia dentro: el inicio hacia arriba y el final hacia
    abajo; los bordes del registro (0 y su duración) se quedan como están. `None` si no queda nada."""
    a, b = tramo
    if a > 0.0:
        a = min(duration_s, round(math.ceil(a / PASO_S - 1e-6) * PASO_S, 2))
    if b < duration_s:
        b = round(math.floor(b / PASO_S + 1e-6) * PASO_S, 2)
    return (a, b) if b > a else None


def _actual(duration_s: float, key: str) -> Tuple[Tramo, bool]:
    """El tramo que vale en esta ejecución. Un tramo que era el registro entero sigue siéndolo si el registro cambia de
    duración (nadie lo eligió: no hay recorte que decir)."""
    guardado = st.session_state.get(key)
    antes = st.session_state.get(f"{key}__duracion")
    if guardado is None or tuple(guardado) == (0.0, antes):
        return (0.0, duration_s), False
    return _ajustar(guardado, duration_s)


def tramo_vigente(key: str, duration_s: float) -> Optional[Tramo]:
    """El tramo que el lienzo debe marcar, antes de dibujarlo; `None` si es el registro entero (no se sombrea)."""
    duration_s = float(duration_s)
    tramo, _ = _actual(duration_s, key)
    return None if tramo == (0.0, duration_s) else tramo


def _de(ambito: str) -> str:
    return "del " + ambito[3:] if ambito.startswith("el ") else "de " + ambito


def _a(ambito: str) -> str:
    return "al " + ambito[3:] if ambito.startswith("el ") else "a " + ambito


def tramo_control(duration_s: float, *, key: str, canvas_tramo: Optional[Tramo], ambito: str = "el registro") -> Tramo:
    """Control de rango del tramo, en segundos. Adopta `canvas_tramo` cuando llega un arrastre y, si eso cambia el
    tramo, repite la ejecución para que el lienzo (dibujado antes que el control) marque el mismo. Un tramo que se sale
    de su ámbito se recorta y se dice. `ambito` es lo que mide `duration_s`, con su artículo: «el registro» o, si el
    control recorre solo una parte («la tira que se ve» del ECG), esa parte; el aviso nombra eso y no otra cosa."""
    duration_s = float(duration_s)
    actual, recortado = _actual(duration_s, key)
    nuevo = actual
    if canvas_tramo is not None:
        ajustado, recortado_arrastre = _ajustar(canvas_tramo, duration_s)
        dentro = _hacia_dentro(ajustado, duration_s)
        if dentro is None:              # más corto que un paso del control: no hay tramo que adoptar
            canvas_tramo = None
        else:
            nuevo, recortado = dentro, recortado_arrastre

    aviso_key = f"{key}__aviso"
    if recortado:
        st.session_state[aviso_key] = (
            nuevo, f"El tramo pedido se salía {_de(ambito)}: se recortó {_a(ambito)} (0 a {_fmt_s(duration_s)} s).")
    st.session_state[key] = nuevo
    st.session_state[f"{key}__duracion"] = duration_s
    if canvas_tramo is not None and nuevo != actual:
        st.rerun()

    elegido = st.slider(ETIQUETA_CONTROL, min_value=0.0, max_value=duration_s, step=PASO_S, format="%.2f", key=key)
    aviso = st.session_state.get(aviso_key)
    if aviso and aviso[0] == tuple(elegido):
        st.caption(aviso[1])
    else:
        st.session_state.pop(aviso_key, None)
    return float(elegido[0]), float(elegido[1])


def segment(values: np.ndarray, fs: float, tramo: Tramo, t0: float = 0.0) -> Tuple[np.ndarray, int]:
    """Las muestras del tramo [a, b) y cuántas de ellas faltan: toda muestra no finita (NaN o ±inf), como en el lienzo.
    Las que faltan se quedan como están: no se rellenan."""
    values = np.asarray(values, dtype=float).reshape(-1)
    i0, i1 = _sample_range(values.size, float(fs), float(t0), float(tramo[0]), float(tramo[1]))
    trozo = values[i0:i1]
    return trozo, int(np.count_nonzero(~np.isfinite(trozo)))


def segment_by_time(values: np.ndarray, times: np.ndarray, tramo: Tramo) -> Tuple[np.ndarray, int]:
    """Como `segment`, para una serie sin muestreo uniforme: los valores cuyo tiempo cae en [a, b)."""
    values = np.asarray(values, dtype=float).reshape(-1)
    times = np.asarray(times, dtype=float).reshape(-1)
    trozo = values[(times >= float(tramo[0]) - 1e-9) & (times < float(tramo[1]) - 1e-9)]
    return trozo, int(np.count_nonzero(~np.isfinite(trozo)))


def filas_base(tramo: Tramo, faltan: int) -> List[TramoRow]:
    """Las dos lecturas comunes a todo laboratorio: la duración del tramo y las muestras que faltan en él."""
    return [TramoRow("Duración del tramo", f"{tramo[1] - tramo[0]:.2f}", "s", BADGES.MEASURED),
            TramoRow("Muestras que faltan", str(int(faltan)), "", BADGES.MEASURED)]


def _fila_html(row: TramoRow) -> str:
    esc = lambda text: html.escape(text, quote=False)
    if row.value is None:
        cuerpo = no_data_html(esc(row.label), esc(row.reason) if row.reason else None)
    else:
        unidad = f" {esc(row.unit)}" if row.unit else ""
        cita = (f"<span style='display:block; color:{PALETTE.TINTA_2}; {type_css('leyenda')}'>{esc(row.citation)}</span>"
                if row.citation else "")
        cuerpo = (f"<span style='display:block; color:{PALETTE.TINTA_2}; {type_css('leyenda')}'>{esc(row.label)}</span>"
                  f"<span style='display:block; color:{PALETTE.TEXT}; font-family:{FONT_NUMBERS};'>"
                  f"<span>{esc(row.value)}</span>{unidad}</span>"
                  f"{seal_html(row.badge, row.citation)}{cita}")
    base = "100%" if row.wide else "9rem"
    return f"<div class='bc-tramo-fila' style='flex:1 1 {base}; min-width:0;'>{cuerpo}</div>"


def render_tramo(rows: Sequence[TramoRow], *, key: str) -> None:
    """Fila de lecturas del tramo, cada valor con su sello en palabras. Se acomoda en varias líneas si no cabe."""
    with st.container(key=key):
        st.markdown(f"<div style='display:flex; flex-wrap:wrap; gap:{SPACE.M}px;'>"
                    + "".join(_fila_html(row) for row in rows) + "</div>", unsafe_allow_html=True)
