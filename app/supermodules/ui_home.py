"""Inicio con la estructura de Duolingo, la limpieza de Apple y el kit de marca v1.1 (2026-11-17).

Arriba, el logo, el lema y la franja de monitoreo del paciente activo con una vista previa de la tira; al bajar, el
logo y el monitoreo suben y se quedan arriba en pequeño (CSS de `inject_global_theme`). Debajo, el selector de órganos;
al centro, el gemelo (lo que el UPS tiene de ese órgano, con su sello) y la ruta del órgano; a la derecha, las tres
puertas de la decisión 2 como tarjetas, con el nombre de su destino desde el 2026-11-19 (Biblioteca, Ruta y Paciente).

Art. I: la franja muestra el ÚLTIMO estado guardado en el UPS, no una señal en vivo; la vista previa es la tira del kit
(registro real MIT-BIH 100) con su rótulo de procedencia, no la señal del paciente. Cada valor lleva su sello (manual
de marca, p. 20: «Todo valor y toda figura llevan un sello»). Ningún texto médico nuevo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import streamlit as st

from app.supermodules import ui_catalog as C
from app.utils import i18n
from app.utils.i18n import t

STATIC = "app/static/marca"          # ruta servida por Streamlit (server.enableStaticServing)
LEMA = "Equivócate aquí."            # manual de marca v1.1, p. 4
DESCRIPTOR = "Laboratorio digital de fisiología."
TIRA_LABEL = "Registro real: MIT-BIH 100, MLII · PhysioNet, ODC-By 1.0"   # 04-Elementos-graficos/FUENTES.txt

# El orden es el de pantalla: primero lo que el paciente muestra (signos, EEG, EMG), después los puntos y cocientes que
# se calculan de ellos (2026-12-09: así «Estado por sistema» nombra primero las señales; los puntos ya están en el monitor).
DESCRIPTOR_ES = {
    "heart_rate": "Frecuencia cardiaca", "respiratory_rate": "Frecuencia respiratoria", "spo2": "SpO₂",
    "hrv": "HRV", "systolic_bp": "Presión sistólica", "diastolic_bp": "Presión diastólica", "mean_arterial_pressure": "PAM",
    # Foundation Release (2026-12-07): los que escribe el builder para el EEG y el EMG.
    "alpha_power": "Potencia alfa", "beta_power": "Potencia beta", "activation": "Activación",
    "median_frequency": "Frecuencia mediana",
    "news2_pulse_points": "Puntos NEWS2 del pulso", "news2_respiratory_rate_points": "Puntos NEWS2 de la FR",
    "news2_spo2_scale1_points": "Puntos NEWS2 de la SpO₂ (escala 1)", "hr_rr_ratio": "Razón FC:FR",
}

# Los cuatro dominios del UPS en el orden del brief (§5.1) y su nombre en pantalla.
SYSTEMS = (("cardiovascular", "Cardiovascular"), ("respiratory", "Respiratorio"), ("neurological", "Neurológico"),
           ("muscular", "Muscular"))
SYSTEM_SHOWN = 2            # valores con nombre en español por sistema; los demás se cuentan y se ven en el gemelo
# Accesos rápidos del centro de mando: los instrumentos y «Pregunta a Biocore».
QUICK_ACCESS = ("ecg", "eeg", "emg", "hrv", "respiratorio", "multisensor", "calculadoras", "pregunta")

# Procedencia del UPS -> sello del kit (archivo, palabra). El color no distingue nada: la forma y la palabra sí.
PROVENANCE_SEAL = {
    "SENSOR_REAL": ("medido", "Medido"),
    "SIMULACION": ("simulado", "Simulado"),
    "DERIVADO": ("calculado-por-modelo", "Calculado por modelo"),
    "MODELO_HEMODINAMICO": ("calculado-por-modelo", "Calculado por modelo"),
    "DERIVADO_ACOPLAMIENTO": ("calculado-por-modelo", "Calculado por modelo"),
    "REFERENCIA_CLINICA": ("referencia-citada", "Referencia citada"),
    # Respaldo para un arrastre sin origen conocido. Un arrastre del paciente compuesto se sella con la procedencia de
    # su ORIGEN y su edad (`seal_for(..., origin)`): sellarlo «Medido» pondría «Medido» a una FC simulada (T0, Art. I).
    "ARRASTRE_TEMPORAL": ("no-disponible", "Arrastre temporal"),
}
NO_DATA_SEAL = ("no-disponible", "No disponible")


def descriptor_label(name: str) -> str:
    return t(DESCRIPTOR_ES.get(name, name.replace("_", " ")))


def seal_html(kind: str, word: str) -> str:
    # Instrumento primero (2026-12-23): el sello del kit ya dibuja su palabra; el texto queda para el lector de pantalla
    # (antes se veía dos veces: «No disponible No disponible»).
    return (f"<span class='bc-seal'><img src='{STATIC}/sellos/biocore-sello-{kind}-papel.svg' alt=''>"
            f"<span class='bc-sr-only'>{t(word)}</span></span>")


def seal_for(descriptor, origin=None) -> str:
    """Sello de procedencia. Con `origin` (un `CarryOrigin` del paciente compuesto), el sello de la procedencia de
    origen y su edad, traducida: «Simulado · hace 3 min»."""
    from app.utils.patient_banner import origin_when_text

    if descriptor is None:
        return seal_html(*NO_DATA_SEAL)
    if origin is None:
        return seal_html(*PROVENANCE_SEAL.get(descriptor.provenance.name, NO_DATA_SEAL))
    kind, word = PROVENANCE_SEAL.get(origin.provenance.name, NO_DATA_SEAL)
    return (f"<span class='bc-seal'><img src='{STATIC}/sellos/biocore-sello-{kind}-papel.svg' alt=''>"
            f"{t(word)} · {origin_when_text(origin, t)}</span>")


def icon_html(name: str, css: str = "bc-illus") -> str:
    """Ícono dibujado del kit (decorativo: `alt` vacío)."""
    return f"<img class='{css}' src='{STATIC}/iconos/biocore-icono-{name}-papel.svg' alt=''>"


def _active_state():
    """(patient_id, paciente compuesto del UPS) sin crear paciente; (None, None) si no hay."""
    from app.utils.patient_banner import peek_active_patient_id
    from app.utils.patient_session import get_active_session_factory
    from domain.physiology.state import get_composed_patient

    pid = peek_active_patient_id()
    if pid is None:
        return None, None
    from app.utils.physiological_state import with_carried_events

    with get_active_session_factory()() as session:
        # Revisión final de la T4: con los eventos de lo arrastrado (un guardado parcial no pinta «estable» un órgano).
        return pid, with_carried_events(session, get_composed_patient(session, pid))


def snapshot_count(patient_id: Optional[str]) -> Optional[int]:
    if patient_id is None:
        return None
    from app.utils.patient_session import get_active_session_factory
    from domain.physiology.state.models import SnapshotRecord

    with get_active_session_factory()() as session:
        return session.query(SnapshotRecord).filter(SnapshotRecord.patient_id == patient_id).count()


def _value_with_unit(descriptor) -> str:
    from app.utils.patient_banner import UNIT_ES

    return f"{descriptor.value:.0f} {t(UNIT_ES.get(descriptor.unit, descriptor.unit))}".strip()


# ───────────────────────────── secciones ─────────────────────────────

def _render_header() -> None:
    """Experiencia visual (2026-12-09, decisión de Luis «Título Hoy y logo discreto»): el título de la página y el
    logotipo pequeño a su lado; el lema y el descriptor en una sola línea debajo. El protagonista es el paciente."""
    st.markdown(f"<div class='bc-page-head'><h1 class='bc-hero'>{t('Hoy')}</h1>"
                f"<img class='bc-head-logo' src='{STATIC}/logos/biocore-logotipo-color-papel.svg' alt='Biocore'></div>"
                f"<p class='bc-page-sub'><span class='bc-lema-inline'>{t(LEMA)}</span> {t(DESCRIPTOR)} "
                f"{t('El gemelo digital es una simulación y se declara como tal.')}</p>", unsafe_allow_html=True)


def _render_sticky(vitals) -> None:
    """Barra compacta: aparece arriba al bajar (animación ligada al scroll; sin ella, se queda visible)."""
    from app.utils.patient_banner import VITALS

    parts = [f"<img src='{STATIC}/logos/biocore-isotipo-color-papel.svg' alt='Biocore'>"]
    if vitals.patient_id is None:
        parts.append(f"<span>{t('Sin paciente activo')}</span>")
    else:
        # Un sello por signo: con el paciente compuesto, FC, FR y SpO₂ pueden venir de guardados y procedencias
        # distintas (revisión final de la T0); un solo sello para los tres sellaría «Medido» una FR simulada.
        for key, label, *_rest in VITALS:
            d = vitals.values[key]
            parts.append(f"<span>{t(label)} <b>{'—' if d is None else f'{d.value:.0f}'}</b></span>"
                         + seal_for(d, vitals.origins.get(key)))
    with st.container(key="bc_sticky"):
        st.markdown(f"<div class='bc-mini'>{''.join(parts)}</div>", unsafe_allow_html=True)


def reading_html(label: str, descriptor, origin=None, points: Optional[int] = None) -> str:
    """Una lectura del monitor: el nombre arriba, la cifra grande (estilo «lectura» del kit, cifras tabulares) con su
    unidad, el sello de procedencia y, si la hay, la nota de puntos NEWS2. Sin valor, «Sin dato» y el sello."""
    from app.utils.patient_banner import NO_DATA_TEXT, UNIT_ES

    if descriptor is None:
        value = f"<div class='bc-reading-value bc-reading-none'>{t(NO_DATA_TEXT)}</div>"
    else:
        unit = t(UNIT_ES.get(descriptor.unit, descriptor.unit))
        value = (f"<div class='bc-reading-value'>{descriptor.value:.0f}"
                 f"<span class='bc-reading-unit'>{unit}</span></div>")
    note = ""
    if descriptor is not None and points is not None:       # la misma redacción que `news2_points_text`
        words = t("1 punto") if points == 1 else t("{n} puntos").format(n=points)
        note = f"<div class='bc-reading-note'>NEWS2: {words}</div>"
    return (f"<div class='bc-reading'><div class='bc-reading-label'>{t(label)}</div>{value}"
            f"<div>{seal_for(descriptor, origin)}</div>{note}</div>")


def _render_monitor(vitals) -> None:
    """El protagonista de Hoy: el monitor del paciente activo. Sin paciente, un solo estado vacío que dice qué falta y
    ofrece la acción para tenerlo (antes el mismo «sin paciente» se repetía en siete lugares)."""
    from app.supermodules.hubs import render_continue_button
    from app.utils import navigation as nav
    from app.utils.patient_banner import VITALS
    from clinical.calculators import news2_partial

    with st.container(key="bc_monitor"):
        if vitals.patient_id is None:
            st.markdown(f"<span class='bc-eyebrow'>{t('Monitoreo del paciente activo')}</span>"
                        f"<h2 class='bc-empty-title'>{t('Sin paciente activo')}</h2>"
                        f"<p class='bc-empty-text'>"
                        + t("Un paciente es el estado que comparten el gemelo digital, los laboratorios y la Ruta: cada "
                            "valor que guardes llega aquí con su procedencia. Empieza la Ruta o abre el gemelo para "
                            "crearlo.") + "</p>", unsafe_allow_html=True)
            with st.container(horizontal=True, vertical_alignment="center", key="bc_empty_actions"):
                render_continue_button()
                nav.link("gemelo", t("Abrir el gemelo digital"))
            return
        count = snapshot_count(vitals.patient_id)
        saved = (t("1 estado guardado en el UPS") if count == 1
                 else f"{count} {t('estados guardados en el UPS')}")
        st.markdown(f"<div class='bc-monitor-head'><span class='bc-eyebrow'>{t('Monitoreo del paciente activo')}</span>"
                    f"<span class='bc-monitor-id'>{t('Paciente')} <code>{vitals.short_id}</code> · {saved}</span></div>",
                    unsafe_allow_html=True)
        values, preview = st.columns([3, 2], gap="large", vertical_alignment="center")
        with values:
            raw = {key: (d.value if d is not None else None) for key, d in vitals.values.items()}
            components = news2_partial(pulse=raw["hr"], respiratory_rate=raw["rr"], spo2=raw["spo2"]).components
            st.markdown("<div class='bc-readings'>" + "".join(
                reading_html(label, vitals.values[key], vitals.origins.get(key), components.get(component))
                for key, label, _domain, _name, component in VITALS) + "</div>", unsafe_allow_html=True)
        with preview:
            st.markdown(f"<div class='bc-preview'><img src='{STATIC}/tira/biocore-tira-ecg-papel.svg' "
                        f"alt='{t('Tira de ECG: registro real MIT-BIH 100')}'></div>", unsafe_allow_html=True)
            st.markdown(seal_html("registro-real", TIRA_LABEL), unsafe_allow_html=True)
            nav.link("ecg", t("Monitoreo en vivo: laboratorio de ECG completo"))
        st.caption(t("Últimos valores guardados en el UPS de esta sesión, cada uno con su procedencia; no es una señal en vivo."))


def systems_html(composed) -> str:
    """Estado por sistema (centro de mando, Foundation Release del 2026-12-07; brief §5.1): los cuatro dominios del UPS
    del paciente activo, cada valor con su unidad y su sello, o «Sin dato» con el motivo. Solo nombra valores que tienen
    nombre en español; los demás se cuentan (un nombre interno en inglés no se muestra). No calcula nada."""
    if composed is None:        # un solo renglón: el vacío lo explica el monitor de arriba (2026-12-09)
        names = ", ".join(t(title) for _domain, title in SYSTEMS)
        return (f"<div class='bc-systems bc-systems-empty'>{seal_html(*NO_DATA_SEAL)} "
                f"{names}: {t('sin datos hasta que haya un paciente activo.')}</div>")
    cards = []
    for domain, title in SYSTEMS:
        lines = []
        descriptors = composed.state.all_domains()[domain].descriptors
        if not descriptors:
            lines.append(seal_html(*NO_DATA_SEAL) + " "
                         + t("Sin dato: el UPS no tiene valores de este sistema para el paciente activo."))
        order = list(DESCRIPTOR_ES)       # primero lo medido o simulado (FC, FR, SpO₂), después los puntos y cocientes
        named = sorted(((n, d) for n, d in descriptors.items() if n in DESCRIPTOR_ES), key=lambda nd: order.index(nd[0]))
        for name, d in named[:SYSTEM_SHOWN]:
            lines.append(f"<b>{descriptor_label(name)}</b> · {_value_with_unit(d)} "
                         f"{seal_for(d, composed.origins.get((domain, name)))}")
        rest = len(descriptors) - min(len(named), SYSTEM_SHOWN)
        if rest == 1:
            lines.append(t("y 1 valor más en el gemelo digital"))
        elif rest > 1:
            lines.append(t("y {n} valores más en el gemelo digital").format(n=rest))
        cards.append(f"<div class='bc-system'><div class='bc-eyebrow'>{t(title)}</div>{'<br>'.join(lines)}</div>")
    return f"<div class='bc-systems'>{''.join(cards)}</div>"


def _render_systems(composed) -> None:
    st.markdown(f"### {t('Estado por sistema')}")
    st.markdown(systems_html(composed), unsafe_allow_html=True)


# ── Actividad reciente y alertas del UPS (cierre de la Fase 1 de la Foundation Release, 2026-12-07; brief §5.1) ──────
# Solo leen el UPS: los snapshots guardados del paciente activo y los eventos de su paciente compuesto. Nada se calcula,
# nada se rellena; el `source_detail` crudo no se muestra (son códigos internos): la procedencia va en palabras.

ACTIVITY_SHOWN = 5          # guardados que se listan; los demás se cuentan
# Severidad del UPS -> palabra (el color la acompaña, nunca la sustituye).
SEVERITY_ES = {"INFO": "Información", "WARNING": "Advertencia", "CRITICAL": "Crítico"}
# Qué marca cada evento del catálogo cerrado del UPS (`EventType`), con la banda de su descripción en `builder.py`. Una
# prueba exige una entrada por evento: un evento nuevo no puede quedar fuera del «Sin alertas».
from domain.physiology.state.schema import EventType  # noqa: E402

EVENT_RULE_ES = {
    EventType.PULSE_NEWS2_3_POINTS: "pulso en la banda de 3 puntos NEWS2 (≤ 40 o ≥ 131 lpm)",
    EventType.SPO2_NEWS2_3_POINTS: "SpO₂ en la banda de 3 puntos NEWS2, escala 1 (≤ 91 %)",
}
# Procedencia -> (singular, plural) para contar los valores del paciente.
PROVENANCE_COUNT_ES = {
    "Medido": ("medido", "medidos"),
    "Simulado": ("simulado", "simulados"),
    "Calculado por modelo": ("calculado por modelo", "calculados por modelo"),
    "Referencia citada": ("referencia citada", "referencias citadas"),
    "Arrastre temporal": ("de un guardado anterior", "de guardados anteriores"),
}
_KIND_OF_WORD = {word: kind for kind, word in PROVENANCE_SEAL.values()}


@dataclass(frozen=True)
class ActivityItem:
    """Un guardado al UPS: cuándo, qué valores con nombre trae, cuántos más, y su procedencia en palabras."""

    snapshot_id: str
    age_s: float
    names: list
    unnamed: int
    provenances: list
    rule_copy: bool


def _age_s(ts) -> float:
    from datetime import datetime, timezone

    aware = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)   # la base guarda UTC sin zona
    return max(0.0, (datetime.now(timezone.utc) - aware).total_seconds())


def recent_activity(session, patient_id: str, limit: int = ACTIVITY_SHOWN) -> list:
    """Los últimos `limit` guardados del paciente, del más nuevo al más viejo (dos consultas acotadas)."""
    from domain.physiology.state.models import SnapshotRecord, ValueRecord
    from domain.physiology.state.repository import is_composer_copy
    from domain.physiology.state.schema import Provenance

    snaps = (session.query(SnapshotRecord).filter(SnapshotRecord.patient_id == patient_id)
             .order_by(SnapshotRecord.timestamp.desc(), SnapshotRecord.created_at.desc()).limit(limit).all())
    if not snaps:
        return []
    rows = session.query(ValueRecord).filter(ValueRecord.snapshot_id.in_([s.id for s in snaps])).all()
    by_snap: dict = {}
    for row in rows:
        by_snap.setdefault(row.snapshot_id, []).append(row)
    order = list(DESCRIPTOR_ES)
    items = []
    for snap in snaps:
        values = by_snap.get(snap.id, [])
        descriptors = {v.descriptor for v in values}
        named = sorted((d for d in descriptors if d in DESCRIPTOR_ES), key=order.index)
        words = []
        for v in values:
            word = PROVENANCE_SEAL.get(Provenance(v.provenance).name, NO_DATA_SEAL)[1]
            if word not in words:
                words.append(word)
        items.append(ActivityItem(snap.id, _age_s(snap.timestamp), [DESCRIPTOR_ES[d] for d in named],
                                  len(descriptors) - len(named), words,
                                  any(is_composer_copy(v.source_detail) for v in values)))
    return items


def _seals(words) -> str:
    return " ".join(seal_html(_KIND_OF_WORD.get(w, NO_DATA_SEAL[0]), w) for w in words)


def activity_html(patient_id: Optional[str], items: list, total: Optional[int] = None) -> str:
    from app.utils.patient_banner import age_text

    if patient_id is None:
        body = t("Sin paciente activo: no hay guardados que mostrar.")
        return f"<div class='bc-system bc-activity'>{seal_html(*NO_DATA_SEAL)} {body}</div>"
    if not items:
        body = t("Todavía no hay guardados de este paciente en el UPS.")
        return f"<div class='bc-system bc-activity'>{seal_html(*NO_DATA_SEAL)} {body}</div>"
    lines = []
    for item in items:
        what = ", ".join(t(n) for n in item.names[:SYSTEM_SHOWN])        # como en «Estado por sistema»: tres nombres
        rest = item.unnamed + max(0, len(item.names) - SYSTEM_SHOWN)
        if rest:
            more = (t("y 1 valor más") if rest == 1 else t("y {n} valores más").format(n=rest))
            what = f"{what} {more}" if what else (t("1 valor") if rest == 1 else t("{n} valores").format(n=rest))
        copy = f" · {t('copia para una regla de acoplamiento')}" if item.rule_copy else ""
        lines.append(f"<li><span class='bc-franja-when'>{age_text(item.age_s, t)}</span> · <b>{what}</b>{copy} "
                     f"{_seals(item.provenances)}</li>")
    older = (total or len(items)) - len(items)
    if older > 0:
        lines.append("<li>" + (t("y 1 guardado anterior") if older == 1
                               else t("y {n} guardados anteriores").format(n=older)) + "</li>")
    return f"<div class='bc-system bc-activity'><ul>{''.join(lines)}</ul></div>"


def alerts_html(composed) -> str:
    from app.utils.design_system import PALETTE
    from app.utils.patient_banner import age_text

    if composed is None:
        body = t("Sin paciente activo: no hay alertas que evaluar.")
        return f"<div class='bc-system bc-alerts'>{seal_html(*NO_DATA_SEAL)} {body}</div>"
    color = {"INFO": PALETTE.NEUTRAL, "WARNING": PALETTE.WARNING, "CRITICAL": PALETTE.CRITICAL}
    parts = []
    events = list(composed.state.events)
    if events:
        lines = []
        for e in events:
            sev = e.severity.name
            word = PROVENANCE_SEAL.get(e.provenance.name, NO_DATA_SEAL)[1]
            lines.append(f"<li><b style='color:{color.get(sev, PALETTE.NEUTRAL)};'>{t(SEVERITY_ES.get(sev, sev))}</b>"
                         f" · {e.description} {_seals([word])} "
                         f"<span class='bc-franja-when'>{age_text(_age_s(e.timestamp), t)}</span></li>")
        parts.append(f"<ul>{''.join(lines)}</ul>")
    else:
        rules = "; ".join(t(r) for r in EVENT_RULE_ES.values())
        parts.append(f"<p class='bc-alerts-none'><b>{t('Sin alertas')}</b></p><p class='bc-alerts-why'>"
                     + t("el UPS no emitió ningún evento para el paciente activo. Los eventos que emite: {rules}. "
                         "Que no haya alertas no es una evaluación clínica.").format(rules=rules) + "</p>")
    counts: dict = {}
    for domain, state in composed.state.all_domains().items():
        for name, d in state.descriptors.items():
            word = ("Arrastre temporal" if (domain, name) in composed.origins
                    else PROVENANCE_SEAL.get(d.provenance.name, NO_DATA_SEAL)[1])
            counts[word] = counts.get(word, 0) + 1
    if counts:
        listed = " · ".join(f"{n} {t(PROVENANCE_COUNT_ES[w][0 if n == 1 else 1])}"
                            for w, n in counts.items() if w in PROVENANCE_COUNT_ES)
        parts.append(f"<p>{t('Valores del paciente')}: {listed}. {t('Último guardado')}: "
                     f"{age_text(_age_s(composed.state.timestamp), t)}.</p>")
    else:
        parts.append(f"<p>{seal_html(*NO_DATA_SEAL)} {t('El UPS no tiene valores de este paciente.')}</p>")
    return f"<div class='bc-system bc-alerts'>{''.join(parts)}</div>"


def _render_activity_and_alerts(pid: Optional[str], composed) -> None:
    with st.container(key="bc_stack_today"):
        activity, alerts = st.columns([7, 5], gap="large")
    with activity:
        st.markdown(f"### {t('Actividad reciente')}")
        items, total = [], None
        if pid is not None:
            from app.utils.patient_session import get_active_session_factory

            with get_active_session_factory()() as session:
                items = recent_activity(session, pid)
            total = snapshot_count(pid)
        st.markdown(activity_html(pid, items, total), unsafe_allow_html=True)
    with alerts:
        st.markdown(f"### {t('Alertas y estado del UPS')}")
        st.markdown(alerts_html(composed), unsafe_allow_html=True)


def _render_next_step(has_patient: bool) -> None:
    """Qué hacer a continuación: seguir la Ruta (la acción principal, si el monitor no la ofreció ya) y abrir un
    laboratorio o «Pregunta a Biocore» (accesos rápidos)."""
    from app.supermodules.hubs import render_continue_button
    from app.utils import navigation as nav
    from app.shell.spaces import TITLE_OF

    st.markdown(f"### {t('Accesos rápidos')}")
    with st.container(horizontal=True, vertical_alignment="center", key="bc_quick", gap="small"):
        if has_patient:
            render_continue_button()
        for url in QUICK_ACCESS:
            nav.link(url, t(TITLE_OF[url]))


def _render_twin_card(organ: C.Organ) -> None:
    from app.utils import navigation as nav

    pid, composed = _active_state()
    state = composed.state if composed is not None else None
    with st.container(key="bc_card_twin"):
        st.markdown(f"{icon_html(organ.icon_file)}<span class='bc-eyebrow'>{t('Gemelo digital · simulación')}</span>",
                    unsafe_allow_html=True)
        st.markdown(f"#### {t(organ.label)}")
        if organ.domain is None:
            st.caption(t("El UPS no tiene un dominio para este sistema; se estudia con la variabilidad cardiaca."))
        elif state is None:
            st.markdown(seal_html(*NO_DATA_SEAL) + " " + t("El paciente activo todavía no tiene un estado guardado en el UPS."),
                        unsafe_allow_html=True)
        else:
            descriptors = state.all_domains()[organ.domain].descriptors
            if not descriptors:
                st.markdown(seal_html(*NO_DATA_SEAL) + " " + t("El UPS del paciente activo no tiene valores de este sistema."),
                            unsafe_allow_html=True)
            for name, d in descriptors.items():
                st.markdown(f"**{descriptor_label(name)}** · {_value_with_unit(d)} &nbsp; "
                            f"{seal_for(d, composed.origins.get((organ.domain, name)))}",
                            unsafe_allow_html=True)
        nav.link("gemelo", t("Abrir el gemelo digital"))


def _go_to_topic(topic_key: str) -> None:
    from app.utils import navigation as nav

    st.session_state[C.SELECTED_TOPIC_KEY] = topic_key
    target = nav.page("temas")
    if target is not None:
        st.switch_page(target)


def _render_path(organ: C.Organ) -> None:
    from app.utils import navigation as nav
    from app.utils.design_system import route_arrow_html

    st.markdown(f"#### {t('Camino del órgano')}")      # T6.1: «Ruta» es el destino del menú y su tarjeta
    for i, (label, kind, target) in enumerate(C.PATHS[organ.key]):
        side = "a" if i % 2 == 0 else "b"
        if i:   # flecha desde el nodo anterior: a la derecha si este nodo va a la derecha (zigzag)
            st.markdown(route_arrow_html("derecha" if side == "b" else "izquierda"), unsafe_allow_html=True)
        with st.container(key=f"bc_node_{side}_{organ.key}_{i}"):
            if kind == "tema":
                st.button(t(label), key=f"bc_go_{organ.key}_{i}", on_click=_go_to_topic, args=(target,))
            else:
                nav.link(target, t(label))


@st.cache_data(show_spinner=False)
def _recording(key: str):
    from src.signals import reference_recordings as R

    data = R.ptb_s0010() if key == "ptb_s0010" else R.cap_n16()
    return data, R.source_line(key)


def render_recording_info(organ: C.Organ, key_prefix: str = "bc_info") -> None:
    """Un trazo REAL del repositorio para el órgano, con su procedencia; sin registro, lo dice (lo usa «Hallazgos»)."""
    st.markdown(f"#### {t('Registro real')}")
    if organ.recording is None:
        st.markdown(seal_html(*NO_DATA_SEAL) + " " + t("Sin registro real en el repositorio para este sistema."),
                    unsafe_allow_html=True)
        return
    data, source = _recording(organ.recording)
    if organ.recording == "ptb_s0010":
        from app.utils import ecg_paper

        fig = ecg_paper.strip_figure(data["leads"]["II"], data["fs"], lead="II", duration_s=4.0,
                                     filter_label=ecg_paper.NO_FILTER_LABEL)
        ecg_paper.render(fig, key=f"{key_prefix}_ecg")
    else:
        import numpy as np
        import plotly.graph_objects as go

        from app.utils.design_system import PALETTE

        lead = "P4-O2" if "P4-O2" in data["leads"] else next(iter(data["leads"]))
        y = np.asarray(data["leads"][lead][: int(5 * data["fs"])], dtype=float)
        fig = go.Figure(go.Scatter(x=np.arange(y.size) / data["fs"], y=y, mode="lines",
                                   line=dict(color=PALETTE.TRAZO, width=1.4), name=lead))
        fig.update_layout(height=220, margin=dict(l=10, r=10, t=10, b=30), paper_bgcolor=PALETTE.BACKGROUND,
                          plot_bgcolor=PALETTE.BACKGROUND, font=dict(color=PALETTE.TEXT),
                          xaxis=dict(title=t("tiempo (s)"), gridcolor=PALETTE.GRID),
                          yaxis=dict(title=f"{lead} (µV)", gridcolor=PALETTE.GRID))
        st.plotly_chart(fig, use_container_width=True, key=f"{key_prefix}_eeg")
    st.markdown(seal_html("registro-real", source), unsafe_allow_html=True)


def _render_learn_card(organ: C.Organ) -> None:
    from app.utils import navigation as nav

    topics = C.topics_for(organ.key)
    with st.container(key="bc_card_learn"):
        st.markdown(f"### {t('Biblioteca')}")          # 2026-11-19: el nombre del destino de la T5 (antes «Aprender»)
        if not topics:
            st.caption(t("Este sistema todavía no tiene un tema firmado; está en sus laboratorios."))
        else:
            topic = topics[0]
            st.markdown(f"**{t('Concepto')} · {topic.theory.title}**")
            st.markdown(topic.theory.idea or "Sin idea firmada para este tema.")
            if i18n.is_english():          # el tema y la ficha están firmados en español
                st.caption(i18n.SIGNED_CONTENT_NOTE)
            questions = C.quiz_questions(topic, limit=1)
            if questions:
                q = questions[0]
                st.markdown(f"**{t('Ficha de estudio')}**")
                st.markdown(q.prompt)
                if st.toggle(t("Pista"), key=f"bc_hint_{organ.key}"):
                    st.caption(f"{t('De la teoría firmada')}: {topic.theory.idea}")
                if st.toggle(t("Ver respuesta"), key=f"bc_answer_{organ.key}"):
                    st.markdown(f"**{q.correct_choice}**")
                    if q.explanation:
                        st.caption(q.explanation)
                    if q.source:
                        st.caption(f"{t('Fuente')}: {q.source}")
            st.button(t("Abrir el tema"), key=f"bc_open_topic_{organ.key}", on_click=_go_to_topic, args=(topic.key,))
        nav.link("biblioteca", t("Ir a la Biblioteca"))


def _render_practice_card() -> None:
    from app.supermodules.session_learning_view import summarize
    from app.utils import navigation as nav
    from app.utils.session_learning import get_session_log

    summary = summarize(get_session_log())
    with st.container(key="bc_card_practice"):
        st.markdown(f"### {t('Ruta')}")                # antes «Practicar»
        st.markdown(f"**{t('Avance de esta sesión')}**")
        if summary.total == 0:
            st.caption(t("Todavía no hay respuestas registradas en esta sesión."))
        else:
            correct = sum(row.correct for row in summary.concepts)
            st.markdown(f"<span class='bc-value'>{correct} {t('de')} {summary.total}</span>", unsafe_allow_html=True)
            st.caption(t("respuestas correctas en esta sesión"))
        nav.link("ruta", t("Ir a la Ruta"))
        nav.link("mi-sesion", t("Tu aprendizaje en esta sesión"))


def _render_labs_card() -> None:
    from app.utils import navigation as nav
    from app.utils.patient_banner import peek_active_patient_id

    pid = peek_active_patient_id()
    with st.container(key="bc_card_clinical"):
        st.markdown(f"### {t('Paciente')}")            # antes «Explorar»
        st.markdown(f"**{t('Expediente')}**")
        if pid is None:
            st.caption(t("Sin paciente activo."))
        else:
            count = snapshot_count(pid)
            saved = (t("1 estado guardado en el UPS") if count == 1
                     else f"{count} {t('estados guardados en el UPS')}")
            st.markdown(f"{t('Paciente')} `{pid[:8]}` · {saved}")
        nav.link("paciente", t("Ir a Paciente"))
        nav.link("gemelo", t("Ir al gemelo digital"))
        nav.link("comparar", t("Comparar pacientes"))
        nav.link("pacientes", t("Pacientes"))


def render_home_dashboard() -> None:
    """Hoy (experiencia visual, 2026-12-09): el título y el logo discreto; el monitor del paciente activo como
    protagonista (o un solo estado vacío); qué datos tiene cada sistema; la actividad y las alertas del UPS; qué hacer a
    continuación; y, debajo, explorar por órgano con las tres puertas (Biblioteca, Ruta y Paciente)."""
    from app.utils import navigation as nav
    from app.utils.patient_banner import read_active_vitals

    vitals = read_active_vitals()
    _render_sticky(vitals)
    _render_header()
    _render_monitor(vitals)
    pid, composed = _active_state()
    _render_systems(composed)
    if pid is not None:
        _render_activity_and_alerts(pid, composed)
    _render_next_step(pid is not None)

    st.markdown(f"<h2 class='bc-section'>{t('Explorar por órgano')}</h2>", unsafe_allow_html=True)
    choice = st.pills(t("Órganos"), [o.key for o in C.ORGANS], default=C.ORGANS[0].key, key=C.SELECTED_ORGAN_KEY,
                      format_func=lambda k: t(C.ORGAN_BY_KEY[k].label), label_visibility="collapsed")
    organ = C.ORGAN_BY_KEY[choice or C.ORGANS[0].key]

    with st.container(key="bc_stack_explore"):
        center, right = st.columns([3, 2], gap="large")
        with center:
            _render_twin_card(organ)
            _render_path(organ)
        with right:
            _render_learn_card(organ)
            _render_practice_card()
            _render_labs_card()

    st.caption(t("La IA (narrador y explicaciones) es opcional: sin clave, todo lo demás funciona igual."))
    nav.link("ajustes", t("Ajustes: clave de IA"))
