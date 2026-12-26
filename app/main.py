"""BIOCORE AI — Complete Integrated Biomedical Intelligence Operating System.

Full integration of all modules with complete features, hardware support, and universal hands-free.
"""

import io
import os
import sys

# Ensure stdout/stderr can print emoji/Unicode on non-UTF8 consoles (e.g. Windows
# cp1252) — several fallback branches below log with emoji via print().
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

import time
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, List, Tuple, Any

import numpy as np
import streamlit as st
from scipy.signal import welch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.utils.env_loader import load_dotenv_file
load_dotenv_file(Path(ROOT_DIR) / ".env")

from app.utils import legal
from app.utils import version as app_version
from app.utils import navigation as nav
from app.utils import i18n
from app.utils.ai_session import render_settings_page, render_sidebar_status
from domain.physiology.narrator.privacy import DataOrigin

from app.supermodules import (
    safe_import_plotly,
    safe_import_ecg_modules,
    safe_import_src_modules,
    plot_signal_matplotlib,
    display_warning_message,
    display_error_message,
    display_info_message,
)
from app.engines import DigitalTwinOrganism
from src.signals.ecg.dynamic_ecg_generator import DynamicECGGenerator
from app.supermodules import rsa_panel
from app.instruments.common import CSV_SAVE_BLOCKER, render_findings_narrator, render_metric_explained  # T2: instrumentos
# T2 (2026-11-18): el trazo del ECG (fuente, papel, FC, compuerta de guardado) vive en `app/instruments/ecg_trazo.py`;
# estos nombres se siguen exponiendo aquí para quien los importa de `app.main`.
from app.instruments.ecg_trazo import (  # noqa: F401
    ECG_CSV_SOURCE_LABEL, ECG_DEMO_FS, ECG_PATIENT_SOURCE, ECG_PATIENT_SOURCE_LABEL, ECG_SOURCE_KEY, _ecg_data_origin,
    _measure_ecg_heart_rate_tkeo,
)
from app.utils.design_system import (
    render_module_header, render_section_header, render_error_state, render_empty_state, BADGES,
    inject_global_theme, resolve_metric_card, render_metric_card, render_no_data,
)
from app.shell import spaces
from app.shell import context_bar
from app.shell import menu as shell_menu
from app.shell.palette import render_palette_trigger
from clinical.calculators import news2_reading_note
from app.utils.patient_session import (
    get_active_patient_display_name,
    get_active_patient_id,
    get_active_session_factory,
    rename_active_patient,
)
# Fusión de persistencia, Paso 2 (2026-07-15): app.clinical_db se retiró del
# flujo vivo -- Patient Pipeline ahora persiste en el UPS real. El archivo
# clinical_states.db se conserva sin borrar (ver CHANGELOG.md).
from domain.physiology.state import (
    ImpressionCategory,
    EventSeverity,
    Provenance,
    create_clinical_impression,
    from_digital_twin_organism,
    get_clinical_impressions_for_patient,
    get_clinical_impressions_for_snapshot,
    get_latest_snapshot_id,
    get_latest_state,
    save_state,
)


try:
    from app.reporting import export_lab_report
    import app.reporting as reporting
except Exception as e:
    print(f"⚠️ Reporting module import failed: {e}")
    def export_lab_report(*args, **kwargs):
        return None
    reporting = None

# Fase 1.3: app/biomedical_tutor.py (diccionario de keywords) y
# app/ai_copilot.py (JARVIS, nunca conectado a la UI) fueron eliminados y
# refundidos en domain/physiology/narrator/. Consolidación, Tanda 3
# (2026-07-13): el AI Hub que exponía esa misma función por una segunda
# puerta (render_jarvis_copilot_page(), sin lógica propia) también se
# eliminó — el narrador vive en un único lugar: el panel "Narrador clínico"
# dentro de Digital Twin OS (app/supermodules/twin_shell/pages.py).

# 2026-07-03: Hands-Off Mode, control por gestos (cámara), comandos de voz y
# "atajos de teclado" (nunca tuvieron implementación real, solo el label en
# el sidebar) fueron eliminados a pedido del usuario — ver CHANGELOG.md.
# app/hands_off_mode.py y gesture_controller.py se borraron del repo.

# NOTA (2026-07-03): la vieja render_eeg_page() inline importaba
# 'biomedical.eeg' (módulo que no existe en el repo) para generar EEG
# demo/CSV. Se eliminó junto con esa función — el Hub ahora delega a
# app/supermodules/eeg_neuro_lab/pages.py, que importa correctamente de
# src/signals/eeg y sí incluye visualización real de bandas de potencia.

# NOTA (2026-07-03): antes se intentaba `importlib.import_module('biomedical.emg')`
# para EMGStreamer/preprocess_emg/etc. — ese módulo nunca existió en el repo (el
# try siempre fallaba), así que 'Live Hardware' en render_emg_page() siempre caía
# en modo demo silenciosamente, sin avisar. El hardware real que sí existe y que
# usa app/pages_legacy/9_🦾_EMG_Muscle_Lab.py es hardware.emg_stream.EMGStreamer +
# hardware.sensor_manager.SensorManager.
#
# Capa 5A dominio muscular, Tanda 1 (lado señal, 2026-09-09): el análisis EMG
# (activación + frecuencia mediana + índice de fatiga) vive ahora en un
# `EmgAnalyzer` limpio en `src/signals/emg/`, misma forma que `EegAnalyzer`.
# Antes había 3 funciones sueltas aquí, y un `preprocess_emg` stub NO-OP
# (`filtered = signal`) que ECLIPSABA el bandpass real de
# `src/signals/emg/preprocessing.py` — la activación y la MDF se calculaban
# sobre señal cruda. Stub muerto; el analizador filtra internamente.
# 2026-11-14 (Art. I): la rama «Live Hardware» y sus imports (SensorManager, EMGStreamer) se retiraron: sin datos
# caía en silencio a la señal demo y el lector no tenía firmware en el repo. El EMG en vivo vive ahora en
# app/supermodules/biosensors/emg.py (placa ESP32 + MyoWare 2.0, protocolo BIO, SENSOR_REAL solo transmitiendo).
from src.signals.emg import EmgAnalyzer

# Safe Plotly import
PLOTLY_GO, _, PLOTLY_OK = safe_import_plotly()

# Configure page
st.set_page_config(
    # Fase 1 (idioma, 2026-08-30): título de la pestaña del navegador --
    # única cadena de este bloque que no es una clave reservada de Streamlit.
    page_title=i18n.t("Biocore · Laboratorio digital de fisiología"),   # manual de marca v1.1, p. 7: sin «AI» en público
    page_icon=os.path.join(ROOT_DIR, "app", "static", "marca", "logos", "favicon-48.png"),
    layout="wide",
    # 2026-11-17: «auto» = abierto en pantallas anchas y cerrado en el celular. Con «expanded», el menú se abría encima
    # del contenido en el teléfono y tapaba el aviso de entrada hasta cerrarlo.
    initial_sidebar_state="auto",
    menu_items={
        # "Get Help"/"Report a bug"/"About" son claves reservadas de la API de
        # Streamlit (st.set_page_config) -- Streamlit solo reconoce estos 3
        # nombres exactos para el menú hamburguesa, no son texto de UI nuestro.
        # Traducir la clave rompería el menú (Streamlit lo ignoraría). El
        # VALOR de "About" sí es nuestro y se traduce.
        "Get Help": "https://github.com",
        "Report a bug": "https://github.com/issues",
        "About": "Biocore · Laboratorio digital de fisiología. Cada dato declara su procedencia.",
    },
)

# Navegación por intención (fase 1 de la propuesta, tanda 1, 2026-11-15): los 4 hubs y sus 12 entradas (`HUBS`)
# se reemplazaron por las secciones Inicio, Aprender, Practicar, Explorar y Ajustes de `st.navigation` (ver
# `_page_specs()` junto a `main()`). Las 12 entradas anteriores -> su página nueva (url_path); la prueba de
# alcanzabilidad (`tests/test_fase1_t1_navegacion.py`) recorre todas. Historia del menú anterior: CHANGELOG.md.
LEGACY_ENTRIES = {
    "🧬 Digital Twin OS": ("gemelo",),
    "🏫 Academia Clinica": ("teoria", "quiz", "caso-ciego"),
    "🫀 ECG Lab": ("ecg",),
    "🔗 Multisensor Fusion Lab": ("multisensor",),
    "💨 Respiratory Lab": ("respiratorio",),
    "🧠 EEG Neuro Lab": ("eeg",),
    "🦾 EMG Muscle Lab": ("emg",),
    "📈 HRV Analysis": ("hrv",),
    "🧬 Biomarkers Lab": ("biomarcadores",),
    "🧮 Calculadoras Clínicas": ("calculadoras",),
    "👥 Patient Pipeline": ("pacientes",),
    "🧊 Crea tu modelo 3D": ("modelo-3d",),
}


# `inject_biocore_css()` (degradado cian, clases `.biocore-card`/
# `.biocore-panel`/`.status-pill`/`.pulse-dot` sin ningún consumidor en
# todo el repo) retirado -- Consolidación Visual Tanda 1 (2026-09-20, ver
# CHANGELOG.md). Reemplazado por `inject_global_theme()`
# (`app/utils/design_system.py`), que construye el mismo tipo de fondo
# desde `PALETTE` en vez de valores hex propios que ganaban visualmente
# sobre `.streamlit/config.toml`.

def init_state() -> None:
    if 'report_requested' not in st.session_state:
        st.session_state.report_requested = False
    # 'learning_progress' (Cardio-Fisiología 58%, Neurofisiología 42%, etc.) se quitó
    # 2026-07-14 -- eran números fijos idénticos para cualquier usuario/sesión, sin
    # avance real detrás; el botón "Avanzar en aprendizaje" solo les sumaba 5 por
    # clic (Art. I de la Constitución). Ver CHANGELOG.md ("Capa de teoría").
    # 'mission_goal' se quitó en Fase 4 (2026-08-30) junto con render_guides_page()
    # -- su único lector era esa misma página (confirmado por grep); el botón
    # "Abrir onboarding rápido" no activaba ningún flujo real, solo reescribía
    # esta variable para volver a mostrarla en el mismo lugar.

