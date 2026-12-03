import streamlit as st
import numpy as np
try:
    from scipy.signal import butter, filtfilt
except ImportError:
    butter = None
    filtfilt = None
import sys
import os
import io
from typing import Dict
# Rutas ajustadas (Tanda de eliminación de pages_legacy, Movimiento 1, 2026-07-13):
# este archivo vivía en app/pages_legacy/ (2 niveles bajo la raíz del repo) y ahora
# vive en app/supermodules/ecg_12/ (3 niveles) — un nivel más de profundidad, así
# que el cálculo de la raíz del repo necesita un salto más. Nada más cambió.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Validación de simulaciones (2026-12-02, Art. I): el trazado sintético (`twelve_lead_synth`, sin modelo publicado y
# validado) se borró. La página muestra registros reales: 13 de PTB-XL 1.0.3 elegidos por una regla fija
# (`tools/build_ptbxl_references.py`), el PTB s0010_re o un CSV. El análisis sigue siendo `twelve_lead_measure`, que
# mide sobre la señal y compara con criterios citados.
from src.signals.ecg.twelve_lead_measure import POPULATIONS, analyze_twelve_lead
from app.supermodules.ecg_12.report_view import render_twelve_lead_report
from clinical.calculators import QRS_AXIS_CITATION
from app.supermodules.ecg_12.quiz import render_ecg12_quiz
from clinical.ecg_references import (
    DREW_2010, KUSUMOTO_2018, PAGE_2015, RAUTAHARJU_2009, SURAWICZ_2009, VAN_GELDER_2024, WAGNER_2009,
)

# Consolidación Visual Tanda 3 (2026-09-21): `PALETTE`/`BADGES`/
# `render_metric_card` -- fuente única de color y de tarjeta de métrica
# (`app/utils/design_system.py`), reemplaza el `<style>` propio de este
# archivo (retirado más abajo) y los hex sueltos de `.warning-box`/
# `.normal-box` (`#dc2626`/`#059669`, que ni siquiera coincidían con
# `PALETTE.CRITICAL`/`PALETTE.STABLE`).
from app.utils.design_system import BADGES, render_metric_card


def load_ecg_csv_file(uploaded_file) -> Dict[str, np.ndarray]:
    """Load ECG leads from a CSV file and normalize to 12-lead format."""
    raw = uploaded_file.getvalue().decode('utf-8', errors='replace')
    text = io.StringIO(raw)
    lines = raw.strip().splitlines()

    if len(lines) == 0:
        return {}

    header = lines[0].split(',')
    has_header = any(not item.replace('.', '', 1).replace('-', '', 1).isdigit() for item in header)

    try:
        if has_header:
            data = np.genfromtxt(text, delimiter=',', names=True, dtype=float, invalid_raise=False)
        else:
            text.seek(0)
            data = np.genfromtxt(text, delimiter=',', dtype=float)
    except Exception:
        return {}

    lead_names = ['I', 'II', 'III', 'aVR', 'aVL', 'aVF', 'V1', 'V2', 'V3', 'V4', 'V5', 'V6']
    result: Dict[str, np.ndarray] = {}
    time = None

    if hasattr(data, 'dtype') and data.dtype.names is not None:
        names = list(data.dtype.names)
        if 'time' in names:
            time = data['time']
        elif len(names) > 12 and names[0].lower() in ['time', 't', 'timestamp']:
            time = data[names[0]]
        else:
            time = np.arange(len(data[names[0]])) / 500.0

        for lead in lead_names:
            if lead in names:
                result[lead] = np.asarray(data[lead], dtype=float)

        if len(result) == 0 and data.ndim == 1:
            result['II'] = np.asarray(data, dtype=float)
    elif isinstance(data, np.ndarray):
        if data.ndim == 1:
            result['II'] = data
            time = np.arange(len(data)) / 500.0
        elif data.ndim == 2:
            if data.shape[1] >= 13:
                time = data[:, 0]
                values = data[:, 1:13]
            elif data.shape[1] >= 12:
                time = np.arange(data.shape[0]) / 500.0
                values = data[:, :12]
            else:
                values = data
                time = np.arange(data.shape[0]) / 500.0

            for i, lead in enumerate(lead_names[: values.shape[1]]):
                result[lead] = values[:, i]

    if time is None:
        time = np.arange(len(next(iter(result.values())))) / 500.0 if len(result) else np.array([])

    result['time'] = time
    return result


