"""Instrumentos de EEG (T4 de la ruta integrada, 2026-11-18).

El código se movió tal cual desde `app/supermodules/eeg_neuro_lab/page_content.py`: ningún cálculo, texto clínico,
cita ni compuerta cambió. La página de siempre es ahora la composición de estos instrumentos con `PAGE` (mismos
controles sin clave en el menú lateral); una estación de la ruta los monta con `station_context(prefijo)`.

- `fuente`: origen de los datos y la señal. Desde el 2026-12-02 (validación de simulaciones) la fuente por omisión es
  el registro real CAP n16; el EEG sintético y sus patrones se borraron. En una estación solo se ofrece ese registro: ni
  el EEG en vivo (pide consentimiento y un equipo) ni un CSV (no se sabe de quién viene).
- `senales`: los canales en el lienzo de señal (papel de Cerebro), «medir un tramo» y la potencia de banda por canal.
- `metricas`: banda dominante y DAR, TBR y BAR con su cita (sin «Clasificación» banda → estado desde el 2026-11-19).
- `guardar`: el único camino de escritura al UPS de este laboratorio (botón explícito), solo con un equipo en vivo."""

from __future__ import annotations

import io
import math
import os
import shutil
import tempfile
import zlib
from dataclasses import dataclass, field, replace
from typing import Any, List, Optional, Tuple

import numpy as np
import streamlit as st

from app.instruments import base as instrument_base
from app.instruments.base import InstrumentContext, InstrumentResult, source_control
from app.shell.signal_canvas import CanvasChannel, CanvasScale, canvas_spec, render_signal_canvas
from app.shell.tramo import (TramoRow, faltan_muestras, filas_base, render_tramo, segment, tramo_control,
                             tramo_vigente)
from app.utils.design_system import (BADGES, GRAMMAR_NEUTRAL_STATE, render_error_state, render_metric_card,
                                     render_no_data, resolve_metric_card)
from src.signals.eeg.eeg_analyzer import FINDING_LABELS_ES, band_label_es

try:
    from src.signals.eeg import (
        EegAnalyzer,
        classify_dar, classify_tbr, DAR_CITATION, TBR_CITATION, BAR_CITATION,
    )
    Eeg_import_error = None
except ImportError as e:
    EegAnalyzer = None
    classify_dar = None
    classify_tbr = None
    DAR_CITATION = None
    TBR_CITATION = None
    BAR_CITATION = None
    Eeg_import_error = e

# Arco 2C (2026-09-14): motor de parametrización espectral (χ aperiódico). Import guardado: si `fooof` no resolviera,
# el resto del EEG (potencia de banda, BAR/DAR/TBR, guardado al gemelo) sigue funcionando sin χ.
try:
    from src.signals.eeg.spectral_model import CHI_CITATION, classify_chi, fit_aperiodic_component
    SpectralModel_import_error = None
except ImportError as e:
    fit_aperiodic_component = None
    classify_chi = None
    CHI_CITATION = None
    SpectralModel_import_error = e

from app.supermodules.eeg_neuro_lab import live_source as eeg_live_source

try:
    from app.reporting import export_lab_report
    import app.reporting as reporting
except Exception:
    export_lab_report = None
    reporting = None

REAL_RECORD_SOURCE = "Registro real: CAP n16 (vigilia, 30 s)"
CSV_SOURCE = "Cargar EEG desde CSV"
REAL_RECORD_NOT_SAVED = ("Es el EEG de otra persona (un registro real de PhysioNet), no el de tu paciente: no se guarda "
                         "en el gemelo.")


def load_eeg_csv(uploaded_file):
    raw = uploaded_file.getvalue().decode('utf-8', errors='replace')
    text = io.StringIO(raw)
    try:
        data = np.genfromtxt(text, delimiter=',', names=True, dtype=float, invalid_raise=False)
    except ValueError:
        text.seek(0)
        data = np.genfromtxt(text, delimiter=',', dtype=float)

    result = {}
    time = None
    if data is None or (hasattr(data, 'size') and data.size == 0):
        return result, np.array([])

    if hasattr(data, 'dtype') and data.dtype.names is not None:
        names = list(data.dtype.names)
        time_keys = [name for name in names if name.lower() in ('time', 't', 'timestamp', 'ts')]
        if time_keys:
            time = np.asarray(data[time_keys[0]], dtype=float)
        else:
            first_name = names[0]
            time = np.arange(len(data[first_name]), dtype=float)
        for name in names:
            if name.lower() in ('time', 't', 'timestamp', 'ts'):
                continue
            result[name] = np.asarray(data[name], dtype=float)
    elif isinstance(data, np.ndarray):
        if data.ndim == 1:
            time = np.arange(data.shape[0], dtype=float)
            result['EEG1'] = data
        else:
            time = np.arange(data.shape[0], dtype=float)
            for idx in range(min(data.shape[1], 8)):
                result[f'EEG{idx + 1}'] = np.asarray(data[:, idx], dtype=float)

    if time is None and result:
        time = np.arange(len(next(iter(result.values()))), dtype=float)

    result['time'] = time
    return result, time