# Fusión de persistencia, Paso 2 (2026-07-15): la inicialización de
# app.clinical_db (tabla patient_states) se quitó -- nada en el flujo vivo
# la usa ya (ver render_patient_pipeline_page()). El archivo
# clinical_states.db se conserva sin borrar, solo deja de inicializarse.


def _emg_data_origin(source: str, live) -> 'DataOrigin':
    """De dónde vienen los datos del EMG Muscle Lab, para el narrador (`privacy.py`). La señal demo se borró el
    2026-12-02."""
    if live is None:                                  # CSV, o la fuente en vivo sin señal
        return DataOrigin.DESCONOCIDO
    return DataOrigin.PERSONA if live.provenance == 'SENSOR_REAL' else DataOrigin.SIMULADO


# Pulido profesional (2026-11-16): `render_view_selector()` («Capa de Exploración Cognitiva») se retiró: cada
# laboratorio es una sola página con sus secciones plegadas (`LAB_SECTION_*`). Tabla de vistas antiguas → nuevas en
# CHANGELOG.md; `tests/test_pulido_profesional.py` comprueba que ninguna función se perdió.

def render_twin_shell_page() -> None:
    get_active_patient_id()          # el gemelo SIEMPRE tiene paciente (su `init_session` lo crea): que el banner ya lo vea
    from app.supermodules.twin_shell.pages import run as run_twin_shell
    run_twin_shell()


def render_model3d_page() -> None:
    from app.supermodules.model3d.pages import run as run_model3d
    run_model3d()


def render_calculators_page() -> None:
    from app.supermodules.calculators.pages import run as run_calculators
    run_calculators()


def render_academia_page() -> None:
    from app.supermodules.academia.pages import run as run_academia
    run_academia()


def render_ecg_12_page() -> None:
    """Fase de auditoría (2026-07-03): `render_ecg_12_page` se llamaba desde
    el enrutador de abajo pero nunca existía — NameError en vivo. El
    supermódulo real (app/supermodules/ecg_12/pages.py -> pages_legacy/
    6_📋_ECG-12-Derivaciones.py) siempre estuvo completo, solo desconectado.

    Fusión ECG Monitor + ECG-12 (2026-07-14): ya no es una entrada de menú
    propia — el enrutador la reemplazó por `render_ecg_lab_page()`, que la
    llama desde la pestaña "12 Derivaciones". La función en sí no se tocó."""
    from app.supermodules.ecg_12.pages import run as run_ecg_12
    run_ecg_12()


# Consolidación Visual Tanda 1/2/Final (2026-09-20/21/22): un solo texto
# por nivel de validación, reusado por `render_module_header()` (el
# encabezado dentro de la app) Y por `export_lab_report(validation_detail=
# ...)` (el export que sale de ella) -- misma fuente, dos superficies,
# ninguna reimplementa la frase. Tanda Final: las 6 constantes de abajo
# son transcripción VERBATIM de la firma del experto (Luis) -- no se
# parafrasean, no se resumen. Reemplazan el texto provisional de Tanda 1
# (ECG/Multisensor) que describía el nivel en términos propios de esta
# app, no en el lenguaje formal que el experto firmó.
# Pulido profesional (2026-11-16, Art. I): la firma decía «Detección QRS validada en 6 rondas contra MIT-BIH
# Arrhythmia Database (Sensibilidad >99%). Filtros estándar AHA.». Dos afirmaciones no se sostenían:
# - «Sensibilidad >99%»: el informe del repositorio (docs/validation/ecg_hr_detector_bank/round6_robustez/
#   cohort_results.json, 25 registros) da 0.941 ponderada por latidos y solo 14 de 25 registros llegan a 0.99. Se retira
#   la cifra; queda el enlace al informe.
# - «Filtros estándar AHA»: lo implementado es un pasa-banda de 0.5–40 Hz (12 Derivaciones y la placa en vivo) o ningún
#   filtro (demo, casos, MIT-BIH, PTB-XL, CSV). Con un corte superior < 150 Hz es un filtro de MONITOREO [K2007].
_ECG_VALIDATION_DETAIL = (
    "Detección QRS (detector TKEO) revisada en 6 rondas contra registros de la MIT-BIH Arrhythmia Database "
    "(informe: docs/validation/ecg_hr_detector_bank/). Filtro de monitoreo de 0.5–40 Hz, no diagnóstico [K2007]."
)

# Las cuatro secciones plegadas de cada laboratorio (pulido profesional, Parte C: sin selector de vistas).
from app.utils.design_system import (  # noqa: E402
    CONTENT_KEY, CURRENT_PAGE_KEY, LAB_SECTION_AI, LAB_SECTION_HOW, LAB_SECTION_SIMULATE, LAB_SECTION_THEORY,
    SYSTEM_OF_PAGE,
)

# NOTA: Respiratory Lab NO tiene constante de validación (Tanda 1, 2026-11-05):
# su insignia se retiró y NO se reactivó tras la reparación del detector (fase 3, 2026-11-07);
# ver `RESPIRATORY_STATUS_NOTICE` en `app/supermodules/respiratory_lab/pages.py`.
# Residuos del PR #8 (2026-11-17): la firma atribuía las métricas a la Task Force ESC/NASPE ([TF1996]), a la que no se
# le atribuye ninguna afirmación (no se leyó su texto completo); las definiciones vienen de [SG2017] (B2/B3).
_HRV_VALIDATION_DETAIL = (
    "Métricas del dominio del tiempo (SDNN, RMSSD) y bandas de frecuencia definidas según [SG2017]."
)
MULTISENSOR_NOTE = ("El pulso por luz y la temperatura de la placa de sensores en vivo, con sus tutoriales, y varias "
                   "placas a la vez en la misma línea de tiempo («Sincronizados»). Los canales generados que había "
                   "aquí se retiraron el 2026-11-19: su FC y su SpO₂ no tenían fuente.")
MULTISENSOR_VIEWS = ("Sensores en vivo", "Sincronizados")
_EMG_VALIDATION_DETAIL = (
    "RMS y frecuencia mediana: los índices que recomienda [DL1997] (temas A5 y A7). La «activación» es un cociente de "
    "la forma de la señal, no %MVC. El índice de fatiga no se muestra: no tiene fuente."
)
# Tanda de heurísticas (2026-11-19): la frecuencia mediana pasa de «Heurística» a su tema firmado A7.
MEDIAN_FREQUENCY_CITATION = "Frecuencia mediana: el índice preferido para seguir la fatiga [DL1997] (tema A7)"


def render_ecg_lab_page() -> None:
    """Fusión ECG Monitor + ECG-12 (2026-07-14) — "ECG Lab": una sola entrada
    de menú con dos pestañas, cada una invocando su flujo íntegro sin tocar
    su lógica de análisis. Inventario previo (ver CHANGELOG) confirmó
    independencia total entre ambos: cero session_state compartido y cero
    colisión de widgets al catalogar los ~20 de uno contra los ~13 del otro
    por label exacto — excepto dos pares "near-miss" (mismo tema, texto
    casi idéntico) que hoy no chocan solo porque el texto difiere
    ('Frecuencia cardíaca (bpm)' vs 'Frecuencia Cardíaca (bpm)' — difieren
    en una mayúscula; 'QRS (ms)' vs 'Duración QRS (ms)'). Para que esa
    independencia no dependa de que el texto se mantenga distinto por
    casualidad, esos 4 widgets (2 en `render_ecg_monitor_page`, 2 en
    `ecg_12/page_content.py`) recibieron `key=` explícita namespaced por
    pestaña (`ecglab_monitor_*` / `ecglab_12_*`) — un futuro cambio de
    label ya no puede convertirlos en un `StreamlitDuplicateElementId`.
    Ninguna otra key se tocó: `render_view_selector` (usado por ECG
    Monitor) ya namespacea su key por el nombre de la función llamadora, y
    el resto de los widgets de ambos flujos no compartía label con nada del
    otro lado.

    Consolidación Visual Tanda 1 (2026-09-20): primer extremo de la
    prueba de la jerarquía de confianza (`validation=` en
    `render_module_header`, `design_system.py`) -- ECG Lab es el módulo
    más validado de todo el repo (detector TKEO, 6 rondas con el experto
    contra 25 registros de la cohorte MIT-BIH, ver CHANGELOG.md). Tanda
    Final (2026-09-22): `validation="VALIDATED"` + el texto verbatim de
    la firma del experto (antes, texto provisional de Tanda 1)."""
    render_module_header(
        "Laboratorio de ECG",
        validation="VALIDATED",
        validation_detail=_ECG_VALIDATION_DETAIL,
        system=SYSTEM_OF_PAGE["ecg"],        # identidad v2, fase 3: «Corazón» arriba del título (§3.5)
    )
    # ECG Plug & Play (2026-11-13): tercera pestaña con el tutorial de la placa ESP32 + AD8232
    # (la fuente «Hardware ESP32 en vivo» del Monitoreo); su práctica con la placa simulada se retiró el 2026-12-03.
    # Sus widgets llevan key `ecglab_tutorial_*`, namespaced como las otras dos pestañas.
    from app.supermodules.ecg_live.monitor_source import TUTORIAL_TAB
    from app.supermodules.ecg_live.tutorial import render_live_tutorial

    tab_monitoreo, tab_12_derivaciones, tab_tutorial = st.tabs(["Monitoreo", "12 Derivaciones", TUTORIAL_TAB])
    with tab_monitoreo:
        render_ecg_monitor_page()
    with tab_12_derivaciones:
        render_ecg_12_page()
    with tab_tutorial:
        render_live_tutorial()


def render_eeg_neuro_lab_page() -> None:
    """Fase de auditoría (2026-07-03): reemplaza a la antigua render_eeg_page()
    inline, que dependía de 'biomedical.eeg' (módulo inexistente) y no tenía
    visualización de bandas de potencia. El supermódulo real (pages_legacy/
    8_🧠_EEG-Neuro-Lab.py, vía src/signals/eeg) sí la tiene."""
    from app.supermodules.eeg_neuro_lab.pages import run as run_eeg_neuro_lab
    run_eeg_neuro_lab()


