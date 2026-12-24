"""Los destinos del menú (T5 de la ruta integrada, 2026-11-18; diseño firmado, «Navegación nueva (T5)»).

Desde el 2026-12-07 (Foundation Release, decisión de Luis) el menú son siete espacios: Hoy, Paciente,
Laboratorios, Ruta, Biblioteca, Pregunta a Biocore y Ajustes (`app/shell/spaces.py`). Las páginas de antes no desaparecen: siguen
abriendo en su dirección (`url_path`), fuera del menú, y su destino las enlaza aquí, agrupadas por lo que hace el
estudiante con ellas. Cada descripción solo dice qué hace la página; ninguna hace una afirmación clínica.

- `render_patient_hub`: el gemelo, su historia y comparar, el taller 3D y el enlace a Laboratorios.
- `render_labs_hub`: los instrumentos, los equipos en vivo y las calculadoras.
- `render_library_hub`: toda la teoría firmada y sus fuentes.
- `render_practice_library`: la práctica libre de la Ruta.
- `render_settings_links`: los textos legales, debajo de Ajustes.
- `render_continue_card`: «Continúa en: …» del Hoy, leído del avance de la Ruta en esta sesión.
"""

from __future__ import annotations

from typing import Sequence, Tuple

import streamlit as st

# (url_path, descripción). La descripción dice qué se hace en la página; el título es el de la página.
Card = Tuple[str, str]

# Foundation Release (2026-12-07, decisión de Luis «Los del brief, en español»): los instrumentos pasaron al espacio
# Laboratorios; Paciente se queda con el gemelo, su historia y el taller 3D, y enlaza a Laboratorios para medir.
PATIENT_GROUPS: Sequence[Tuple[str, Sequence[Card]]] = (
    ("El gemelo", (
        ("gemelo", "El cuerpo completo de tu paciente: cada órgano con sus valores y su procedencia."),
    )),
    ("Medir a tu paciente", (
        ("laboratorios", "Todos los instrumentos. Lo que guardes al gemelo llega a este paciente con su procedencia."),
    )),
    ("Historia y comparación", (
        ("pacientes", "Los pacientes guardados y sus estados en el tiempo."),
        ("comparar", "Hasta tres estados guardados lado a lado, cada valor con su procedencia."),
    )),
    ("Modelos en 3D", (
        ("modelo-3d", "Crea un modelo 3D a partir de imágenes de TC o RM."),
    )),
)

# Art. I (auditoría del 2026-12-07): Respiración analiza un registro real sin oximetría, así que ya no promete apneas ni
# SpO₂; Fusión de sensores también sincroniza varias placas.
LAB_GROUPS: Sequence[Tuple[str, Sequence[Card]]] = (
    ("Señales del cuerpo", (
        ("ecg", "Trazo en papel ECG, frecuencia cardiaca y las 12 derivaciones de registros reales."),
        ("eeg", "Bandas del EEG y sus cocientes, con su cita."),
        ("emg", "Señal muscular de superficie: activación y RMS."),
        ("respiratorio", "La frecuencia respiratoria contada sobre un registro real, con su banda NEWS2."),
        ("hrv", "Variabilidad cardiaca: dominio temporal, espectro y RSA."),
    )),
    ("Equipos en vivo", (
        ("multisensor", "Pulso por luz y temperatura en vivo, y varias placas en la misma línea de tiempo."),
        ("ecg", "Pestaña «Placa en vivo (tutorial)»: la placa ECG con ESP32."),
        ("eeg", "Pestaña «EEG en vivo (tutorial)»: OpenBCI, Muse, Unicorn o LSL."),
        ("emg", "Vista «Sensor en vivo (tutorial)»: MyoWare con ESP32."),
    )),
    ("Cálculo clínico", (
        ("calculadoras", "Calculadoras clínicas con su fuente, con los signos de tu paciente."),
    )),
)

LIBRARY_GROUPS: Sequence[Tuple[str, Sequence[Card]]] = (
    ("Teoría firmada", (
        ("temas", "Cada tema en fichas: explicación, teoría, hallazgos y un quiz."),
        ("teoria", "Teoría en capas del ECG, la frecuencia cardiaca y NEWS2."),
        ("referencias", "La teoría de Respiración, EEG, EMG y variabilidad cardiaca."),
        ("ecg-3d", "El vectocardiograma: el ECG como un vector en el espacio."),
    )),
    ("Fuentes y preguntas", (
        ("bibliografia", "Todas las referencias, con su clave y su enlace."),
        ("pregunta", "Pregunta y la IA responde solo con la base de conocimiento firmada, citando cada afirmación."),
    )),
)