@dataclass
class EegSeries:
    eeg_data: Any
    time: Any
    fs: float
    data_source: str
    signal_source: str
    channels: int
    live: Any = None
    hardware_source: bool = False
    interpretation_applies: bool = False
    cards: List[Tuple[str, Any]] = field(default_factory=list)


def _real_record():
    """El EEG real de la Biblioteca (CAP n16, 5 derivaciones bipolares, 100 Hz, 30 s) con su procedencia."""
    from src.signals import reference_recordings as RR

    d = RR.cap_n16()
    leads = dict(d["leads"])
    n = len(next(iter(leads.values())))
    detail = d["detail"] + (f" {d['hypnogram_check']}" if d.get("hypnogram_check") else "")
    return leads, np.arange(n) / d["fs"], d["fs"], RR.source_line("cap_n16"), detail


def _held_window(ctx: InstrumentContext, live, duration):
    """La ventana en vivo que se analiza queda fija en la sesión: arrastrar un tramo o mover un control repite la
    ejecución, y sin esto cada repetición medía una señal distinta de la marcada. Se toma otra al pulsar «Leer los
    últimos segundos», al cambiar de equipo, canales, filtro o duración, y al guardar (se guarda lo último del equipo,
    como siempre, y la pantalla pasa a mostrar eso). Sin señal en vivo se suelta: no hay análisis de una ventana vieja.
    La ventana guarda la hora a la que se tomó (`read_at`, revisión de la rama I3): la página la dice junto al lienzo."""
    store = ctx.k("eeg_live_window")
    if live is None:
        st.session_state.pop(store, None)
        return None
    ident = (live.label, float(live.fs), tuple(n for n in live.eeg if n != "time"),
             st.session_state.get("eeglab_live_mains"), duration)
    asked = st.session_state.get("eeglab_live_refresh") or st.session_state.get(ctx.k("eeg_lab_save_to_ups"))
    held = st.session_state.get(store)
    if asked or held is None or held[0] != ident:
        held = st.session_state[store] = (ident, replace(live, read_at=instrument_base.read_clock()))
    return held[1]


def _live_notices(panel, live) -> None:
    """Los avisos de la ventana que se ve (revisión de la rama, I3): las muestras perdidas al leerla y la calidad de
    cada uno de sus canales, con la hora de la lectura. Antes se dibujaban con cada lectura del equipo, aunque la
    señal y el análisis fueran los de la ventana fija."""
    if live is None:
        return
    when = instrument_base.read_time_text(live.read_at)
    prefix = f"{when}: " if when else ""
    for text in live.notices:
        panel.warning(prefix + text)
    for name in (n for n in live.eeg if n != "time"):
        quality = live.quality.get(name)
        if quality is not None and not quality.ok:
            panel.warning(f"{prefix}{name}: " + " ".join(quality.messages))