def render_respiratory_lab_page() -> None:
    """Laboratorio respiratorio (`app/supermodules/respiratory_lab/pages.py`). Desde el 2026-12-02 muestra la
    respiración de un registro real con su FR contada por Count-orig; el generador respiratorio se borró (validación de
    simulaciones)."""
    from app.supermodules.respiratory_lab.pages import run as run_respiratory_lab
    run_respiratory_lab()


# ==================== RENDERING FUNCTIONS ====================

# render_top_bar() se retiró (2026-08-11, mini-tanda de limpieza, ver
# CHANGELOG.md): código muerto, huérfana desde que render_home_page() (su
# único llamador) se retiró en el Bloque 1 (2026-08-09). Confirmado por
# grep antes de tocar: cero llamadores vivos fuera de _archive/.


# Mission Control (panel de lanzamiento rápido con 3 botones) se retiró
# (2026-08-05, ver CHANGELOG.md) -- auditoría confirmó que duplicaba al
# 100% el selector de hub de la barra lateral (mismo efecto exacto:
# selected_hub + selected_page + rerun), sin ninguna capacidad propia, y
# se renderizaba sobre CADA página de la app, no solo en el inicio.


# render_home_page() se retiró (2026-08-09, Bloque 1, ver CHANGELOG.md):
# código muerto, inalcanzable por clic (ver comentario en render_page_content())
# desde antes de esta tanda. Su contenido (grid de bienvenida) ya estaba
# desactualizado -- listaba "4. HRV Lab" como un cuarto hub, cuando HRV
# Analysis vive dentro de Clinical Hub, no es un hub propio -- por eso no se
# migró a ningún lado. La home de facto de la app es Digital Twin OS
# (DEFAULT_HUB), seleccionada automáticamente por init_state().


# ==================== NUEVO: PANEL DE BIOMARCADORES ====================


BIOMARKERS_RETIRED = (
    "Retirado el 2026-11-19 (decisión de Luis): sus índices (PLV neurocardíaco, disposición para el aprendizaje, índice "
    "de recuperación) se calculaban sobre valores fijos de ejemplo, sin paciente, y con pesos sin fuente. Vuelve "
    "cuando cada índice tenga su cita. Lo que sí tiene fuente sigue en Variabilidad cardiaca (SDNN, RMSSD) y en EEG.")


def render_biomarkers_retired_page() -> None:
    """La dirección `biomarcadores` sigue abriendo (T5: ninguna dirección vieja se rompe) y dice por qué se retiró. El
    contenido de antes se borró el 2026-12-02 (sin validación publicada; decisión de Luis)."""
    from app.utils import navigation as nav

    st.title("Biomarcadores")
    render_no_data("Biomarcadores", BIOMARKERS_RETIRED)
    nav.link("hrv", "Variabilidad cardiaca")
    nav.link("eeg", "EEG")



# NOTA (2026-07-03): la antigua "EEG PAGE (COMPLETE)" inline (render_eeg_page)
# se eliminó — dependía de 'biomedical.eeg' (módulo inexistente) y por eso
# siempre mostraba un banner de error; tampoco tenía visualización de bandas
# de potencia. render_eeg_neuro_lab_page() (arriba) delega al supermódulo
# real, que sí funciona.

# ==================== EMG PAGE (COMPLETE) ====================

def render_emg_page() -> None:
    # Consolidación Visual, Tanda Final (2026-09-22): `validation="HEURISTIC"` (◇, sin validar contra datos). Tanda de
    # heurísticas (2026-11-19): la firma dice qué tiene fuente ([DL1997]) y que el índice de fatiga ya no se muestra.
    render_module_header(
        "Laboratorio de EMG",
        validation="HEURISTIC",
        validation_detail=_EMG_VALIDATION_DETAIL,
        system=SYSTEM_OF_PAGE["emg"],
    )

    from app.instruments import emg as emg_instrument
    from app.instruments.base import page_context
    from app.supermodules.biosensors import emg as emg_live

    # T4 (2026-11-18): la fuente, el trazo y el guardado se movieron TAL CUAL a `app/instruments/emg.py`; esta página
    # los compone con `PAGE` (mismos controles sin clave en la barra lateral). Validación de simulaciones (2026-12-02):
    # sin señal demo; las pruebas usan una placa en vivo falsa (`tests/emg_live_fake.py`).
    sig = emg_instrument.fuente(page_context("emg"))       # 2026-12-09: la fuente en la barra de arriba de la señal

    # Pulido profesional (2026-11-16, Art. I): sin el selector «Capa de Exploración Cognitiva». El tutorial del sensor en
    # vivo queda en su pestaña (como en el ECG y el EEG) y el laboratorio en una sola página: el trazo y los valores
    # clave arriba; «Cómo se calcula» (antes Investigación), «Simular» (antes Simulación), «Teoría» y «Narración con IA
    # (opcional)» (antes IA), plegados. La vista Educativa era el mismo trazo dos veces: queda el trazo de arriba.
    tab_lab, tab_tutorial = st.tabs(["Laboratorio", emg_live.TUTORIAL_VIEW])
    with tab_tutorial:
        emg_live.render_emg_tutorial()
    with tab_lab:
        _render_emg_lab(sig, emg_live)


def _render_emg_lab(sig, emg_live) -> None:
    from app.supermodules.learn_theory import EMG_TOPICS, SIGNED_EMG_A1, SIGNED_EMG_A5, SIGNED_EMG_A7
    from app.utils.design_system import render_theory_topic

    from app.instruments import emg as emg_instrument
    from app.instruments.base import PAGE

    source, live = sig.source, sig.live
    if sig.signal is None:
        # Origen=CSV sin archivo, o sensor en vivo sin placa transmitiendo (la fuente ya dijo por qué).
        render_empty_state("Carga un archivo CSV de EMG o conecta la placa en vivo. La señal simulada se borró el 2026-12-02: "
                           "no implementaba un modelo publicado y validado, y el repositorio todavía no trae un registro "
                           "real de EMG.")
        emg_instrument.guardar(PAGE, sig, None)  # declara "sin señal", no finge guardar
        _render_emg_simulate()
        return

    # ── 1. El trazo y los valores clave (instrumento `trazo`) ──
    emg_analysis = emg_instrument.trazo(PAGE, sig)
    signal = sig.signal
    emg_instrument.guardar(PAGE, sig, emg_analysis)

    # ── 2. Plegados ──
    with st.expander(LAB_SECTION_HOW, expanded=False):
        reason = emg_instrument.unmeasured_reason(sig, emg_analysis)
        median_freq = None if reason else emg_analysis.median_frequency_hz
        # Tanda de heurísticas (2026-11-19): la frecuencia mediana es el índice que [DL1997] prefiere (tema A7 firmado).
        render_metric_card('Frecuencia mediana', None if reason else f'{median_freq:.1f} Hz',
                           provenance=BADGES.CLINICAL, citation=MEDIAN_FREQUENCY_CITATION, unavailable_reason=reason)
        st.markdown(emg_instrument.TRAMO_HOW)
        st.markdown('**¿Qué significa la frecuencia mediana?**')                # tema A7 firmado
        render_theory_topic(SIGNED_EMG_A7, inside_expander=True)
        if not reason and st.button('Exportar EMG para investigación'):
            honesty_cards = [
                resolve_metric_card(
                    'Frecuencia mediana', f'{median_freq:.1f} Hz',
                    provenance=BADGES.CLINICAL, citation=MEDIAN_FREQUENCY_CITATION,
                ),
            ]
            p = export_lab_report(
                'EMG Research', {'median_freq': median_freq}, notes='EMG export',
                honesty_cards=honesty_cards,
                validation="HEURISTIC", validation_detail=_EMG_VALIDATION_DETAIL,
            )
            if p:
                st.success(f'Exportado: {p}')

    _render_emg_simulate()

    with st.expander(LAB_SECTION_THEORY, expanded=False):
        # Teoría citada 2 (2026-11-17): los temas A1–A9 firmados (también en Aprender → Referencias de los laboratorios).
        nav.link('referencias', 'Teoría del EMG y de la HRV en la Biblioteca (con sus fuentes)')
        for topic in EMG_TOPICS:
            render_theory_topic(topic, inside_expander=True)

    with st.expander(LAB_SECTION_AI, expanded=False):
        if reason:
            render_no_data("la narración del EMG", reason)
            return
        render_findings_narrator('EMG Muscle Lab', [
            ('activation_pct', f'{emg_analysis.activation_pct:.1f}%', 'Cociente entre el promedio y el pico del EMG rectificado (señal filtrada 20-450 Hz); no es %MVC.'),
            ('median_frequency_hz', f'{emg_analysis.median_frequency_hz:.1f} Hz', 'Frecuencia mediana del espectro de potencia EMG — se desplaza hacia abajo con la fatiga.'),
            # Tanda de heurísticas (2026-11-19): el índice de fatiga (corrimiento de la frecuencia mediana respecto a un
            # basal de 120 Hz, sin fuente) ya no va al narrador: se queda la medida, la frecuencia mediana.
            ('signal_source', live.label if live is not None else source,
             'Origen de la señal: CSV cargado, o placa en vivo (real o simulada).'),
        ], origin=_emg_data_origin(source, live))




def _render_emg_simulate() -> None:
    """«Simular» (validación de simulaciones, 2026-12-02): el modelo publicado de Fuglevand, Winter y Patla 1993
    (reclutamiento, descarga y fuerza; sin EMG de superficie). No depende de la señal cargada y no escribe al gemelo."""
    from app.supermodules.emg_motor_units import render_motor_unit_simulation

    with st.expander(LAB_SECTION_SIMULATE, expanded=False):
        render_motor_unit_simulation()


# T4 (2026-11-18): `_render_emg_save_to_twin()` se movió a `app/instruments/emg.py` (`guardar`). El generador de la
# señal demo se borró el 2026-12-02 (validación de simulaciones).