PRACTICE_GROUPS: Sequence[Tuple[str, Sequence[Card]]] = (
    ("Preguntas", (
        ("quiz", "Preguntas con fuente de todos los bancos, con práctica adaptativa."),
        ("cuestionarios", "Los cuestionarios de Respiración y EEG."),
        ("desafio-ecg", "Lee un ECG de 12 derivaciones."),
    )),
    ("Casos", (
        ("caso-guiado", "Un caso de ECG paso a paso: hipótesis, pruebas y límites."),
        ("caso-ciego", "Un caso sin diagnóstico a la vista, corregido con la evidencia."),
        ("casos-simulador", "Un escenario del simulador para interpretar, corregido con su evidencia."),
        ("detective", "Pide pistas y propone un diagnóstico."),
    )),
    ("Tu sesión", (
        ("mi-sesion", "Aciertos por concepto y qué tan calibrada está tu confianza en esta sesión."),
    )),
)

SETTINGS_LINKS: Sequence[Card] = (
    ("sistema", "Qué versión corre, la base de datos, la IA y los puertos de los equipos."),
    ("terminos", "Términos y condiciones de uso."),
    ("privacidad", "Qué se guarda y dónde."),
)


# Instrumento primero (2026-12-23): los laboratorios con un registro real en el repositorio muestran una miniatura de
# ESE registro (no una onda dibujada a mano). (clave del registro, canal, segundos, rótulo). EMG y Variabilidad
# cardiaca no tienen registro real: no llevan miniatura.
LAB_THUMBS = {
    "ecg": ("ptb_s0010", "II", 3.0, "Registro real: PTB s0010, derivación II"),
    "eeg": ("cap_n16", "P4-O2", 3.0, "Registro real: CAP n16, canal P4-O2"),
    "respiratorio": ("drive02_resp", "resp", 30.0, "Registro real: drive02, canal de respiración"),
}
_THUMB_W, _THUMB_H, _THUMB_POINTS = 240, 44, 240


@st.cache_data(show_spinner=False)
def thumbnail_svg(url: str):
    """SVG en línea con una polilínea de los primeros segundos del registro real del laboratorio, o `None` si el
    laboratorio no tiene registro real (o el archivo falta). Solo dibuja: no filtra ni mide."""
    import numpy as np

    from app.utils.design_system import PALETTE
    from src.signals import reference_recordings as R

    if url not in LAB_THUMBS:
        return None
    key, channel, seconds, _label = LAB_THUMBS[url]
    try:
        data = {"ptb_s0010": R.ptb_s0010, "cap_n16": R.cap_n16, "drive02_resp": R.drive02_resp}[key]()
    except R.ReferenceUnavailableError:
        return None
    y = np.asarray(data["resp"] if channel == "resp" else data["leads"][channel], dtype=float)
    y = y[: int(seconds * data["fs"])]
    idx = np.linspace(0, y.size - 1, _THUMB_POINTS).astype(int)
    y = y[idx]
    span = float(np.ptp(y)) or 1.0
    ys = (_THUMB_H - 4) - (y - y.min()) / span * (_THUMB_H - 8)
    xs = np.linspace(0, _THUMB_W, _THUMB_POINTS)
    points = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(xs, ys))
    return (f"<svg class='bc-hub-thumb' viewBox='0 0 {_THUMB_W} {_THUMB_H}' preserveAspectRatio='none' "
            f"role='img' aria-label='{LAB_THUMBS[url][3]}'><polyline points='{points}' fill='none' "
            f"stroke='{PALETTE.TRAZO}' stroke-width='1.4' vector-effect='non-scaling-stroke'/></svg>")


def thumbnail_caption(url: str) -> str:
    return LAB_THUMBS[url][3]


def _card(url: str, description: str, key: str = None, thumb: bool = False) -> None:
    from app.utils import navigation as nav
    from app.utils.design_system import ICONS_URL, NAV_ICONS

    page = nav.page(url)
    title = page.title if page is not None else url
    # Experiencia visual (2026-12-09): un mosaico sobre la superficie de panel, sin contorno (`.st-key-bc_tile_*`).
    # Instrumento primero (2026-12-23): una fila (el ícono a la izquierda, el nombre y la descripción a su lado); el
    # ícono va en su propia caja de 28 px para no encimarse al nombre.
    with st.container(key=key):
        icon = NAV_ICONS.get(url)
        if icon:
            st.markdown(f"<div class='bc-hub-icon-box'><img class='bc-hub-icon' src='{ICONS_URL}/{icon}' alt=''></div>",
                        unsafe_allow_html=True)
        nav.link(url, title)
        st.caption(description)
        svg = thumbnail_svg(url) if thumb else None
        if svg:
            st.markdown(f"<figure class='bc-hub-figure'>{svg}<figcaption>{thumbnail_caption(url)}</figcaption>"
                        "</figure>", unsafe_allow_html=True)