ECG12_FS = 500.0                          # PTB-XL y el PTB s0010_re (remuestreado) van a 500 muestras/s [K2007]
PTB_SOURCE = "Infarto agudo inferolateral (PTB s0010_re, PhysioNet)"
CSV_SOURCE = "Cargar ECG desde archivo CSV"
PTB_LEADS = {"I": "I", "II": "II", "III": "III", "AVR": "aVR", "AVL": "aVL", "AVF": "aVF",
             "V1": "V1", "V2": "V2", "V3": "V3", "V4": "V4", "V5": "V5", "V6": "V6"}

# Las declaraciones SCP de PTB-XL que nombran los 13 registros, en español (traducción de la descripción de
# `scp_statements.csv`; el código va siempre al lado para que se pueda buscar).
STATEMENT_ES = {
    "NORM": "ECG normal", "SR": "ritmo sinusal", "STACH": "taquicardia sinusal", "SBRAD": "bradicardia sinusal",
    "IMI": "infarto inferior", "ASMI": "infarto anteroseptal", "ALMI": "infarto anterolateral",
    "CRBBB": "bloqueo completo de rama derecha", "CLBBB": "bloqueo completo de rama izquierda",
    "LVH": "hipertrofia ventricular izquierda", "AFIB": "fibrilación auricular", "AFLT": "flutter auricular",
    "WPW": "síndrome de Wolff-Parkinson-White", "LNGQT": "intervalo QT largo", "INVT": "ondas T invertidas",
}
PTBXL_ORDER = ("normal", "tachycardia", "bradycardia", "inferior_mi", "anterior_mi", "anterolateral_mi", "rbbb",
               "lbbb", "lvh", "af", "flutter", "wpw", "long_qt")
MI_KEYS = ("inferior_mi", "anterior_mi", "anterolateral_mi")


def _ptb_provenance() -> str:
    try:
        from src.signals.reference_recordings import load, source_line

        rec = load("ptb_s0010")
        return f"{source_line('ptb_s0010')}. {rec.meta['detail']} Primeros 10 s. {rec.citation}"
    except Exception:
        return "Registro real PTB s0010_re (PhysioNet): no disponible en este entorno."


PTB_PROVENANCE = _ptb_provenance()


@st.cache_data
def _ptbxl():
    from src.signals.reference_recordings import ptbxl_12lead

    return ptbxl_12lead()


def ptbxl_label(key: str, info: dict) -> str:
    """El nombre del registro: la declaración de PTB-XL que lo eligió, en español, con su código y su ecg_id.

    Los infartos no dicen la cara (cierre del pulido, 2026-11-16: se nombran sin la interpretación, que va en la
    «Corrección del caso»): «Infarto agudo, caso N · PTB-XL id»."""
    if key in MI_KEYS:
        return f"Infarto agudo, caso {MI_KEYS.index(key) + 1} · PTB-XL {info['ecg_id']}"
    name = STATEMENT_ES.get(info["code"], info["code"])
    return f"{name[0].upper()}{name[1:]} · PTB-XL {info['ecg_id']} ({info['code']})"


def ptbxl_statements(key: str) -> str:
    """Las declaraciones de los cardiólogos de PTB-XL del registro, en español y con su código."""
    info = _ptbxl()["records"][key]
    return ", ".join(f"{STATEMENT_ES.get(c, d_)} ({c})" for c, d_ in info["statements"].items())


def ptbxl_options() -> Dict[str, str]:
    """{etiqueta en pantalla: clave del registro}; vacío si el archivo no está."""
    try:
        records = _ptbxl()["records"]
    except Exception:
        return {}
    return {ptbxl_label(k, records[k]): k for k in PTBXL_ORDER if k in records}