# ==================== OTHER PAGES ====================

def _ecg_export_signal_csv(signal: np.ndarray, fs: float, prefix: str = 'ecg_export') -> str:
    """Rescatado de app/supermodules/ecg_monitor/pages.py (Tanda de rescate — Joya 1/3,
    2026-07-13) — sin cambios de lógica, solo de ubicación."""
    import pandas as pd
    ts = int(time.time())
    os.makedirs('datasets/exports', exist_ok=True)
    filename = f'datasets/exports/{prefix}_{ts}.csv'
    times = np.arange(len(signal)) / float(fs)
    df = pd.DataFrame({'time': times, 'signal': signal})
    df.to_csv(filename, index=False)
    return filename


def _ecg_create_reproducible_notebook(csv_path: str, metadata: dict) -> str:
    """Rescatado de app/supermodules/ecg_monitor/pages.py (Tanda de rescate — Joya 1/3,
    2026-07-13) — sin cambios de lógica, solo de ubicación."""
    import json
    nb = {
        'cells': [
            {
                'cell_type': 'markdown',
                'metadata': {'language': 'markdown'},
                'source': [
                    "# ECG Analysis Notebook\n",
                    f"**Provenance:** {json.dumps(metadata)}\n",
                    "This notebook loads the exported ECG CSV and runs a simple plot and HR estimate.",
                ],
            },
            {
                'cell_type': 'code',
                'metadata': {'language': 'python'},
                'source': [
                    "import pandas as pd\n",
                    "import matplotlib.pyplot as plt\n",
                    f"df = pd.read_csv(r'{csv_path}')\n",
                    "plt.plot(df['time'], df['signal'])\n",
                    "plt.xlabel('Time (s)')\n",
                    "plt.ylabel('ECG')\n",
                    "plt.show()\n",
                ],
            },
        ],
        'metadata': {'kernelspec': {'name': 'python3', 'language': 'python'}, 'language_info': {'name': 'python'}},
        'nbformat': 4,
        'nbformat_minor': 5,
    }
    ts = int(time.time())
    os.makedirs('notebooks/exports', exist_ok=True)
    nb_path = f'notebooks/exports/ecg_notebook_{ts}.ipynb'
    with open(nb_path, 'w', encoding='utf-8') as f:
        json.dump(nb, f, indent=2)
    prov_path = nb_path + '.prov.json'
    with open(prov_path, 'w', encoding='utf-8') as pf:
        json.dump(metadata, pf, indent=2)
    return nb_path


ARRHYTHMIA_CLASS_NAMES = {
    "N": "N (normal o de conducción)",
    "S": "S (ectópico supraventricular)",
    "V": "V (ectópico ventricular)",
    "F": "F (fusión)",
    "Q": "Q (no clasificable)",
}


def _pct(value) -> str:
    return "no disponible" if value is None else f"{value:.1f} %"


def render_arrhythmia_model_card(results_path=None) -> None:
    """Tarjeta del modelo (2026-12-03, Art. I): de Chazal 2004 y la red bayesiana de BIOCORE. Toda cifra se LEE de
    results.json (`domain/physiology/ml/arrhythmia_evaluation.py`); ninguna se escribe aquí."""
    from domain.physiology.ml.arrhythmia_evaluation import RESULTS_PATH, load_results

    path = Path(results_path) if results_path else RESULTS_PATH
    st.markdown('#### Tarjeta del modelo: clasificación de latidos')
    st.warning('Uso educativo. No apto para diagnóstico ni para decisiones clínicas. '
               'Estos clasificadores no se usan en ninguna otra pantalla: se muestran como evidencia de cuánto aciertan.')
    data = load_results(path)
    if data is None:
        render_no_data('las métricas de los clasificadores', f'no se encontró {path.as_posix()}')
        return
    dc, bn, ds = data['dechazal2004'], data['red_bayesiana'], data['datos']
    st.markdown(f"**Cómo se midió.** Se entrena con {len(ds['registros_entrenamiento'])} registros de MIT-BIH (DS1) y "
                f"se mide en otros {len(ds['registros_evaluacion'])} (DS2), sin ningún paciente en común, con las "
                f"medidas AAMI de la tabla V del artículo ({data['fecha']}). {ds['verificacion'][0].upper() + ds['verificacion'][1:]}.")

    st.markdown(f"##### 1. Discriminante lineal de de Chazal 2004\n{dc['cita']} (PMID {dc['pmid']}).")
    st.caption(dc['no_reproducido'])
    st.markdown('**Validación cruzada por registro en DS1** (la tabla VI del artículo, al lado):')
    st.dataframe([
        {'Configuración': cfg, 'Exactitud': f"{_pct(v['medidas']['exactitud'])} ({_pct(v['publicado']['exactitud'])})",
         'Especificidad': f"{_pct(v['medidas']['especificidad'])} ({_pct(v['publicado']['especificidad'])})",
         **{f'Sensibilidad {c}': f"{_pct(v['medidas'][c])} ({_pct(v['publicado'][c])})" for c in ('S', 'V', 'F', 'Q')}}
        for cfg, v in dc['validacion_cruzada_ds1'].items()
    ], hide_index=True, width='stretch')
    st.caption('BIOCORE (entre paréntesis, el artículo). Configuración III: derivación A; VII: derivación B; XI: las '
               'dos. Las diferencias vienen de lo que el texto no fija: ' + ' '.join(dc['elecciones_de_biocore']))
    pub = dc['publicado_ds2_configuracion_IX']
    rows = []
    for label, src in ((f"de Chazal, configuración {dc['ds2']['configuracion']} (BIOCORE)", dc['ds2']['medidas']),
                       ('de Chazal, configuración IX (artículo, con segmentación; referencia)', pub),
                       ('Red bayesiana de BIOCORE', bn['ds2']['medidas'])):
        rows.append({'Modelo': label,
                     **{f'{k} {name}': _pct(src[k][m]) for k in ('VEB', 'SVEB')
                        for m, name in (('sensibilidad', 'sensibilidad'), ('vpp', 'VPP'), ('fpr', 'falsos positivos'))}})
    st.markdown('**Medición final en DS2** (registros que ningún modelo vio):')
    st.dataframe(rows, hide_index=True, width='stretch')

    st.markdown('##### 2. Red bayesiana de BIOCORE')
    st.markdown(f"{bn['estructura']} Validación cruzada por registro en DS1: exactitud "
                f"{_pct(bn['validacion_cruzada_ds1']['medidas']['exactitud'])}. Código: `{bn['codigo']}`.")
    from src.ml.beat_bayes_net import NODE_LABELS, NODES, BeatBayesNet

    net = BeatBayesNet.from_dict(bn['red'])
    st.markdown('**Prueba la red:** elige lo que observas en un latido y mira la probabilidad de cada clase.')
    evidence = {}
    cols = st.columns(2)
    for k, node in enumerate(NODES):
        options = [None] + list(range(len(net.edges[node]) + 1))
        labels = ['sin observar'] + net.bin_labels(node)
        evidence[node] = cols[k % 2].selectbox(NODE_LABELS[node], options, key=f'beat_bn_{node}',
                                               format_func=lambda o, labels=labels: labels[0 if o is None else o + 1])
    post = net.posterior(evidence)
    from src.ml.dechazal2004 import CLASSES
    st.dataframe([{'Clase AAMI': ARRHYTHMIA_CLASS_NAMES[c], 'Probabilidad': f'{100 * p:.1f} %'}
                  for c, p in zip(CLASSES, post)], hide_index=True, width='stretch')
    st.caption(f"Informe completo y cómo reproducirlo: {path.parent.as_posix()}/MODEL_CARD.md")