def render_groups(groups: Sequence[Tuple[str, Sequence[Card]]], key: str, *, feature: bool = False) -> None:
    """Cada grupo con su encabezado y sus filas en dos columnas (en el celular, una). `feature`: el primer grupo lleva
    la miniatura del registro real de cada laboratorio que lo tiene."""
    for heading_index, (heading, cards) in enumerate(groups):
        if heading:
            st.markdown(f"#### {heading}")
        cols = st.columns(2, gap="medium")
        for i, (url, description) in enumerate(cards):
            with cols[i % 2]:
                _card(url, description, key=f"bc_tile_{key}_{heading_index}_{i}",
                      thumb=feature and heading_index == 0)


def render_patient_hub() -> None:
    # El paciente activo va en la barra de contexto, arriba de la página (Foundation Release, 2026-12-07).
    st.markdown("<span class='bc-eyebrow'>Paciente</span><div class='bc-hero'>Tu paciente</div>",
                unsafe_allow_html=True)
    st.caption("Todo lo de aquí es del mismo paciente. Los instrumentos que tienen «Guardar al gemelo» escriben en él lo "
               "que mides cuando lo guardas, con su procedencia, y lo ven el gemelo y la Ruta; los demás solo leen.")
    render_groups(PATIENT_GROUPS, "paciente")


def render_labs_hub() -> None:
    st.markdown("<span class='bc-eyebrow'>Laboratorios</span><div class='bc-hero'>Mide con un instrumento</div>",
                unsafe_allow_html=True)
    st.caption("Cada laboratorio analiza un registro real, un archivo tuyo o un equipo en vivo, y dice de dónde sale "
               "cada valor. Solo los que tienen «Guardar al gemelo» escriben en tu paciente.")
    render_groups(LAB_GROUPS, "laboratorios", feature=True)


def render_library_hub() -> None:
    st.markdown("<span class='bc-eyebrow'>Biblioteca</span><div class='bc-hero'>Teoría y fuentes</div>",
                unsafe_allow_html=True)
    st.caption("Teoría con su fuente: los temas firmados y el texto citado de los laboratorios, enlazados a la "
               "Bibliografía.")
    render_groups(LIBRARY_GROUPS, "biblioteca")


def render_practice_library() -> None:
    st.caption("Practica por tu cuenta, fuera de las unidades.")
    render_groups(PRACTICE_GROUPS, "practica")


def render_settings_links() -> None:
    st.markdown("### Textos legales")
    render_groups((("", SETTINGS_LINKS),), "ajustes")


def continue_target() -> Tuple[str, str]:
    """(etiqueta, clave de la unidad) del «Continúa en» del Hoy: la unidad abierta por última vez en la Ruta y su
    estación, o la primera unidad si todavía no se abrió ninguna. Solo lee `st.session_state` (se pierde al cerrar)."""
    from app.supermodules.ruta import units
    from app.supermodules.ruta.model import KIND_LABELS, PROGRESS_KEY
    from app.supermodules.ruta.page import OPEN_UNIT_KEY
    from app.utils.i18n import t

    progress = st.session_state.get(PROGRESS_KEY) or {}
    unit_key = st.session_state.get(OPEN_UNIT_KEY)
    if unit_key not in progress:
        return f"{t('Empezar la Ruta')}: {units.UNITS[0].title}", units.UNITS[0].key
    unit = units.UNIT_BY_KEY[unit_key]
    index = progress[unit_key].get("station", 0)
    station = unit.stations[index]
    # Los nombres de la unidad y de la estación son contenido de la Ruta (en español); el marco se traduce.
    return (f"{t('Continúa en')}: {unit.title} · {t('estación')} {index} ({t(KIND_LABELS[station.kind])}: "
            f"{station.title})", unit_key)


def _open_unit(unit_key: str) -> None:
    from app.supermodules.ruta.page import OPEN_UNIT_KEY

    st.session_state[OPEN_UNIT_KEY] = unit_key
    st.session_state["ruta_open_mode"] = "unidades"
    st.session_state.pop("ruta_unit", None)
    st.session_state.pop("ruta_mode", None)


def render_continue_button() -> None:
    """Revisión final de la T5: un botón (no un enlace) que abre la Ruta en la unidad y el modo de la tarjeta. Desde
    el 2026-12-09 es la acción principal de Hoy (sin tarjeta alrededor: va en el monitor vacío o en «Accesos
    rápidos»)."""
    from app.utils import navigation as nav

    label, unit_key = continue_target()
    if st.button(label, key="bc_continue", type="primary", on_click=_open_unit, args=(unit_key,)):
        target = nav.page("ruta")
        if target is not None:
            st.switch_page(target)


def render_continue_card() -> None:
    """Compatibilidad: el botón de «Continúa en» sin la tarjeta de antes."""
    render_continue_button()