def fuente(ctx: InstrumentContext) -> Optional[EegSeries]:
    """La señal del análisis: el registro real CAP n16 o, en la página, un CSV o el EEG en vivo. `None` si el motor
    no cargó. Validación de simulaciones (2026-12-02): el EEG sintético (mezcla de senos por banda, sin modelo publicado
    y validado) y sus patrones con evento inyectado (imaginación motora, engagement) ya no se ofrecen."""
    if Eeg_import_error is not None or EegAnalyzer is None:
        render_error_state("El módulo de análisis de EEG no se ha podido cargar.", exception=Eeg_import_error)
        return None
    panel = ctx.panel
    k = ctx.auto_key
    sources = [REAL_RECORD_SOURCE]
    if not ctx.in_station:
        sources += [CSV_SOURCE, eeg_live_source.SOURCE_LABEL]
    signal_source = source_control(panel, "Origen de datos", sources, key=k("eeg_source"))   # fase 3: segmentado
    hardware_source = signal_source == eeg_live_source.SOURCE_LABEL

    uploaded_file = None
    live = None
    if signal_source == CSV_SOURCE:
        uploaded_file = panel.file_uploader(
            "Sube un archivo CSV de EEG",
            type=['csv'],
            help="Las columnas pueden incluir datos de EEG y una columna de tiempo opcional.",
            key=k("eeg_csv"),
        )
        if uploaded_file is not None:
            panel.success("Archivo EEG cargado correctamente.")
        else:
            panel.info("Cargue un CSV para visualizar datos reales de EEG.")
    elif hardware_source:
        duration = panel.slider("Duración (segundos)", min_value=10, max_value=120, value=30, step=10,
                                key=k("eeg_duration"))
        live = eeg_live_source.render_live_source(duration, panel)    # None sin señal en vivo: no hay respaldo
        live = _held_window(ctx, live, duration)
        _live_notices(panel, live)
        panel.write("El análisis usa los últimos segundos del equipo conectado (control «Duración»). Sin señal en vivo "
                    "no se analiza nada.")

    if not hardware_source:     # otra fuente: al volver al equipo se lee de nuevo
        st.session_state.pop(ctx.k("eeg_live_window"), None)

    fs = 0.0
    if signal_source == CSV_SOURCE:
        eeg_data, time, data_source = {}, np.array([]), "CSV: sin archivo"
        if uploaded_file is not None:
            eeg_data, time = load_eeg_csv(uploaded_file)
            data_source = "CSV cargado"
            if len(time) > 1:
                fs = float(round(1.0 / np.median(np.diff(time)), 2))
            if not eeg_data or 'time' not in eeg_data:
                eeg_data, time, data_source = {}, np.array([]), "Error de carga CSV"
    elif hardware_source:
        data_source, eeg_data, time = "Hardware en vivo: sin señal", {}, np.array([])
        if live is not None:
            eeg_data, time, fs, data_source = live.eeg, live.time, live.fs, live.label
    else:
        eeg_data, time, fs, data_source, detail = _real_record()
        # Instrumento primero (2026-12-23): la procedencia completa del registro, plegada (mismo texto).
        with st.expander("Sobre este registro", expanded=False):
            st.caption(f"{data_source}. {detail} {REAL_RECORD_NOT_SAVED}")
    channels = len([key for key in eeg_data if key != 'time'])
    # Con EEG real la banda dominante nunca se traduce a un estado (`live_source.REAL_EEG_NOTE`).
    return EegSeries(eeg_data, time, fs, data_source, signal_source, channels, live, hardware_source, False)


# ── Lienzo y «medir un tramo» (identidad v2, fase 3, tarea 4; docs/evolution/11_IDENTIDAD_V2.md §3.2 y §8.5) ────────────
# El tramo usa la MISMA función que el canal entero (`EegAnalyzer.analyze`, con su compuerta), aplicada al trozo [a, b).
# Ningún número, umbral ni juicio nuevo.
TRAMO_HOW = (
    "**Medir un tramo.** Arrastra sobre el lienzo con el ratón o mueve el control «Tramo a medir (s)». Del tramo se "
    "miden su duración (cálculo directo) y, en cada canal, la potencia de las cinco bandas con el mismo análisis que el "
    "canal completo: se filtra y se analiza solo el trozo, así que un tramo corto o con muchos artefactos dice «sin "
    "dato» con su motivo."
)
_TRAMO_EMPTY = "el tramo no tiene muestras dentro (su inicio y su final coinciden o están entre dos muestras)"
_BANDS = (("Delta", "delta"), ("Theta", "theta"), ("Alfa", "alpha"), ("Beta", "beta"), ("Gamma", "gamma"))


def _channel_names(s: EegSeries) -> List[str]:
    return [key for key in s.eeg_data.keys() if key != 'time']


def _unit(s: EegSeries) -> str:
    """El registro real y el equipo en vivo están en µV; un CSV no declara su unidad."""
    return "unidades del archivo" if s.signal_source == CSV_SOURCE else "µV"


def _drawable(s: EegSeries) -> bool:
    """Hay canales con muestras y una frecuencia de muestreo con la que dibujar el tiempo."""
    names = _channel_names(s)
    return bool(names) and math.isfinite(s.fs) and s.fs > 0 and all(len(s.eeg_data[n]) for n in names)


def canvas_spec_eeg(s: EegSeries, tramo=None) -> Optional[dict]:
    """Los canales apilados en el lienzo con el papel de Cerebro, cada uno con su propia escala vertical. El tiempo
    cuenta desde la primera muestra (muestra ÷ muestras/s). `None` si no hay muestras o no hay una frecuencia de
    muestreo con la que dibujar el tiempo."""
    if not _drawable(s):
        return None
    names = _channel_names(s)
    from_csv = s.signal_source == CSV_SOURCE
    unit = _unit(s)
    label = (f"{unit}{' (sin verificar)' if from_csv else ''} · cada canal con su propia escala vertical · "
             f"{s.fs:g} muestras/s")
    if from_csv:    # la columna de tiempo del archivo solo da la frecuencia: se dice cómo se cuenta el tiempo
        label += " · tiempo = muestra ÷ muestras/s"
    channels = [CanvasChannel(n, s.eeg_data[n], float(s.fs), unit) for n in names]
    return canvas_spec(channels, system="cerebro", scale=CanvasScale(None, None, label), caption="EEG por canal",
                       tramo=tramo, min_px_per_s=EEG_MIN_PX_PER_S)