def render_ecg_monitor_page() -> None:
    # Fase 2.3 Tanda 3 (2026-08-29): antes repetía el título del módulo
    # ("ECG Lab") DENTRO de la pestaña "Monitoreo" del hub que ya lo
    # muestra arriba (render_ecg_lab_page()) -- downgrade a encabezado de
    # sección, no un segundo título de módulo duplicado.
    # Tanda 2 de la fase 1: sin el «Monitoreo» repetido (la pestaña ya lo dice): el trazo entra en la primera vista.
    # T2 (2026-11-18): la fuente, el trazo, la FC y la compuerta de guardado son el instrumento `ecg_trazo` (con `PAGE`:
    # controles en el menú lateral y las claves de siempre). Lo de abajo es de la página: el detalle del caso y los
    # plegados (Cómo se calcula, Teoría, Narración con IA).
    from app.instruments import ecg_trazo
    from app.instruments.base import page_context

    # Experiencia visual (2026-12-09): los controles de la fuente en la barra de arriba del trazo, no en el menú lateral.
    trace = ecg_trazo.render(page_context("ecg"))
    if trace is None:
        return
    signal, fs, metadata, source = trace.signal, trace.fs, trace.metadata, trace.source
    hr = trace.hr
    src_modules, src_ok = trace.src_modules, trace.src_ok   # una sola importación (y un solo aviso si faltan)

    # ── 2. Plegados ──
    with st.expander(LAB_SECTION_HOW, expanded=False):
        st.markdown(ecg_trazo.TRAMO_HOW)     # identidad v2, fase 3: qué mide «Medir un tramo» y su límite en los bordes
        st.divider()
        st.write('Exporta el segmento y la frecuencia medida, o genera un notebook reproducible con esta misma señal.')
        if st.button('Exportar segmento para investigación'):
            # Consolidación Visual Tanda 2 (2026-09-21): `hr` es HEURISTIC, no CLINICAL: esta lectura NO pasó por la
            # compuerta de calidad (pRRx/metrónomo/Vpp) que sí exige `_render_ecg_save_to_twin()`. `hr is None`
            # exporta con `unavailable_reason` -- nunca un número inventado.
            # Tanda de heurísticas (2026-11-19): «Cálculo directo» con lo que le falta dicho en la cita, no «Heurística».
            hr_note = 'detector TKEO sobre el segmento, sin la compuerta de calidad que exige el guardado'
            if hr is not None:
                honesty_cards = [
                    resolve_metric_card('Frecuencia cardíaca', f'{hr:.0f} lpm', provenance=BADGES.MEASURED,
                                        citation=hr_note),
                ]
            else:
                honesty_cards = [
                    resolve_metric_card(
                        'Frecuencia cardíaca', provenance=BADGES.MEASURED,
                        unavailable_reason='El detector TKEO no encontró suficientes picos R en esta señal.',
                    ),
                ]
            path = export_lab_report(
                'ECG Segment', {'length': len(signal)}, notes='Segmento ECG para investigación',
                honesty_cards=honesty_cards,
                validation="VALIDATED", validation_detail=_ECG_VALIDATION_DETAIL,
            )
            if path:
                st.success(f'Exportado: {path}')

        # Rescatado (Tanda de rescate — Joya 1/3, 2026-07-13): usa la señal/fs/metadata cargadas arriba.
        if st.button('📓 Generar notebook reproducible desde esta señal'):
            try:
                csv_path = _ecg_export_signal_csv(signal, fs, prefix='ecg_for_notebook')
                notebook_metadata = {
                    'timestamp': int(time.time()),
                    'module': 'ECG Monitor',
                    'source': metadata.get('source', 'unknown'),
                    'fs': fs,
                }
                nb_path = _ecg_create_reproducible_notebook(csv_path, notebook_metadata)
                st.success(f'CSV exportado: {csv_path}')
                st.success(f'Notebook reproducible creado: {nb_path}')
            except Exception as e:
                render_error_state(
                    "No se pudo crear el notebook reproducible -- inténtalo de nuevo.",
                    exception=e,
                )

        # Validación de simulaciones (2026-12-02): se borró la «correlación» del ECG con una respiración y una SpO₂
        # inventadas (generadores demo sin validación); no medía nada.
        st.divider()
        render_arrhythmia_model_card()

    # Cierre del pulido (2026-11-16, Art. I): el material sin fuente («[Sin fuente]») ya no se monta. «Simular» se fue con
    # él: sus 4 controles (FC, PR, QRS, QT) no movían nada (nadie leía su valor), solo acompañaban ese texto. El código
    # se borró el 2026-12-02 (decisión de Luis: lo que no tiene validación publicada sale del código).
    with st.expander(LAB_SECTION_THEORY, expanded=False):
        nav.link('teoria', 'Teoría del ECG en la Biblioteca: el papel, la frecuencia, las ondas, las 12 derivaciones y la '
                           'isquemia (con sus fuentes)')
        # El «Diagnóstico diferencial (ejemplo)» que vivía en la vista Clínica (elevación del ST en V2-V4 = «infarto
        # anterior (LAD)», sin cita) se retiró: lo sustituye la tabla de isquemia firmada (tema 5), con su advertencia.

    with st.expander(LAB_SECTION_AI, expanded=False):
        try:
            if src_ok and 'interpret_ecg' in src_modules:
                result = src_modules['interpret_ecg'](signal, fs)
                intervals = result.get('intervals', {})
                flags = result.get('flags', {})
                st.caption(result.get('description', ''))
                # Consolidación, Tanda 1 (2026-07-13): sin 'qtc_s' (dependía de un QT fijo, nunca medido).
                findings = [
                    ('heart_rate_bpm', f"{intervals.get('bpm', float('nan')):.1f}", 'Frecuencia cardíaca estimada por detección de picos R.'),
                ]
                active_flags = [name for name, val in flags.items() if val]
                findings.append((
                    'flags_detectados',
                    ', '.join(active_flags) if active_flags else 'ninguno',
                    'Hallazgos marcados por el analizador de umbrales (taquicardia/bradicardia/ST/heurístico simple de posible fibrilación auricular — no un diagnóstico).',
                ))
                render_findings_narrator('ECG Monitor', findings, origin=_ecg_data_origin(source, metadata))
            else:
                st.info('El analizador de ECG (`interpret_ecg`) no está disponible en este entorno — no hay hallazgos reales que narrar.')
        except Exception as e:
            st.warning(f'El análisis de ECG falló: {e}')



def render_multisensor_page() -> None:
    """Fusión de sensores: el pulso por luz (MAX30102) y la temperatura (DS18B20) en vivo, con sus tutoriales
    (`app/supermodules/biosensors/live_view.py`).

    2026-11-19 (decisión de Luis: «Quitar los canales demo»): los canales demo (FC y SpO₂ detectadas sobre señales
    generadas, rotuladas heurística) ya no se montan; su código se borró el 2026-12-02.

    2026-12-03 (laboratorio multisensor, diseño aprobado por Luis): la vista «Sincronizados»
    (`app/supermodules/biosensors/sync_view.py`). Es un selector y no pestañas: las dos vistas piden el mismo
    consentimiento D1 y solo se dibuja una."""
    from app.supermodules.biosensors.live_view import render_live_sensors_view
    from app.supermodules.biosensors.sync_view import render_sync_view

    render_module_header("Fusión de sensores")
    st.caption(MULTISENSOR_NOTE)
    view = st.radio("Vista", MULTISENSOR_VIEWS, horizontal=True, key="msl_view")
    if view == MULTISENSOR_VIEWS[1]:
        render_sync_view()
    else:
        render_live_sensors_view()



def render_hrv_page() -> None:
    # Consolidación Visual, Tanda Final (2026-09-22): firma del experto --
    # SDNN/RMSSD (dominio temporal) y las bandas de frecuencia se definen
    # según [SG2017] (B2/B3 de teoria_citada_2.md), `validation="VALIDATED"`.
    # Residuos del PR #8 (2026-11-17): antes se atribuían a la Task Force
    # ESC/NASPE 1996 ([TF1996]), a la que no se le atribuye ninguna afirmación.
    # T2 (2026-11-18): la página es la composición de los instrumentos de `app/instruments/hrv.py` (fuente RR,
    # dominio temporal, espectro, RSA, no lineal y guardar), con `PAGE`: mismas claves y controles en el menú lateral.
    from app.instruments import hrv
    from app.instruments.base import PAGE, page_context

    render_module_header(
        "Variabilidad de la frecuencia cardíaca (HRV)",
        validation="VALIDATED",
        validation_detail=_HRV_VALIDATION_DETAIL,
        system=SYSTEM_OF_PAGE["hrv"],
    )
    st.markdown('Análisis de variabilidad de la frecuencia cardíaca con métricas de tiempo y frecuencia.')
    series = hrv.rr_source(page_context("hrv"))         # 2026-12-09: la fuente en la barra de arriba de la señal
    if series is None:
        return
    rr_ms, source = series.rr_ms, series.source

    from app.supermodules.learn_theory import HRV_TOPICS, LF_HF_DISCUSSED, LF_HF_LABEL, SIGNED_HRV_B7
    from app.utils.design_system import render_theory_topic

    # Tanda 2 de la fase 1: ≤ 5 paneles al abrir. Lo demás, en pestañas (a demanda), sin cambiar ningún cálculo.
    # Instrumento primero (2026-12-23): la primera pestaña es la señal del laboratorio, la serie RR (tacograma), y las
    # pestañas van ARRIBA de las lecturas, justo debajo de los controles; el espectro pasa a la segunda. Las pestañas se
    # crean aquí y se llenan después: el guardado necesita las lecturas del dominio temporal.
    tab_series, tab_spectrum, tab_rsa, tab_nonlinear, tab_learn, tab_save = st.tabs(
        ["Serie RR", "Espectro (bandas LF y HF)", "RSA", "No lineal", "Aprender y explicar", "Guardar al gemelo"])
    with tab_series:
        hrv.tacograma(PAGE, series)

    st.markdown('### Vista Clínica')
    temporal = hrv.tiempo(PAGE, series).values
    sdnn, rmssd, pnn50, mean_nn = temporal["sdnn"], temporal["rmssd"], temporal["pnn50"], temporal["mean_nn"]

    with tab_rsa:
        hrv.rsa(PAGE, series)
    with tab_nonlinear:
        hrv.no_lineal(PAGE, series)
    with tab_save:
        hrv.guardar(PAGE, series, sdnn, mean_nn)

    with tab_spectrum:
        bands = hrv.frecuencia(PAGE, series).values
    lf_power, hf_power = bands.get("lf"), bands.get("hf")

    # NOTA (2026-07-03): "Gemelo Digital" se eliminó de este laboratorio — el
    # gemelo real ya existe en Digital Twin OS; esta pestaña era un "Autonomic
    # Balance" ad-hoc, desconectado de ese gemelo real.
    # Tanda 1 de la fase 1 (2026-11-15, Art. I): el selector «Capa de Exploración Cognitiva» de este lab era un control
    # placebo: «Clínica» e «Investigación» no cambiaban nada (las dos vistas ya se muestran arriba, siempre). Se retiró;
    # las tres secciones que sí dependían de él (educativa, IA y simulación) quedan como expanders, sin perder contenido.
    with tab_learn:
        # Teoría citada 2 (2026-11-17, Art. I): decía «Un mayor tono vagal eleva la RMSSD y el pNN50» y «La enfermedad
        # crónica y la edad tienden a bajar el SDNN», sin fuente; la enfermedad crónica no está entre los factores que
        # Luis firmó (B7: solo edad, sexo, duración y respiración). Queda el tema B7, y la serie RR que ya se mostraba.
        with st.expander('¿Qué afecta la HRV?', expanded=False):
            render_theory_topic(SIGNED_HRV_B7, inside_expander=True)
            st.caption('Serie RR de este análisis (ms):')
            st.line_chart(rr_ms)
        with st.expander(LAB_SECTION_THEORY, expanded=False):
            nav.link('referencias', 'Teoría del EMG y de la HRV en la Biblioteca (con sus fuentes)')
            for topic in HRV_TOPICS:
                render_theory_topic(topic, inside_expander=True)
        with st.expander('Explicación con IA de estos valores', expanded=False):
            findings = [
                # Teoría citada 2 (B2, [SG2017]): el significado que recibe el narrador es la línea firmada.
                ('sdnn_ms', f'{sdnn:.1f} ms', 'SDNN: desviación estándar de los intervalos NN, en ms [SG2017].'),
                ('rmssd_ms', f'{rmssd:.1f} ms', 'RMSSD: está más influida por el sistema nervioso parasimpático que la SDNN [SG2017].'),
                ('pnn50_pct', f'{pnn50:.1f}%', 'pNN50: se correlaciona estrechamente con la actividad parasimpática [SG2017].'),
            ]
            if lf_power is not None and hf_power is not None:
                # Teoría citada 2, B3 (Art. I): decía «proxy de balance simpático/vagal», lo que [B2013] refuta.
                findings.append((
                    'lf_hf_ratio',
                    f'{(lf_power / hf_power):.2f}' if hf_power > 0 else 'no disponible',
                    f'{LF_HF_LABEL} [B2013]. ' + LF_HF_DISCUSSED.replace('**', ''),
                ))
            render_findings_narrator('HRV Analysis', findings, origin=(
                DataOrigin.SIMULADO if source == rsa_panel.RSA_SOURCE_LABEL else DataOrigin.DESCONOCIDO))
        with st.expander('Simulación de variabilidad', expanded=False):
            st.write('Ajusta la variabilidad y mira una serie RR simulada con esa desviación (simulación, no un paciente).')
            var = st.slider('Variabilidad (DE %)', 0.0, 10.0, 3.0)
            sim_rr = mean_nn + np.random.normal(0, mean_nn * var/100.0, size=len(rr_ms))
            st.line_chart(sim_rr)



