"""Contrato de los instrumentos (T2, 2026-11-18).

Un instrumento es una función `instrumento(ctx, ...)` que dibuja una pieza de un laboratorio. El contexto decide dos
cosas que antes estaban fijas en cada página:

- **Claves:** todo widget se nombra con `ctx.k("nombre")`. En la página de siempre (`PAGE`) la clave queda igual que
  antes (las pruebas y el estado de la sesión no cambian); en una estación lleva el prefijo de la estación, para que el
  mismo instrumento pueda montarse dos veces en una página sin chocar.
- **Controles de la fuente:** van en `ctx.panel`, siempre dentro de la página, junto a la señal que modifican
  (experiencia visual, 2026-12-09, decisión de Luis «Sí, junto a la señal»; antes, en la página iban al menú lateral). El
  menú lateral queda solo para la navegación."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional

import streamlit as st

MODE_FREE = "libre"          # la página de siempre (o «Paciente › Medir» en la ruta)
MODE_STATION = "estacion"    # dentro de una estación de la ruta


@dataclass(frozen=True)
class InstrumentContext:
    key_prefix: str = ""
    mode: str = MODE_FREE
    controls: Any = None     # None = un contenedor nuevo en la página, donde se pide `panel`

    def __post_init__(self):
        # Revisión de la T2: en una estación, `auto_key` sin prefijo dejaría widgets sin clave y dos montajes chocarían.
        if self.mode == MODE_STATION and not self.key_prefix:
            raise ValueError("un contexto de estación necesita prefijo (usa station_context)")

    def k(self, name: str) -> str:
        return f"{self.key_prefix}{name}"

    def auto_key(self, name: str) -> Optional[str]:
        """La clave de un widget que en su página de siempre NO tenía clave: en la página sigue sin ella (misma
        identidad de widget, mismo comportamiento: un control sin clave vuelve a su valor inicial cuando ese valor
        cambia, p. ej. la FC del paciente); en una estación lleva `k(name)` para no chocar con otro montaje."""
        return self.k(name) if self.key_prefix else None

    @property
    def panel(self):
        """Dónde van los controles: el contenedor del contexto o, sin él, uno nuevo en la página en el lugar donde se
        pide (un instrumento lo pide al empezar: sus controles quedan arriba de su señal)."""
        return self.controls if self.controls is not None else st.container()

    def deco(self, emoji: str) -> str:
        """El emoji decorativo de la página de siempre; en una estación de la ruta, nada (diseño firmado: sin emoji).
        El texto que sigue dice lo mismo con palabras."""
        return "" if self.in_station else f"{emoji} "

    @property
    def in_station(self) -> bool:
        return self.mode == MODE_STATION


PAGE = InstrumentContext()


def page_context(name: str) -> InstrumentContext:
    """El contexto de la página de un laboratorio con su barra de controles: las claves de siempre (sin prefijo) y los
    controles en un contenedor con clave `bc_lab_controls_<name>` (lo dibuja el CSS como barra), creado donde se llama."""
    return InstrumentContext(controls=st.container(key=f"bc_lab_controls_{name}"))


def station_context(prefix: str) -> InstrumentContext:
    """El contexto de un instrumento dentro de una estación: claves `"<prefijo>__<nombre>"` y controles en un
    contenedor nuevo de la página, en el lugar donde se llama."""
    return InstrumentContext(key_prefix=f"{prefix}__", mode=MODE_STATION, controls=st.container())


def source_control(panel, label: str, options, *, key: Optional[str] = None, default: Any = None):
    """La fuente de un laboratorio en un control segmentado nativo (identidad v2, fase 3, §3.5; antes un `st.radio`
    dibujado como segmentado con CSS): mismas opciones, misma etiqueta y misma clave (o ninguna, `auto_key`).

    `required=True`: la persona no puede dejarlo vacío. Aun así `segmented_control` puede devolver `None` (un estado
    escrito a mano, una prueba): entonces la página sigue con `default` (o la primera opción, como hacía el radio), nunca
    sin fuente; con clave, el estado se corrige ANTES de dibujar el control, para que muestre esa misma fuente. Con un valor ya puesto en el estado de la sesión no se pasa `default` (Streamlit avisa si van los dos)."""
    options = list(options)
    fallback = default if default in options else options[0]
    if key is not None and key in st.session_state and st.session_state[key] not in options:
        st.session_state[key] = fallback        # antes de dibujar: el control muestra la fuente que la página usa
    preset = key is not None and key in st.session_state
    kwargs = {} if preset else {"default": fallback}
    # Su propio contenedor con clave (`bc_lab_source_*`): ocupa la fila entera de la barra de controles y el CSS deja
    # que una opción larga se parta en varias líneas en vez de salirse o cortarse (`design_system`, `.st-key-*`).
    box_key = "bc_lab_source_" + (key if key is not None else re.sub(r"\W+", "_", label).strip("_").lower())
    with panel.container(key=box_key):
        value = st.segmented_control(label, options, key=key, required=True, wrap=True, **kwargs)
    return value if value in options else fallback


@dataclass
class InstrumentResult:
    """Lo que un instrumento calculó, para que la estación (o la página) lo use sin volver a calcularlo."""
    values: Dict[str, float] = field(default_factory=dict)
    saved_snapshot_id: Optional[str] = None


# ── Hora de una lectura en vivo (revisión de la rama de la fase 3, I3) ───────────────────────────────────────────────
# El EEG y el EMG en vivo dejan fija la ventana que se analiza hasta «Leer los últimos segundos»: la página dice a qué
# hora se leyó, junto al lienzo, y sus avisos (muestras perdidas, calidad) son los de esa ventana.

def read_clock() -> datetime:
    """La hora de la computadora al tomar una ventana del equipo (las pruebas la fijan)."""
    return datetime.now()


def read_time_text(read_at: Optional[datetime]) -> Optional[str]:
    """«Señal leída a las HH:MM:SS», o `None` si no se sabe."""
    return None if read_at is None else f"Señal leída a las {read_at:%H:%M:%S}"