# Identidad v2, fase 3, tarea 7: a 390 px los 30 s del registro eran una banda negra. Con 25 px por segundo (casi un
# cuadro grueso del papel, 30 px, por segundo) se distingue la forma de la onda; a lo angosto el papel se desliza y lo
# dice. Es una elección de dibujo: no cambia ninguna muestra ni ningún cálculo.
EEG_MIN_PX_PER_S = 25.0


def tramo_rows(leads, fs: float, tramo, EegAnalyzerCls) -> List[TramoRow]:
    """Las lecturas del tramo [a, b): duración, muestras que faltan y, por canal, las cinco potencias de banda. Lo que
    no se puede medir dice «sin dato» con su motivo; un tramo vacío o con huecos no llama al analizador."""
    parts = {name: segment(values, fs, tramo) for name, values in leads.items()}
    rows = filas_base(tramo, sum(missing for _, missing in parts.values()))
    if len(parts) > 1:
        rows[1] = replace(rows[1], unit=f"entre los {len(parts)} canales")
    for name, (trozo, faltan) in parts.items():
        value, reason = None, None
        if trozo.size == 0:
            reason = _TRAMO_EMPTY
        elif faltan:
            reason = f"{faltan_muestras(faltan)} en el tramo y el análisis de bandas no mide una señal con huecos"
        else:
            try:
                result = EegAnalyzerCls(fs=fs).analyze(trozo)
            except ValueError:
                # El pasa-banda del análisis necesita más del doble de su corte superior.
                reason = f"a {fs:g} muestras/s no se puede aplicar el filtro de 0.5–40 Hz del análisis"
            else:
                if result.available:
                    value = " · ".join(f"{label} {result.band_power[key]:.2f}" for label, key in _BANDS)
                else:
                    reason = result.reason
        rows.append(TramoRow(f"Potencia de banda · {name}", value, "", BADGES.MEASURED, reason, wide=True))
    return rows


def _tramo_key(ctx: InstrumentContext, s: EegSeries) -> str:
    """Clave del control del tramo: lleva la fuente y el registro, para que cambiar de señal no arrastre el tramo. En
    vivo no entran las muestras ni su número: la ventana cambia entre ejecuciones y el tramo es el de la que se ve."""
    ident = f"{s.signal_source}|{s.data_source}|{float(s.fs):g}"
    crc = zlib.crc32(ident.encode("utf-8"))
    if not s.hardware_source:
        for name in _channel_names(s):
            crc = zlib.crc32(name.encode("utf-8") + np.ascontiguousarray(s.eeg_data[name], dtype=float).tobytes(), crc)
    return ctx.k(f"eeg_tramo_{crc:08x}")


def _lienzo(ctx: InstrumentContext, s: EegSeries) -> None:
    """El lienzo y, justo después, el tramo y sus lecturas. Un arrastre repite la ejecución desde el control del tramo:
    nada costoso ni con efecto va antes de él."""
    names = _channel_names(s)
    if not _drawable(s):
        render_no_data("Trazo del EEG", "no hay una frecuencia de muestreo o muestras con las que dibujar el tiempo "
                                        "(un CSV necesita su columna de tiempo).")
        return
    duration = len(s.eeg_data[names[0]]) / s.fs
    key = _tramo_key(ctx, s)
    dragged = render_signal_canvas(canvas_spec_eeg(s, tramo_vigente(key, duration)), key=ctx.k("eeg_lienzo"))
    tramo = tramo_control(duration, key=key, canvas_tramo=dragged,
                          ambito="la ventana que se ve" if s.hardware_source else "el registro")
    render_tramo(tramo_rows({n: s.eeg_data[n] for n in names}, s.fs, tramo, EegAnalyzer), key=ctx.k("bc_eeg_tramo"))
    if ctx.in_station:      # en la página, la nota va en «Cómo funciona»; una estación no tiene esa pestaña
        st.caption(TRAMO_HOW)