def ptbxl_provenance(key: str) -> str:
    d = _ptbxl()
    info = d["records"][key]
    statements = ("van en la «Corrección del caso», abajo, para que la cara la deduzcas tú" if key in MI_KEYS
                  else ptbxl_statements(key))
    sexo = {0: "hombre", 1: "mujer"}.get(info["sex"], "sin dato")
    # PTB-XL anota las edades de más de 89 años como 300 (HIPAA; página de PTB-XL 1.0.3 en PhysioNet).
    edad = "más de 89 años" if info["age"] >= 300 else f"{info['age']:.0f} años"
    return (f"Registro real: {d['title']}, ecg_id {info['ecg_id']} (licencia {d['license']}). Declaraciones de los "
            f"cardiólogos de PTB-XL: {statements}. {sexo}, {edad}. 10 s a 500 muestras/s. Se eligió "
            f"con una regla fija entre {info['n_candidates']} registros sin ruido anotado (ver "
            f"tools/build_ptbxl_references.py). {d['citation']}")


def load_ptbxl_record(key: str) -> Dict[str, np.ndarray]:
    rec = _ptbxl()["records"][key]
    data = dict(rec["leads"])
    data["time"] = np.arange(len(data["II"])) / ECG12_FS
    return data


def load_ptb_reference() -> Dict[str, np.ndarray]:
    """Los primeros 10 s de las 12 derivaciones del registro real PTB s0010_re (mV, 500 Hz). Vacío si no está."""
    try:
        from src.signals.reference_recordings import ptb_s0010

        rec = ptb_s0010()
    except Exception:
        st.warning("No se encontró el registro PTB s0010_re en data/reference_signals/.")
        return {}
    n = int(10 * rec["fs"])
    data = {name: rec["leads"][raw][:n] for raw, name in PTB_LEADS.items()}
    data["time"] = np.arange(n) / rec["fs"]
    return data


def bandpass_filter_signal(signal: np.ndarray, fs: float, lowcut: float = 0.5, highcut: float = 40.0, order: int = 2) -> np.ndarray:
    if len(signal) < 10 or butter is None or filtfilt is None:
        return signal
    nyq = 0.5 * fs
    b, a = butter(order, [lowcut / nyq, highcut / nyq], btype='band')
    try:
        return filtfilt(b, a, signal)
    except Exception:
        return signal


# `st.set_page_config()` y `render_sidebar_navigation()` retirados
# (2026-08-20, Capa 2 Fase 2.1, cierre): vestigios de la arquitectura
# Streamlit multipágina anterior. Este archivo solo corre anidado bajo
# `app/main.py` (vía `runpy.run_path()` desde `ecg_12/pages.py`), que ya
# configuró la página una sola vez al inicio -- una segunda llamada aquí
# era redundante. Confirmado por grep/inventario de scripts de lanzamiento
# (`RUN_BIOCORE.bat`/`run_local.ps1`) que nada ejecuta este archivo standalone.
# Ver CHANGELOG.md.

# Consolidación Visual Tanda 3 (2026-09-21): `<style>` propio retirado --
# `inject_global_theme()` (`app/main.py`) ya cubre fondo/texto globales con
# los mismos tokens (`PALETTE.BACKGROUND`/`PALETTE.ACCENT_ON_DARK`);
# `.metric-card` no se usaba en ningún `<div>` de este archivo (CSS
# muerto), y `.warning-box`/`.normal-box` usaban hex propios
# (`#dc2626`/`#059669`) que ni siquiera coincidían con
# `PALETTE.CRITICAL`/`PALETTE.STABLE` -- las dos únicas aplicaciones reales
# de esas clases (el banner de diagnóstico principal, más abajo) ahora
# construyen su color inline desde `PALETTE` directamente. Ver CHANGELOG.md.
st.caption(
    "Elige un registro real de 12 derivaciones: el análisis automático (eje QRS, ST, bloqueos, arritmias) mide sobre "
    "la señal y compara con criterios citados. Cada registro lleva lo que anotaron los cardiólogos de PTB-XL."
)

# Cierre del pulido (2026-11-16, Art. I): la introducción decía «una elevación del ST en V1-V4 apunta a la arteria
# descendente anterior (cara anterior); solo en II, III y aVF, a la coronaria derecha o a la circunfleja (cara inferior)»,
# es decir, rotulaba derivaciones por pared, lo que la AHA/ACCF/HRS desaconseja [W2009]. Ahora son, tal cual, las ideas
# firmadas de los temas 4 y 5 de docs/contenido/teoria_citada.md; la tabla de isquemia está en la columna de la derecha.
from app.supermodules.learn_theory import SIGNED_ISCHEMIA, SIGNED_TWELVE_LEADS
from app.utils import navigation as nav
from app.utils.design_system import render_theory_topic