# Fase 4 (2026-08-30, ver CHANGELOG.md): render_education_page() y
# render_guides_page() se retiraron -- diagnóstico de rescate (Paso 0)
# confirmó que no había nada único que salvar en ninguna de las dos:
#
# Education (🎓) era, en su totalidad, o bien redirección honesta a
# contenido que YA vive en Academia (el quiz real, la tabla de 12
# derivaciones, el Narrador Clínico), o bien fachada -- más de la que el
# recon original había nombrado: además de las 4 tarjetas "🚧 en
# desarrollo" y el selectbox de 3 diagnósticos fijos (placebo, sin ningún
# dato real detrás), las vistas "Investigación"/"Simulación" y las
# secciones "1. Datos"/"2. Interpretación"/"5. Investigación"/"Tutor de
# ruta de aprendizaje" eran cada una una sola frase describiendo una
# capacidad ("BIOCORE AI sugiere rutas de estudio...") que nunca se
# construyó -- el mismo patrón de fachada que 2.2 ya había limpiado en
# pestañas vacías, aquí disfrazado de párrafo en vez de pestaña muda.
#
# Guides (📚) resultó más obsoleto de lo esperado, no solo "documentación
# vieja": su bullet de Clinical Hub listaba 3 de los 8+ módulos reales
# actuales (ECG/Multisensor/Respiratory -- faltaban EEG/EMG/HRV/
# Biomarkers/Patient Pipeline), y mencionaba "cursos" en Learning Hub que
# nunca existieron como tales. La sección "Roles" describía capacidades
# (Investigador: "exporta datos, compara cohortes"; Médico: "monitoreo
# integrado... IA explicable") sin ningún feature real detrás -- no es el
# toggle real Estudiante/Clínico/Investigador de Digital Twin OS, es un
# texto aspiracional aparte. El botón "Abrir onboarding rápido" no activaba
# ningún flujo -- solo reescribía `mission_goal`, una variable que ningún
# otro módulo leía (confirmado por grep), para volver a mostrarla en la
# misma página. Corregirlo bien habría sido escribir una guía nueva, no
# actualizar la existente -- fuera del alcance de esta tanda (autoría de
# contenido, no limpieza de fachadas).
#
# El Learning Hub queda = Academia Clínica (`HUBS["Learning Hub"]`, arriba)
# -- el único contenido educativo real, sin tocar.


# Fusión de navegación, Research Hub (2026-07-14): render_ai_analysis_page()
# se eliminó — confirmado antes de borrar que era exactamente un título más
# un st.info() de disclaimer (Auditoría Art. I, 2026-07-03: el 'Confidence
# Score' era un literal fijo, la capa de 'descubrimiento' corría sobre
# ruido puro, y cada pestaña afirmaba análisis — CNN, explicabilidad, hipótesis
# causales — que nunca se ejecutaban; ya se había vaciado a un cartel
# honesto de redirección). Cero lógica, cero widgets, nada que perder. El
# propio Research Hub que lo contenía también se eliminó del menú — su
# único contenido real, Patient Pipeline, se reubicó a Clinical Hub.


def render_patient_pipeline_page() -> None:
    """Fusión de persistencia, Paso 2 (2026-07-15): reescrita sobre el UPS
    real, reemplazando `app.clinical_db` (retirado del flujo vivo — ver
    import de módulo, línea ~54). Antes, "guardar estado" era un dropdown
    de 3 diagnósticos fijos sin ningún dato fisiológico detrás. Ahora:

    - Vista Clínica arma un estado real (`DigitalTwinOrganism` +
      `from_digital_twin_organism` + `save_state`, exactamente el mismo
      pipeline que ya usan Twin OS y Academia — sin lógica nueva) y permite
      emitir sobre ese snapshot una `ClinicalImpression` (categoría +
      notas) — un juicio humano, nunca mezclado con los descriptores
      medidos/derivados (ver `domain/physiology/state/clinical_impression.py`
      para por qué ese tipo no lleva provenance/confidence).
    - Vista IA narra el estado real Y la impresión humana asociada, con
      esta última anclada explícitamente como juicio humano — no medición
      — en el `Finding` que se le pasa al narrador."""
    import pandas as pd  # local, mismo criterio que _ecg_create_reproducible_notebook() más arriba

    # Consolidación Visual, Tanda Final (2026-09-22): `validation=None`
    # EXPLÍCITO, firmado por el experto -- no un olvido. Patient Pipeline
    # es infraestructura ETL (arma/persiste snapshots del UPS y adjunta
    # impresiones clínicas HUMANAS, ver docstring arriba) -- no produce
    # ninguna inferencia propia que "validar" o "no validar". El concepto
    # de nivel de confianza clínico no aplica a este módulo.
    render_module_header("Flujo de pacientes", validation=None)
    st.markdown('Estado fisiológico real del UPS + impresión clínica humana sobre ese estado, narrados por separado.')

    # Fase 3 (paciente único de sesión, 2026-08-30): Patient Pipeline ya NO
    # tiene su propio session_factory ni su propio mecanismo de "cambiar de
    # paciente por etiqueta" -- ese vestigio (`create_patient(display_name=
    # etiqueta)` en cada cambio de input, sin find-or-create) creaba un
    # paciente NUEVO cada vez que la etiqueta cambiaba, perdiendo
    # continuidad en silencio (ver CHANGELOG.md). Ahora opera sobre el
    # mismo paciente único de la sesión que Twin OS/ECG/HRV/Respiratory.
    #
    # El input de abajo se conserva -- no se retira la affordance -- pero
    # pasa a ser COSMÉTICO: renombra al paciente único activo
    # (`rename_active_patient()`), nunca crea uno nuevo. Por eso también
    # cambia de "ID de paciente" a "Nombre del paciente" -- el texto viejo
    # sugería una identidad que el campo nunca cambiaba de verdad de forma
    # segura; el nuevo nombre describe lo que el campo realmente hace.
    session_factory = get_active_session_factory()
    patient_id = get_active_patient_id()
    patient_label = st.text_input(
        'Nombre del paciente', get_active_patient_display_name(), key="patient_pipeline_patient_label",
        help="Cosmético: renombra al paciente único de esta sesión (el mismo que ven Twin OS, el Laboratorio de ECG, "
             "HRV y el Laboratorio respiratorio). No crea un paciente nuevo ni cambia de identidad.",
    )
    if patient_label != get_active_patient_display_name():
        rename_active_patient(patient_label)

    # Pulido profesional (2026-11-16): sin el selector «Capa de Exploración Cognitiva»: la vista Clínica es la página y
    # la narración (antes la vista IA) queda plegada debajo, como en los laboratorios.
    with st.container():
        st.caption(f"Paciente UPS: `{patient_id}` (nombre: {patient_label})")

        st.markdown('#### Registrar estado fisiológico')
        hr = st.slider('Frecuencia cardíaca (lpm)', 40, 180, 72, key="patient_pipeline_hr")
        rr = st.slider('Frecuencia respiratoria (resp/min)', 8, 40, 16, key="patient_pipeline_rr")
        spo2 = st.slider('SpO₂ (%)', 70, 100, 98, key="patient_pipeline_spo2")
        if st.button('Guardar nuevo estado', key="patient_pipeline_save_state"):
            organism = DigitalTwinOrganism()
            organism.update_from_sensors({
                "ecg": {"heart_rate": hr},
                "respiratory": {"respiratory_rate": rr, "spo2": spo2},
            })
            state = from_digital_twin_organism(
                organism, patient_id, provenance=Provenance.SIMULACION,
                source_detail="patient_pipeline:entrada_manual",
            )
            with session_factory() as session:
                snapshot_id = save_state(session, state)
            st.success(f'Estado guardado — snapshot: {snapshot_id}')
            # Sin st.rerun(): el estado se vuelve a consultar más abajo en
            # esta misma pasada (línea siguiente), así que ya se muestra
            # actualizado sin descartar este mensaje de éxito.

        with session_factory() as session:
            latest_state = get_latest_state(session, patient_id)
            latest_snapshot_id = get_latest_snapshot_id(session, patient_id)

        if latest_state is None:
            render_empty_state(
                "Sin ningún estado guardado todavía para este paciente",
                action='ajusta los controles y pulsa "Guardar nuevo estado"',
            )
        else:
            st.markdown('#### Estado más reciente (real, del UPS)')
            desc_rows = [
                {
                    "Dominio": domain_state.domain,
                    "Descriptor": d.name,
                    "Valor": f"{d.value:.1f} {d.unit}",
                    "Procedencia": d.provenance.value,
                    "Confianza": f"{d.confidence:.0%}",
                }
                for domain_state in latest_state.all_domains().values()
                for d in domain_state.descriptors.values()
            ]
            st.dataframe(pd.DataFrame(desc_rows), use_container_width=True, hide_index=True)

            if latest_state.events:
                st.markdown('**Eventos detectados:**')
                for evt in latest_state.events:
                    icon = "🔴" if evt.severity == EventSeverity.CRITICAL else "🟡"
                    st.caption(f"{icon} `{evt.event_type.value}` — {evt.description}")

            st.markdown('#### Emitir impresión clínica sobre este estado')
            st.caption(
                "Juicio humano, no una medición — se guarda aparte de los descriptores, "
                "ligado a este snapshot exacto (no lleva confianza numérica: si hay "
                "incertidumbre, exprésala en las notas)."
            )
            category = st.selectbox(
                'Categoría', list(ImpressionCategory),
                format_func=lambda c: c.value.replace("_", " ").capitalize(),
                key="patient_pipeline_impression_category",
            )
            notes = st.text_area('Notas (opcional)', key="patient_pipeline_impression_notes")
            if st.button('Guardar impresión', key="patient_pipeline_save_impression"):
                with session_factory() as session:
                    create_clinical_impression(
                        session,
                        snapshot_id=latest_snapshot_id,
                        patient_id=patient_id,
                        category=category,
                        author="Usuario del flujo de pacientes",  # genérico -- TODO: integración real de usuarios pendiente
                        notes=notes or None,
                    )
                st.success('Impresión guardada.')
                # Sin st.rerun(): la lista de impresiones se vuelve a
                # consultar justo abajo, en esta misma pasada.

            with session_factory() as session:
                impressions = get_clinical_impressions_for_patient(session, patient_id)
            if impressions:
                st.markdown('**Impresiones clínicas guardadas para este paciente**')
                for imp in impressions:
                    with st.expander(f"{imp.category.value} — {imp.emitted_at.isoformat()} (autor: {imp.author})"):
                        st.write(imp.notes or "_(sin notas)_")

    with st.expander(LAB_SECTION_AI, expanded=False):
        with session_factory() as session:
            latest_state = get_latest_state(session, patient_id)

        if latest_state is None:
            render_empty_state(
                "No hay ningún estado guardado todavía para este paciente",
                action="guarda uno primero arriba («Guardar nuevo estado») para poder narrarlo aquí",
            )
        else:
            with session_factory() as session:
                latest_snapshot_id = get_latest_snapshot_id(session, patient_id)
                impressions = get_clinical_impressions_for_snapshot(session, latest_snapshot_id)

            findings = [
                (d.name, f"{d.value} {d.unit}", f"Dominio {domain_state.domain}, procedencia {d.provenance.value}, confianza {d.confidence:.0%}.")
                for domain_state in latest_state.all_domains().values()
                for d in domain_state.descriptors.values()
            ] + [
                (e.event_type.value, e.severity.value, e.description)
                for e in latest_state.events
            ]

            if impressions:
                for imp in impressions:
                    findings.append((
                        "Impresión clínica humana",
                        imp.category.value,
                        (
                            f"Juicio humano emitido por {imp.author} el {imp.emitted_at.isoformat()} — "
                            f"NO es una medición ni un cálculo, es una interpretación de una persona. "
                            f"Notas: {imp.notes or '(sin notas)'}"
                        ),
                    ))
            else:
                st.caption("Sin ninguna impresión clínica humana guardada todavía para este estado.")

            # Entrada manual de un paciente y juicios clínicos con el nombre de quien los emitió.
            render_findings_narrator('Patient Pipeline', findings, origin=DataOrigin.PERSONA)