def senales(ctx: InstrumentContext, s: EegSeries) -> List[Tuple[str, Any]]:
    """El lienzo, el tramo y la potencia de banda por canal; devuelve `(canal, resultado)` de cada canal analizado."""
    analyzer = EegAnalyzer(fs=s.fs)
    analysis_cards = []    # sin canales (fuente en vivo sin señal, CSV vacío) la columna de métricas no tiene qué leer
    eeg_data, time, fs = s.eeg_data, s.time, s.fs
    st.markdown("## Señales EEG")
    st.markdown(f"**Fuente de datos:** {s.data_source}  ")
    if s.data_source == "CSV cargado":
        st.markdown(f"**Frecuencia de muestreo estimada:** {fs:.2f} Hz")
    elif s.live is not None:
        read = instrument_base.read_time_text(getattr(s.live, "read_at", None))
        st.markdown(f"**Muestreo del equipo:** {fs:g} Hz · {len(time) / fs:.0f} s leídos"
                    + (f" · {read}" if read else "") + " (se actualizan con «Leer los últimos segundos»)")

    display_leads = _channel_names(s)

    if len(display_leads) == 0:
        st.warning("No hay datos EEG válidos." + ("" if s.hardware_source else " Cargue un archivo CSV."))
    else:
        _lienzo(ctx, s)

        # Tanda 2 de la fase 1: el detalle por canal, a demanda (el cálculo no cambia).
        with st.expander("Análisis de potencia de banda por canal", expanded=False):
            st.markdown("## Análisis de potencia de banda")
            analysis_cards = []
            for lead in display_leads:
                result = analyzer.analyze(eeg_data[lead])
                analysis_cards.append((lead, result))
                st.markdown(f"### Canal {lead}")
                # Arco 2A: `result.available=False` (degradación tipo-PLV) deja `summary=None`/`band_power={}` --
                # mostrar el motivo en vez de `.write(None)` o un KeyError sobre un dict vacío.
                if not result.available:
                    st.caption(f"{ctx.deco('⚠️')}{result.reason}")
                    continue
                st.write(eeg_live_source.channel_summary(result))
                band_table = {
                    'Delta': f"{result.band_power['delta']:.2f}",
                    'Theta': f"{result.band_power['theta']:.2f}",
                    'Alfa': f"{result.band_power['alpha']:.2f}",
                    'Beta': f"{result.band_power['beta']:.2f}",
                    'Gamma': f"{result.band_power['gamma']:.2f}",
                }
                st.write(band_table)

    s.cards = analysis_cards
    return analysis_cards


def _cls(ctx: InstrumentContext, classification):
    """En una estación (sin emoji), la clasificación lleva la palabra «Clasificación:» en lugar de su emoji de color;
    el nivel y la etiqueta (y el color del borde) no cambian. En la página, tal cual."""
    if classification is None or not ctx.in_station:
        return classification
    level, label, _badge = classification
    return (level, label, "Clasificación:")


def metricas(ctx: InstrumentContext, s: EegSeries):
    """Banda dominante, clasificación y DAR/TBR/BAR con su cita (y, en la página, el informe exportable). Devuelve el
    resultado del primer canal, el que se guarda (o `None`)."""
    analysis_cards = s.cards
    st.markdown("## Métricas")
    overall = analysis_cards[0][1] if analysis_cards else None
    # Arco 2A (2026-09-11): degradación tipo-PLV -- `overall.available` puede ser `False` (rechazo de artefactos dejó
    # menos de `MIN_CLEAN_EEG_DURATION_S` de señal limpia). Entonces `dominant_band`/`classification` son `None`.
    if overall is not None and not overall.available:
        st.info(f"Canal {analysis_cards[0][0]}: {overall.reason}")
    elif overall is not None:
        # Tanda de heurísticas (2026-11-19): la banda dominante es la de más potencia (Welch) entre las bandas del
        # glosario IFCN: un cálculo directo, no una «Heurística». La «Clasificación» (banda → estado: «Despierto
        # relajado»…) no tenía fuente y ya no se muestra con ninguna fuente.
        render_metric_card(
            "Banda dominante", band_label_es(overall.dominant_band),
            provenance=BADGES.MEASURED, citation="la banda con más potencia (Welch); bandas del glosario [IFCN2017]",
        )
        shown_findings = eeg_live_source.visible_findings(overall.findings)
        with st.expander("Interpretación y hallazgos: DAR, TBR, BAR y potencias", expanded=False):
            st.markdown("### Interpretación Clínica")
            st.write("Se muestran las mediciones (potencias, cocientes con su fuente) sin traducirlas a un estado: "
                     "la traducción banda → estado no tiene una fuente que BIOCORE pueda citar.")
            st.markdown("### Hallazgos clínicos EEG")
            # Consolidación Visual Tanda 3 (2026-09-21): DAR/TBR/BAR con `render_metric_card` (misma expresión que el
            # informe exportado, cero cambio de valor); las tres claves de ratio se excluyen del loop genérico.
            _ratio_keys = {'Delta/Alpha Ratio (DAR)', 'Theta/Beta Ratio (TBR)', 'Beta/Alpha Ratio (BAR)'}
            if classify_dar is not None:
                if overall.dar is not None:
                    render_metric_card(
                        'DAR (Delta/Alfa)', f'{overall.dar:.2f}',
                        classification=_cls(ctx, classify_dar(overall.dar)), citation=DAR_CITATION,
                    )
                else:
                    render_metric_card(
                        'DAR (Delta/Alfa)', None,
                        unavailable_reason='indefinido -- sin ritmo alfa medible (alpha_power ~0)',
                    )
            if classify_tbr is not None:
                if overall.tbr is not None:
                    render_metric_card(
                        'TBR (Theta/Beta)', f'{overall.tbr:.2f}',
                        classification=_cls(ctx, classify_tbr(overall.tbr)), citation=TBR_CITATION,
                    )
                else:
                    render_metric_card(
                        'TBR (Theta/Beta)', None,
                        unavailable_reason='indefinido -- sin ritmo beta medible (beta_power ~0)',
                    )
            # BAR: sin `classify_bar()` a propósito (Schutter 2006 no establece zonas clínicas de 3 niveles):
            # `GRAMMAR_NEUTRAL_STATE` sin `classification=`, el marco queda NEUTRAL.
            if overall.bar is not None:
                render_metric_card(
                    'BAR (Beta/Alfa)', f'{overall.bar:.2f}',
                    provenance=BADGES.CLINICAL, grammar=GRAMMAR_NEUTRAL_STATE, citation=BAR_CITATION,
                )
            else:
                render_metric_card(
                    'BAR (Beta/Alfa)', None,
                    unavailable_reason='indefinido -- sin ritmo alfa medible (alpha_power ~0)',
                )
            for key, value in shown_findings.items():
                if key in _ratio_keys:
                    continue
                shown = band_label_es(value) if key == "Dominant Band" else value
                st.write(f"**{FINDING_LABELS_ES.get(key, key)}:** {shown}")

        # El informe exportable escribe un archivo en la computadora: solo en la página del laboratorio.
        if not ctx.in_station and export_lab_report is not None and st.button("Exportar informe EEG"):
        # Se lee de `app.reporting` al exportar (como cuando la página se ejecutaba con runpy en cada pasada): así las
        # pruebas pueden redirigir el directorio del informe.
            _export_report(s, overall, shown_findings)
    return overall