st.markdown("##### 🎓 ¿Qué es un ECG de 12 derivaciones?")
st.markdown(SIGNED_TWELVE_LEADS.idea)
st.markdown(SIGNED_ISCHEMIA.idea)
nav.link("teoria", "Teoría del ECG en la Biblioteca: de dónde salen las 12 derivaciones y la tabla de isquemia", icon="📖")

# Two column layout
col1, col2 = st.columns([2, 1])

with col1:
    options = ptbxl_options()
    labels = list(options) + [PTB_SOURCE, CSV_SOURCE]
    choice = st.selectbox("🩺 Registro real de 12 derivaciones", labels, key="ecglab_12_record")

    # Pulido profesional (2026-11-16): el filtro es un Butterworth de orden 2, 0.5–40 Hz, de fase cero (filtfilt).
    # Con un corte superior < 150 Hz es de monitoreo, no diagnóstico [K2007]: así se rotula aquí y en el papel.
    apply_filter = st.checkbox(
        "Aplicar el filtro de monitoreo (0.5–40 Hz)",
        value=True,
        help="Pasa-banda de 0.5 a 40 Hz para limpiar el trazo. Es de monitoreo, no diagnóstico: un corte superior "
             "de 40 Hz invalida las mediciones de amplitud que se usan para clasificar diagnósticos [K2007].",
    )
    uploaded_ecg = None
    if choice == CSV_SOURCE:
        uploaded_ecg = st.file_uploader(
            "Cargar archivo ECG (.csv con 12 derivaciones o una sola señal)",
            type=['csv'],
            help="Se analiza lo que trae el archivo; no se completa ninguna derivación que falte.",
        )
    st.caption("**Derivaciones:** I, II, III (estándar) · aVR, aVL, aVF (aumentadas) · "
               "V1-V6 (precordiales, septal → lateral)")

ecg_data = {}
record_key = options.get(choice)
if record_key is not None:
    ecg_data = load_ptbxl_record(record_key)
elif choice == PTB_SOURCE:
    ecg_data = load_ptb_reference()
elif uploaded_ecg is not None:
    # 2026-11-14 (Art. I): un archivo con solo II no se «completa» copiando II a las otras 11 derivaciones.
    ecg_data = load_ecg_csv_file(uploaded_ecg)
    if len(ecg_data) > 0 and 'time' not in ecg_data:
        first_lead = next((lead for lead in ['I', 'II', 'III', 'V1'] if lead in ecg_data), None)
        ecg_data['time'] = np.arange(len(ecg_data[first_lead]) if first_lead else 0) / ECG12_FS
if ecg_data:
    st.session_state.ecg_data = ecg_data
    st.session_state.ecg12_record = record_key
    st.session_state.signal_source = choice
else:
    st.session_state.pop("ecg_data", None)
    with col1:
        st.info("Carga un archivo CSV para analizarlo.")