# Consolidación, Tanda 2 (2026-07-13): render_simulation_lab_page() (Simulation
# Hub) se eliminó — cáscara confirmada por la auditoría de valor: sliders sin
# persistencia, Vista Investigación exportaba un diccionario fijo ({'params':
# 'demo'}, ni siquiera los valores reales de los sliders), Vista IA ya vaciada
# en la Tanda 1. Su sustancia real (12 escenarios de SimulationEngine) se había
# movido por completo a Twin OS en la Tanda 3 (render_ups_scenario_simulator())
# — verificado sin ningún código compartido entre ambos antes de borrar. El
# simulador real sigue intacto, sin tocar, en Digital Twin OS.


# Consolidación, Tanda 4 (2026-07-13): render_hardware_ops_page() (Hardware
# Hub) se eliminó — confirmado antes de borrar que no contenía ninguna lógica
# de conexión/instanciación de hardware real: su único contacto con
# EMGStreamer era un chequeo booleano de solo lectura (`is not None`) sobre la
# referencia ya importada al inicio de este archivo — esa importación, y las
# conexiones reales que sí la usan (render_emg_page(), y ESP32SignalSource en
# render_ecg_monitor_page() y en twin_shell/pages.py), no se tocaron (desde el
# 2026-11-13 el Monitoreo usa hardware/ecg_plugplay en lugar de ESP32SignalSource). La
# página no centralizaba nada: cada laboratorio (ECG Monitor, EMG Muscle Lab,
# EEG Neuro Lab, Digital Twin OS) ya gestiona su propia conexión de hardware
# real de forma independiente, sin pasar por aquí.


# Consolidación, Tanda 3 (2026-07-13): render_jarvis_copilot_page() (AI Hub) se
# eliminó — no tenía ninguna lógica propia, solo reutilizaba
# init_session()/render_clinical_narrator() de twin_shell/pages.py para
# exponer el mismo narrador por una segunda puerta (confirmado antes de
# borrar: cero pérdida de función). El narrador real, sin cambios, sigue
# viviendo en Digital Twin OS → "🧭 Herramientas avanzadas" →
# "🩺 Narrador clínico (IA real)".


# ==================== NAVEGACIÓN POR INTENCIÓN (fase 1, tanda 1) ====================

def render_home_page() -> None:
    """Inicio (decisión 2, rediseño Duolingo + Apple del 2026-11-17): las tres puertas (desde el 2026-11-19, Biblioteca,
    Ruta y Paciente, los destinos de la T5) son las tarjetas de la derecha del tablero; arriba, el monitoreo del paciente activo y los órganos; al centro,
    el gemelo, la ruta del órgano y un registro real. La clave de IA sigue en Ajustes."""
    from app.supermodules.ui_home import render_home_dashboard

    # T5: «Hoy» dice dónde seguir la Ruta; desde el 2026-12-09 ese botón es la acción principal dentro del tablero.
    render_home_dashboard()


def _render_learn_topics(url: str) -> None:
    """Teoría en capas (tanda 2 de la fase 1): los temas de `app/supermodules/learn_theory.py`, cada uno con el
    componente único `render_theory_topic` (idea a la vista; mecanismo y detalle con su fuente a demanda)."""
    from app.supermodules.learn_theory import LEARN_TOPICS, SECTION_BEFORE
    from app.utils.design_system import render_theory_topic

    for topic in LEARN_TOPICS[url]:
        if topic.title in SECTION_BEFORE:                       # teoría citada 2: EMG y HRV con su propio encabezado
            render_section_header(SECTION_BEFORE[topic.title])
        render_theory_topic(topic)


def render_learn_theory_page() -> None:
    render_module_header("Teoría", subtitle="La teoría de la Academia, en capas.")
    _render_learn_topics("teoria")


def render_learn_references_page() -> None:
    render_module_header("Referencias de los laboratorios",
                         subtitle="Las tablas clínicas y la información educativa de cada laboratorio, con su fuente.")
    _render_learn_topics("referencias")


def render_learn_ecg3d_page() -> None:
    from app.supermodules.model3d.panels import render_vcg_panel

    render_module_header("ECG en 3D", subtitle="El vectocardiograma: el ECG como un lazo en el espacio.")
    _render_learn_topics("ecg-3d")
    render_section_header("Explóralo")
    render_vcg_panel("aprender_vcg")


def render_learn_bibliography_page() -> None:
    from app.supermodules.bibliography import render_bibliography_page

    render_bibliography_page()


def render_learn_ask_page() -> None:
    from app.supermodules.academia.ask import render_ask_biocore

    render_module_header("Pregunta a Biocore",
                         subtitle="Respuestas solo con la teoría firmada, cada afirmación con su fuente.")
    render_ask_biocore()


def render_practice_quiz_page() -> None:
    from app.supermodules.academia.pages import render_quiz_section
    from app.utils.confidence import render_calibration_panel

    render_module_header("Quiz de la Academia")
    render_quiz_section()
    render_calibration_panel()


def render_practice_blind_case_page() -> None:
    from app.supermodules.academia.pages import render_synthetic_case_section

    render_module_header("Caso ciego", subtitle="Un caso del gemelo (simulado) sin decirte cuál es.")
    render_synthetic_case_section()


def render_practice_ecg_challenge_page() -> None:
    from app.supermodules.ecg_12.quiz import render_ecg12_quiz
    from app.utils.confidence import render_calibration_panel

    render_module_header("Desafío ECG de 12 derivaciones")
    render_ecg12_quiz(key_prefix="practicar_")
    render_calibration_panel()


def render_practice_guided_case_page() -> None:
    """Caso guiado de ECG (firmado por Luis el 2026-11-17, `docs/contenido/caso_guiado_ecg.md`). El panel de
    calibración va dentro del resumen del caso (`guided_case_view._summary`)."""
    from app.supermodules.academia.guided_case_view import render_guided_case

    render_module_header("Caso guiado de ECG")
    render_guided_case()


def render_practice_lab_quizzes_page() -> None:
    from app.supermodules.eeg_neuro_lab.teaching import render_eeg_quiz
    from app.supermodules.respiratory_lab import views as respiratory_views
    from app.utils.confidence import render_calibration_panel

    render_module_header("Cuestionarios de los laboratorios")
    render_section_header("Respiratorio")
    respiratory_views.render_quiz(None, key_prefix="practicar_")
    render_section_header("EEG")
    render_eeg_quiz(expanded=True)
    render_calibration_panel()   # 2026-11-17: el EEG no tiene concepto en el vocabulario de `session_learning`