def _export_report(s: EegSeries, overall, shown_findings) -> None:
    fs = s.fs
    metrics = {
        'data_source': s.data_source,
        'fs': fs,
        'dominant_band': overall.dominant_band,
        'classification': 'no se interpreta (sin fuente)',
    }
    for bname, val in overall.band_power.items():
        metrics[f'band_{bname}'] = float(val)
    notes = f"EEG Neuro Lab autogenerated report. {shown_findings.get('Clinical Note', '')}"
    findings = shown_findings

    # Consolidación Visual Tanda 2 (2026-09-21): cada valor del informe sale de la MISMA fuente que la app viva
    # (`resolve_metric_card()`); ninguno se fabrica: si un cociente es indefinido o χ degrada, va el motivo.
    honesty_cards = []
    if classify_dar is not None:
        if overall.dar is not None:
            honesty_cards.append(resolve_metric_card(
                'DAR (Delta/Alfa)', f'{overall.dar:.2f}',
                classification=classify_dar(overall.dar), citation=DAR_CITATION,
            ))
        else:
            honesty_cards.append(resolve_metric_card(
                'DAR (Delta/Alfa)', None,
                unavailable_reason='indefinido -- sin ritmo alfa medible (alpha_power ~0)',
            ))
    if classify_tbr is not None:
        if overall.tbr is not None:
            honesty_cards.append(resolve_metric_card(
                'TBR (Theta/Beta)', f'{overall.tbr:.2f}',
                classification=classify_tbr(overall.tbr), citation=TBR_CITATION,
            ))
        else:
            honesty_cards.append(resolve_metric_card(
                'TBR (Theta/Beta)', None,
                unavailable_reason='indefinido -- sin ritmo beta medible (beta_power ~0)',
            ))
    if overall.bar is not None:
        honesty_cards.append(resolve_metric_card(
            'BAR (Beta/Alfa)', f'{overall.bar:.2f}',
            provenance=BADGES.CLINICAL, grammar=GRAMMAR_NEUTRAL_STATE, citation=BAR_CITATION,
        ))
    else:
        honesty_cards.append(resolve_metric_card(
            'BAR (Beta/Alfa)', None,
            unavailable_reason='indefinido -- sin ritmo alfa medible (alpha_power ~0)',
        ))
    # χ: mismo motor y mismas entradas reales que el guardado al gemelo; sin `fooof`, χ no se agrega.
    if fit_aperiodic_component is not None and overall.psd_freqs is not None:
        chi_result = fit_aperiodic_component(
            overall.psd_freqs, overall.psd_power,
            clean_window_count=overall.clean_window_count, bandpass_fs=fs,
        )
        if chi_result.available:
            honesty_cards.append(resolve_metric_card(
                'χ (aperiódico)', f'{chi_result.exponent:.2f}',
                classification=classify_chi(chi_result.exponent), grammar=GRAMMAR_NEUTRAL_STATE,
                citation=CHI_CITATION,
            ))
        else:
            honesty_cards.append(resolve_metric_card('χ (aperiódico)', None, unavailable_reason=chi_result.reason))

    tmpdir = tempfile.mkdtemp(prefix='bsp_report_')
    try:
        bp_path = os.path.join(tmpdir, 'eeg_band_power.png')
        try:
            labels = list(overall.band_power.keys())
            values = [float(overall.band_power[k]) for k in labels]
            reporting._save_bar_plot(bp_path, labels, values, title='Potencia de banda EEG')
        except Exception:
            pass
        image_paths = []
        if os.path.exists(bp_path):
            image_paths.append(('Potencia de banda EEG', bp_path))
        # Sin `validation=`: firmado como mudo por el experto (contenedor mixto); los `honesty_cards` hacen el
        # trabajo fino también en el export.
        path = reporting.export_lab_report(
            'EEG Neuro Lab', metrics, notes=notes, findings=findings, image_paths=image_paths,
            honesty_cards=honesty_cards,
        )
    finally:
        try:
            shutil.rmtree(tmpdir)
        except Exception:
            pass
    st.success(f"Informe exportado: {path}")