# Display ECG if generated
if "ecg_data" in st.session_state:
    ecg_data = st.session_state.ecg_data
    time = ecg_data['time']

    # Pulido profesional (2026-11-16): el papel ECG único (`app/utils/ecg_paper.py`): formato de 4 columnas (I, II, III ·
    # aVR, aVL, aVF · V1–V3 · V4–V6) con la tira de ritmo de 10 s de II debajo [K2007], 25 mm/s · 10 mm/mV con
    # proporción fija y pulso de calibración de 1 mV al inicio de cada fila [MCM]. Antes: `clinical.ecg12`, sin
    # proporción fija y con el pulso solo en la tira de ritmo.
    from app.utils import ecg_paper

    leads = [lead for column in ecg_paper.TWELVE_LEAD_COLUMNS for lead in column]
    absent = [lead for lead in leads if lead not in ecg_data]
    signals = {lead: ecg_data[lead] for lead in leads if lead in ecg_data}
    filtered = 'apply_filter' in locals() and apply_filter
    if filtered:
        signals = {lead: bandpass_filter_signal(signal, ECG12_FS) for lead, signal in signals.items()}
    if st.session_state.get("ecg12_record"):
        st.caption(ptbxl_provenance(st.session_state.ecg12_record))
    elif st.session_state.get("signal_source") == PTB_SOURCE:
        st.caption(PTB_PROVENANCE)
    else:
        st.caption("Archivo CSV cargado: no se sabe de quién es ni con qué equipo se registró.")
    if absent:
        st.caption("No vienen en el registro (no se dibujan; no son datos): " + ", ".join(absent) + ".")
    ecg_paper.render(ecg_paper.twelve_lead_figure(
        signals, ECG12_FS, missing=absent,
        filter_label=ecg_paper.MONITOR_FILTER_LABEL if filtered else ecg_paper.NO_FILTER_LABEL,
    ), key="ecglab_12_paper")

    # Analysis section
    st.markdown("---")
    st.markdown("## 📋 Interpretación Clínica Automática")

    if 'signal_source' in st.session_state:
        st.markdown(f"*Origen de la señal: {st.session_state.signal_source}*")

    population_labels = {"Mostrar para quién se cumple": None}
    population_labels.update({label.capitalize(): key for key, label in POPULATIONS.items()})
    population_choice = st.radio(
        "Umbrales que dependen del sexo y la edad (ST en V2-V3 y QTc):", list(population_labels),
        horizontal=True, key="ecglab_12_population",
    )
    report = analyze_twelve_lead(ecg_data, population=population_labels[population_choice])
    render_twelve_lead_report(report)

    # Teoría citada 2 (2026-11-17): la interpretación vive en la corrección, con la tabla firmada del tema 5 y su
    # advertencia. Desde el 2026-12-02 el registro es real: la corrección dice lo que MIDIÓ el analizador (ST en el
    # punto J ≥ 1 mm, la referencia del tema 5) y lo que anotaron los cardiólogos de PTB-XL.
    if st.session_state.get("ecg12_record") in MI_KEYS and report.st_j_mv:
        with st.expander("Corrección del caso: qué sugiere el trazado y arteria probable (tema 5)"):
            _up = [ld for ld, v in report.st_j_mv.items() if v >= 0.1]
            _down = [ld for ld, v in report.st_j_mv.items() if v <= -0.05]
            st.markdown(f"El analizador midió elevación del ST ≥ 1 mm en: **{', '.join(_up) or 'ninguna'}**"
                        + (f"; descenso en: {', '.join(_down)}." if _down else "."))
            st.markdown("Lectura de los cardiólogos de PTB-XL (en el estadio I de su anotación): "
                        f"**{ptbxl_statements(st.session_state.ecg12_record)}**.")
            render_theory_topic(SIGNED_ISCHEMIA, inside_expander=True)

    st.markdown("---")

    # Educational quiz
    st.markdown("## 🎓 Desafío Educativo")

    # Integración 2026-11-16: el desafío vive en `ecg_12/quiz.py` (tanda 1 de la fase 1, para que Practicar lo
    # monte solo) con el banco con fuentes de `educational/quiz_bank.py` (2026-11-14).
    render_ecg12_quiz()