def render_practice_simulator_cases_page() -> None:
    from app.supermodules.twin_shell import pages as twin

    render_module_header("Casos clínicos del simulador",
                         subtitle="Escenarios del gemelo digital (simulados): diagnostica antes de ver la respuesta.")
    twin.init_session()
    twin.render_clinical_case_mode(st.session_state.twin_shell_organism, expanded=True)


def render_learn_topics_page() -> None:
    from app.supermodules.ui_topic import render_topic_page

    render_topic_page()


def render_compare_patients_page() -> None:
    from app.supermodules.ui_compare import render_compare_page

    render_compare_page()


ROUTE_MODES = {"unidades": "Unidades", "practica": "Práctica libre"}
ROUTE_MODE_KEEP = "ruta_open_mode"


def render_route_page() -> None:
    """La Ruta (T3–T5 de la ruta integrada, 2026-11-18): las unidades, estación por estación, sobre un paciente, y la
    práctica libre (T5: las páginas de Practicar dejaron el menú y viven aquí)."""
    from app.supermodules.hubs import render_practice_library
    from app.supermodules.ruta.page import render_route_page as render

    # El modo vive también en una clave propia: Streamlit borra el del control cuando la Ruta no se dibuja.
    if "ruta_mode" not in st.session_state:
        st.session_state["ruta_mode"] = st.session_state.get(ROUTE_MODE_KEEP, "unidades")
    # Experiencia visual (2026-12-09): el modo es un control segmentado arriba a la derecha (estilo por la clave).
    with st.container(horizontal=True, horizontal_alignment="right", key="bc_route_mode"):
        mode = st.radio("Ruta", list(ROUTE_MODES), horizontal=True, key="ruta_mode", format_func=ROUTE_MODES.get,
                        label_visibility="collapsed")
    st.session_state[ROUTE_MODE_KEEP] = mode
    if mode == "practica":
        render_practice_library()
    else:
        render()


def render_practice_what_if_page() -> None:
    from app.supermodules.what_if import render_what_if_page

    render_module_header("¿Qué pasa si…?",
                         subtitle="Retirada: el modelo hemodinámico contra el que calificaba no está validado.")
    render_what_if_page()


def render_practice_detective_page() -> None:
    from app.supermodules.detective.pages import render_detective_page

    render_detective_page()


def render_practice_session_learning_page() -> None:
    from app.supermodules.session_learning_view import render_session_learning_page

    render_session_learning_page()


def render_settings_and_version_page() -> None:
    """Ajustes: la clave de IA, los textos legales (T5: dejaron el menú) y, al final, qué versión del código corre
    (`app/utils/version.py`, 2026-11-17)."""
    from app.supermodules.hubs import render_settings_links

    render_settings_page()
    render_settings_links()
    st.markdown("### Versión")
    st.caption(app_version.version_text())


# Foundation Release (2026-12-07; decisiones de Luis «Dentro de Streamlit» y «Los del brief, en español»): el menú son
# los siete espacios de `app/shell/spaces.py` (antes, los cinco destinos de la T5). Las demás páginas siguen abriendo en
# su `url_path`, fuera del menú; dicen en qué espacio viven y ese espacio las enlaza (`app/supermodules/hubs.py`).
DESTINATIONS = spaces.SPACES
_DEST_BY_TITLE = {title: url for url, title in DESTINATIONS}


def is_destination(url: str) -> bool:
    return spaces.is_space(url)


def render_patient_hub_page() -> None:
    from app.supermodules.hubs import render_patient_hub

    render_patient_hub()


def render_labs_hub_page() -> None:
    from app.supermodules.hubs import render_labs_hub

    render_labs_hub()


def render_library_hub_page() -> None:
    from app.supermodules.hubs import render_library_hub

    render_library_hub()


def render_system_diagnostics_page() -> None:
    from app.shell.system import render_system_page

    render_system_page()


# La función de cada página (la tabla de páginas, con su espacio y su título, vive en `app/shell/spaces.py`).
_RENDERERS = {
    "inicio": render_home_page, "ruta": render_route_page, "quiz": render_practice_quiz_page,
    "caso-ciego": render_practice_blind_case_page, "desafio-ecg": render_practice_ecg_challenge_page,
    "caso-guiado": render_practice_guided_case_page, "cuestionarios": render_practice_lab_quizzes_page,
    "casos-simulador": render_practice_simulator_cases_page, "what-if": render_practice_what_if_page,
    "detective": render_practice_detective_page, "mi-sesion": render_practice_session_learning_page,
    "paciente": render_patient_hub_page, "gemelo": render_twin_shell_page, "pacientes": render_patient_pipeline_page,
    "comparar": render_compare_patients_page, "modelo-3d": render_model3d_page,
    "laboratorios": render_labs_hub_page, "ecg": render_ecg_lab_page, "multisensor": render_multisensor_page,
    "respiratorio": render_respiratory_lab_page, "eeg": render_eeg_neuro_lab_page, "emg": render_emg_page,
    "hrv": render_hrv_page, "biomarcadores": render_biomarkers_retired_page, "calculadoras": render_calculators_page,
    "biblioteca": render_library_hub_page, "temas": render_learn_topics_page, "teoria": render_learn_theory_page,
    "referencias": render_learn_references_page, "ecg-3d": render_learn_ecg3d_page,
    "bibliografia": render_learn_bibliography_page, "pregunta": render_learn_ask_page,
    "ajustes": render_settings_and_version_page, "sistema": render_system_diagnostics_page,
    # Textos legales (2026-11-17, `app/utils/legal.py`; originales y ajustes en docs/legal/textos_legales.md).
    "terminos": legal.render_terms_page, "privacidad": legal.render_privacy_page,
}


def _page_specs() -> list:
    """(espacio, url_path, título, ícono, función), en el orden de `spaces.PAGES`. Sin ícono en `st.Page` (manual de
    marca v1.1: sin emoji ni librerías genéricas de íconos); los íconos dibujados del kit los pone el CSS de
    `inject_global_theme` en el menú. Solo los siete espacios se ven en el menú."""
    return [(spaces.SPACE_TITLE[space], url, title, None, _RENDERERS[url]) for space, url, title in spaces.PAGES]


# url_path de cada página -> url_path de su espacio («cada url_path actual redirige a su nuevo lugar»).
DESTINATION_OF = dict(spaces.SPACE_OF)


def _render_where_it_lives(url: str, pages: dict) -> None:
    """Una página fuera del menú dice en qué destino vive, con un enlace de vuelta (T5)."""
    dest = DESTINATION_OF.get(url)
    if dest is None or is_destination(url):
        return
    st.page_link(pages[dest], label=f"{i18n.t(dict(DESTINATIONS)[dest])} › {pages[url].title}")


def main() -> None:
    init_state()
    i18n.init_language()                  # español por defecto; inglés con el selector o con ?lang=en
    inject_global_theme()
    start = st.session_state.get(nav.START_PAGE, "inicio")
    pages, sections, menu = {}, {}, []
    for section, url, title, icon, render in _page_specs():
        page = st.Page(render, title=i18n.t(title), icon=icon, url_path=url, default=(url == start),
                       visibility="visible" if is_destination(url) else "hidden")
        pages[url], sections[url] = page, section
        menu.append(page)
    nav.register(pages, sections)
    # Esquina superior del menú: el logo de Biocore del kit v2 y, con el menú contraído, su isotipo (identidad v2,
    # decisión de Luis «Quitarlo»: sin OmniCore en la app; del 2026-11-18 al 2026-12-23 iba el de OmniCore).
    st.logo(os.path.join(ROOT_DIR, "app", "static", "marca", "logos", "biocore-logo.svg"),
            icon_image=os.path.join(ROOT_DIR, "app", "static", "marca", "logos", "biocore-isotipo.svg"),
            size="large")
    # Identidad v2 (2026-12-24, decisión de Luis «Con los 4 sistemas»): `st.navigation` registra las 36 páginas sin
    # dibujar su menú, y el menú propio (`app/shell/menu.py`) enlaza los siete espacios y, bajo Laboratorios, los cuatro
    # sistemas; marca el espacio (y el sistema) de la página abierta, también de las que no están en el menú.
    current = st.navigation(menu, position="hidden")
    shell_menu.render_menu(current.url_path or start)
    # Pie del menú (2026-12-09): buscar, el estado de la IA y el idioma, juntos y debajo de la navegación.
    tools = st.sidebar.container(key="bc_sidebar_tools")
    render_palette_trigger(current.url_path or start, tools)      # Ctrl/Cmd + K (Foundation Release, 2026-12-07)
    render_sidebar_status(tools)
    i18n.render_language_selector(tools)
    # El encabezado de módulo pone el ícono dibujado de esta página (el del menú; cierre de la Fase 1, sin emoji).
    st.session_state[CURRENT_PAGE_KEY] = current.url_path or start
    with st.container(key=CONTENT_KEY):        # pulido profesional (Parte B): ancho máximo y medida de párrafo
        # Aviso clínico y educativo (2026-11-17): al iniciar la sesión y al entrar a una página que carga un caso
        # clínico, la página no se dibuja hasta marcar la casilla (`legal.clickwrap_pending`).
        if legal.clickwrap_pending(current.url_path):
            legal.render_clickwrap(current.url_path)
        else:
            # En inglés: qué sigue en español y por qué. La página por defecto tiene url_path "" (Streamlit).
            i18n.render_page_notice(current.url_path or start)
            _render_where_it_lives(current.url_path or start, pages)
            # La barra de contexto va arriba pero se llena DESPUÉS de la página: así dice el paciente tal como quedó (el
            # gemelo lo crea al abrirse; un laboratorio lo actualiza al guardar), no como estaba antes de dibujarla.
            context_slot = context_bar.open_slot(current.url_path or start)    # en todas menos Hoy y la Ruta
            try:
                current.run()
            finally:
                if context_slot is not None:
                    context_bar.fill(context_slot)
        legal.render_legal_footer()
        app_version.render_stale_warning()    # solo si el código cambió después de arrancar el proceso


if __name__ == '__main__':
    main()