def guardar(ctx: InstrumentContext, s: EegSeries, overall) -> InstrumentResult:
    """Capa 5A, Sub-fase 1 (2026-08-30): botón explícito, nunca automático. Escribe las 5 potencias de banda reales
    del primer canal (+ χ si pasa su gate) y, por el builder, los cocientes BAR/DAR/TBR con su cita. Procedencia
    `SENSOR_REAL` solo con un equipo real transmitiendo (`live_source.twin_provenance`); lo demás, `SIMULACION` con
    el origen en `source_detail`. Un canal en vivo con avisos de calidad no se guarda (`save_blocker`).

    Fase 0 (2026-11-13, Art. I): el organismo ya no deriva NADA del cerebro (health_score/risk_score con defaults,
    mental_workload = beta_power con otro nombre, stress_perception, attention...: todos retirados). Al UPS llegan
    exactamente las 5 potencias de banda, los cocientes BAR/DAR/TBR (identidades aritméticas con cita) y, si pasa su
    gate, chi.

    T4 (2026-11-18): antes vivía dentro de `page_content.py`. Con `PAGE`, la clave del botón es la de siempre
    (`eeg_lab_save_to_ups`). `saved_snapshot_id` dice qué snapshot se escribió en este rerun (o `None`)."""
    from domain.physiology.state import from_digital_twin_organism, save_state
    from domain.physiology.coupling import VALIDATED_RULES, CouplingScenarioBlockedError, apply_couplings
    from app.engines.digital_twin_organism import DigitalTwinOrganism
    from app.utils.patient_session import get_active_patient_id, get_active_session_factory

    if overall is None or not overall.available:     # como antes: sin análisis válido, la sección no se dibuja
        return InstrumentResult()
    # Validación de simulaciones (2026-12-02): solo un equipo en vivo escribe al gemelo. El registro real es de otra
    # persona; un CSV no dice de quién viene (`CSV_SAVE_BLOCKER`, como en el ECG y el EMG).
    if s.signal_source == REAL_RECORD_SOURCE:
        return InstrumentResult()
    if s.signal_source == CSV_SOURCE:
        from app.instruments.common import CSV_SAVE_BLOCKER

        st.caption(f"No se guarda al gemelo: {CSV_SAVE_BLOCKER}.")
        return InstrumentResult()
    live, fs, data_source = s.live, s.fs, s.data_source
    st.markdown("---")
    st.markdown("#### Guardar estado al gemelo")
    eeg_lab_channel = s.cards[0][0]
    twin_prov, twin_note = eeg_live_source.twin_provenance(live)
    st.caption(
        f"Escribe la potencia de banda real (delta/theta/alpha/beta/gamma) del canal "
        f"**{eeg_lab_channel}** al estado fisiológico unificado (UPS) del paciente activo: el gemelo digital la "
        f"mostrará con su procedencia la próxima vez que lo abras. {twin_note}"
    )
    if not st.button(f"{ctx.deco('💾')}Guardar estado al gemelo", key=ctx.k("eeg_lab_save_to_ups")):
        return InstrumentResult()
    blocker = eeg_live_source.save_blocker(live, eeg_lab_channel)
    # Arco 2A (2026-09-11): `overall` puede llegar `available=False`: el botón no finge guardar y NO llama a
    # `update_from_sensors()` (el gate de `_neurological_state()` deja el dominio neuro vacío).
    if not overall.available:
        st.info(
            f"Sin señal EEG limpia suficiente para guardar al gemelo -- {overall.reason}. "
            "No hay banda de potencia real que persistir."
        )
        return InstrumentResult()
    if blocker:
        st.warning(f"{ctx.deco('⛔')}No se guarda al gemelo: {blocker}")
        return InstrumentResult()
    session_factory = get_active_session_factory()
    patient_id = get_active_patient_id()

    # Arco 2C (2026-09-14): χ aperiódico, aditivo, sobre el MISMO PSD de `overall`; si degrada, la clave
    # `chi_aperiodic` no se agrega y el resto del guardado sigue intacto. `bandpass_fs=fs`: corrige la distorsión del
    # bandpass de `preprocess_eeg()` (sin ella χ queda sesgado ~+0.46, ver `spectral_model.py`).
    chi_result = None
    if fit_aperiodic_component is not None and overall.psd_freqs is not None:
        chi_result = fit_aperiodic_component(
            overall.psd_freqs, overall.psd_power,
            clean_window_count=overall.clean_window_count,
            bandpass_fs=fs,
        )

    eeg_sensors = {
        "delta_power": float(overall.band_power["delta"]),
        "theta_power": float(overall.band_power["theta"]),
        "alpha_power": float(overall.band_power["alpha"]),
        "beta_power": float(overall.band_power["beta"]),
        "gamma_power": float(overall.band_power["gamma"]),
    }
    if chi_result is not None and chi_result.available:
        eeg_sensors["chi_aperiodic"] = float(chi_result.exponent)

    eeg_organism = DigitalTwinOrganism()
    eeg_organism.update_from_sensors({"eeg": eeg_sensors})
    eeg_ups_state = from_digital_twin_organism(
        eeg_organism, patient_id, provenance=twin_prov,
        source_detail=(f"eeg_neuro_lab:canal={eeg_lab_channel}:banda_dominante={overall.dominant_band}"
                       f":fuente={data_source}"),
    )
    with session_factory() as eeg_ups_session:
        eeg_snapshot_id = save_state(eeg_ups_session, eeg_ups_state)

        # Acoplamientos Sub-fase B (2026-09-06): tras persistir se evalúa el catálogo validado
        # (`AROUSAL_TAQUICARDIA_BAR`). `scenario=None`: el EEG es un escritor neuro sin FC correlacionada. Este
        # snapshot no trae FC: hoy es un no-op honesto aquí (la Unidad Cerebro llama al compositor en su cierre).
        try:
            coupled = apply_couplings(
                eeg_ups_session, eeg_snapshot_id, VALIDATED_RULES, scenario=None
            )
        except CouplingScenarioBlockedError:
            coupled = []  # inalcanzable con scenario=None; defensivo
        bar_desc = eeg_ups_state.neurological.get("bar")

    st.success(f"Estado guardado al gemelo -- snapshot: {eeg_snapshot_id}")
    st.caption(f"neurological: {len(eeg_ups_state.neurological.descriptors)} descriptores")
    if bar_desc is not None:
        render_metric_card(
            'BAR (Beta/Alfa)', f'{bar_desc.value:.2f}',
            provenance=BADGES.CLINICAL, grammar=GRAMMAR_NEUTRAL_STATE, citation=BAR_CITATION,
        )
    else:
        render_metric_card(
            'BAR (Beta/Alfa)', None,
            unavailable_reason='indefinido (sin ritmo alfa)',
        )
    if chi_result is not None and chi_result.available:
        render_metric_card(
            'χ (aperiódico)', f'{chi_result.exponent:.2f}',
            classification=_cls(ctx, classify_chi(chi_result.exponent)), grammar=GRAMMAR_NEUTRAL_STATE,
            citation=CHI_CITATION,
        )
    elif chi_result is not None:
        render_metric_card('χ (aperiódico)', None, unavailable_reason=chi_result.reason)
    if coupled:
        ac = coupled[0]
        st.caption(
            f"{ctx.deco('🔗')}Acoplamiento **{ac.rule_id}**: FC medida {ac.base_value:.0f} -> "
            f"FC acoplada **{ac.coupled_value:.0f} lpm** (DERIVADO_ACOPLAMIENTO, "
            f"confianza {ac.confidence:.2f}) -- BAR observado {ac.observed_value:.2f}"
        )
    else:
        st.caption(
            f"{ctx.deco('🔗')}Acoplamiento AROUSAL_TAQUICARDIA_BAR: sin FC medida en este snapshot, "
            "nada que modular (se aplicaría si el paciente tuviera FC medida y un BAR mayor que 1.8 y no mayor que su "
            "techo de 3.0, en un EEG de vigilia)."
        )
    st.caption(
        f"cardiovascular: {len(eeg_ups_state.cardiovascular.descriptors)} descriptores "
        "(vacío esperado -- este laboratorio no envía dato cardíaco) · "
        f"respiratory: {len(eeg_ups_state.respiratory.descriptors)} descriptores "
        "(vacío esperado -- este laboratorio no envía dato respiratorio)"
    )
    return InstrumentResult(saved_snapshot_id=eeg_snapshot_id)