with col2:
    st.markdown("## 📊 Métricas")

    if "ecg_data" in st.session_state:
        analysis = st.session_state.ecg_data

        # Tanda de heurísticas (2026-11-19): decía «Calidad de señal» y «SNR», pero max(|señal|)/std(señal) no es una
        # relación señal-ruido ni un juicio de calidad: es el pico entre la desviación estándar. Se queda la medida con
        # su nombre.
        st.markdown("### 📡 Pico entre desviación estándar")
        st.caption("El pico absoluto de cada derivación dividido entre su desviación estándar. No es una relación "
                   "señal-ruido ni un juicio de calidad.")
        for lead in ['I', 'II', 'V1', 'V4']:
            signal = analysis.get(lead, np.zeros(1))
            ratio = np.max(np.abs(signal)) / (np.std(signal) + 1e-6)
            render_metric_card(
                f"{lead}: pico / desviación estándar", f"{ratio:.1f}",
                provenance=BADGES.MEASURED,
            )

    st.markdown("---")

    st.markdown("### 📚 Información Clínica")

    # 2026-11-14 (Art. I): antes «QT: <440 ms (♂) <460 ms (♀)» (no decía QTc y el corte de hombres no
    # era el de la AHA/ACCF/HRS 2009) y «QRS: 60-120 ms» (de 110 a 119 ms ya es bloqueo incompleto o
    # trastorno inespecífico). Cada valor lleva ahora su fuente.
    st.info("""
    **Referencia del adulto:**
    - FC: 60-100 lpm (convención docente; la guía ACC/AHA/HRS 2018 define la bradicardia sinusal como < 50 lpm)
    - PR: 120-200 ms (< 120 ms es criterio de preexcitación; > 200 ms, bloqueo AV de primer grado)
    - QRS: hasta 110 ms (110-119 ms: bloqueo incompleto o trastorno inespecífico; ≥ 120 ms: bloqueo de rama completo)
    - QTc prolongado: ≥ 450 ms (♂), ≥ 460 ms (♀); QT corto: ≤ 390 ms
    - Eje: -30° a +90°
    """)
    st.caption(f"Fuentes: {KUSUMOTO_2018}; {SURAWICZ_2009}; {RAUTAHARJU_2009}; {QRS_AXIS_CITATION}")

    st.markdown("---")

    # Cierre del pulido (2026-11-16, Art. I): la lista «Territorios Vasculares» («DA, cara anterior», «II, III y aVF
    # solos (cara inferior)»...) rotulaba grupos de derivaciones por pared. La sustituye el tema 5 firmado: grupo de
    # derivaciones → qué sugiere → arteria probable y advertencias, con la advertencia de la AHA/ACCF/HRS [W2009].
    render_theory_topic(SIGNED_ISCHEMIA)

    st.markdown("---")

    st.markdown("### 💓 Patrones Avanzados")
    # 2026-11-14 (Art. I): antes listas sin fuente («FC 100-160 típico», «ST depression secundaria», «U waves
    # visibles»...). Queda lo que dicen las fuentes, citadas.
    with st.expander("Arritmias supraventriculares"):
        st.markdown(
            "**Fibrilación auricular:** sin ondas P discernibles y regulares, con activación ventricular "
            "irregular (sin patrón en los RR). Un ECG de 12 derivaciones dura 10 s; con dispositivos de una o "
            "varias derivaciones, el consenso ha sido pedir 30 s o más.\n\n"
            "**Flutter auricular típico:** ondas F «en sierra», predominantemente negativas en II, III y aVF; "
            "frecuencia auricular típica de 300 lpm (ciclo de 200 ms), que puede ser menor con fármacos o "
            "cicatrices. Con conducción 2:1 la frecuencia ventricular queda en la mitad."
        )
        st.caption(f"Fuentes: {VAN_GELDER_2024} (secciones 3.1 y 3.2); {PAGE_2015} (tabla 3)")

    with st.expander("Síndromes especiales"):
        st.markdown(
            "**Preexcitación ventricular (patrón de Wolff-Parkinson-White):** PR < 120 ms en ritmo sinusal, "
            "empastamiento inicial del QRS (onda delta) y QRS > 120 ms.\n\n"
            "**QT largo:** QTc prolongado si es ≥ 450 ms en hombres o ≥ 460 ms en mujeres; con QTc ≥ 500 ms el "
            "riesgo de torsade de pointes es 2 a 3 veces mayor, sin un umbral a partir del cual ocurra con certeza."
        )
        st.caption(f"Fuentes: {SURAWICZ_2009}; {RAUTAHARJU_2009}; {DREW_2010}")

    st.markdown("---")

    st.markdown("### 🎓 Desafíos de Aprendizaje")
    st.write("""
    1. Identifica todas las ondas (P, Q, R, S, T)
    2. Mide intervalos (PR, QRS, QT)
    3. Con la tabla de isquemia, di qué sugieren los cambios del ST de cada grupo de derivaciones
    4. Reconoce patrones de bloqueo
    5. Detecta arritmias
    6. Genera diagnóstico diferencial
    """)

st.markdown("---")
st.markdown("*Sistema de Educación Electrocardiográfica Profesional | Laboratorio educativo de ECG de 12 derivaciones*")
