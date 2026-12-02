"""
Streamlit utilities and helpers for Biomedical Signal Platform.

Provides:
- Signal generation and caching
- Import wrappers with fallbacks
- Visualization helpers
- Error handling utilities
"""

from __future__ import annotations

import os
import time
import sys
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import streamlit as st

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


# ============================================================================
# SAFE IMPORTS WITH FALLBACKS
# ============================================================================

def safe_import_plotly():
    """Import plotly with graceful fallback."""
    try:
        import plotly.graph_objects as go
        import plotly.subplots as sp
        return go, sp, True
    except ImportError:
        st.warning("⚠️ Plotly not installed. Install with: pip install plotly")
        return None, None, False


# `render_sidebar_navigation()` retirada (2026-08-20, Capa 2 Fase 2.1,
# cierre) -- vestigio de la arquitectura Streamlit multipágina anterior:
# 13 enlaces `localhost:8501/NombrePágina` que no resuelven a nada en la
# arquitectura actual (un solo script, navegación por `session_state`, sin
# directorio `app/pages/` vivo). Confirmado por AppTest que renderizaba de
# verdad en el sidebar de ECG-12/EEG Neuro Lab/Respiratory Lab, apilado
# debajo de la navegación real -- una trampa de UX activa: al hacer clic,
# el usuario perdía su `session_state` y volvía a la app en blanco, no una
# simple redundancia inofensiva. El sidebar real (`app/main.py`, por
# `session_state`) nunca dependió de este widget. Ver CHANGELOG.md.
    st.sidebar.markdown("---")
    st.sidebar.markdown("Usa estos enlaces para cambiar rápidamente entre páginas y secciones del panel.")


def safe_import_ecg_modules():
    """Import ECG analysis modules with error handling."""
    ECGAnalyzer = None
    create_clinical_ecg_figure = None
    load_mitbih_record = None
    get_mitbih_records = None

    try:
        from clinical.ecg_analyzer import ECGAnalyzer
    except ImportError as e:
        st.warning(f"⚠️ ECG analysis engine not available: {e}")

    try:
        from visualization.medical.plotly_clinical import create_clinical_ecg_figure
    except ImportError as e:
        st.warning(f"⚠️ Clinical ECG plot module not available: {e}")

    try:
        from signals.loaders import load_mitbih_record, get_mitbih_records
    except ImportError as e:
        st.warning(f"⚠️ MIT-BIH loader import failed: {e}")
        try:
            import signals.loaders.wfdb_loader as wfdb_loader
            load_mitbih_record = wfdb_loader.load_mitbih_record
            get_mitbih_records = wfdb_loader.get_mitbih_records
            st.info("Usando loader MIT-BIH alternativo desde signals.loaders.wfdb_loader")
        except Exception as fallback_exc:
            st.warning(f"⚠️ Fallback MIT-BIH loader no disponible: {fallback_exc}")

    ecg_ok = bool(load_mitbih_record and get_mitbih_records)
    return ECGAnalyzer, create_clinical_ecg_figure, load_mitbih_record, get_mitbih_records, ecg_ok


def safe_import_src_modules():
    """Import source platform modules with safe fallback."""
    try:
        from src.clinical import interpret_ecg
        from src.data import load_biomedical_signal, assess_signal_quality, validate_signal as validate_signal_src
        from src.education import create_quiz, explain_waveform, clinical_case
        from src.rural_health import LocalPatientDatabase, generate_pdf_report
        from src.signals.ecg import preprocess_ecg, extract_ecg_features
        from src.utils.config import AppConfig
        from src.signal_processing import bandpass_filter, detect_r_peaks, compute_rr_intervals
        from src.feature_extraction import compute_psd, extract_features

        return {
            'interpret_ecg': interpret_ecg,
            'load_biomedical_signal': load_biomedical_signal,
            'assess_signal_quality': assess_signal_quality,
            'validate_signal': validate_signal_src,
            'create_quiz': create_quiz,
            'explain_waveform': explain_waveform,
            'clinical_case': clinical_case,
            'LocalPatientDatabase': LocalPatientDatabase,
            'generate_pdf_report': generate_pdf_report,
            'preprocess_ecg': preprocess_ecg,
            'extract_ecg_features': extract_ecg_features,
            'AppConfig': AppConfig,
            'bandpass_filter': bandpass_filter,
            'detect_r_peaks': detect_r_peaks,
            'compute_rr_intervals': compute_rr_intervals,
            'compute_psd': compute_psd,
            'extract_features': extract_features,
        }, True
    except ImportError as e:
        st.warning(f"⚠️ Source platform modules not available: {e}")
        return {}, False



# estimate_ecg_heart_rate() retirada (Bug 2 del ECG, 2026-09-26, ver
# CHANGELOG.md) -- detector de máximos locales sin distancia mínima ni
# discriminación de altura entre picos. Confirmado por ejecución contra
# DynamicECGGenerator (ya corregido, Bugs 1+3): cuenta el par R+T del MISMO
# latido como dos latidos separados (hr real=100 -> 201bpm medido), satura
# en 220bpm desde hr real~140 en adelante. Persistía incluso sobre una señal
# con período/morfología ya corregidos -- bug propio del detector, no del
# generador que lo alimentaba. Reemplazada en TODAS sus fuentes (demo Y
# señal real: MIT-BIH/PTB-XL/CSV/hardware, `render_ecg_monitor_page()`) por
# `ECGAnalyzer.detect_r_peaks_tkeo()` -- el mismo motor TKEO (banda 5-15Hz +
# energía Teager-Kaiser + refractario, 6 rondas de validación con el
# experto) que ya usaba el resto del pipeline clínico. Error medido en vivo
# contra hr conocido: 0.00-0.12bpm en 40-200bpm (ver
# tests/test_ecg_hr_detector_consolidation.py). Sin detección fiable
# (<2 picos), el llamador declara "no disponible" -- nunca un número de
# relleno.


def estimate_respiration_rate(signal: np.ndarray, fs: float) -> float:
    signal = np.asarray(signal, dtype=float)
    if signal.size < fs:
        return 0.0
    kernel = max(1, int(fs * 0.3))
    smoothed = np.convolve(signal, np.ones(kernel) / kernel, mode='same')
    threshold = np.mean(smoothed)
    crossings = np.where((smoothed[:-1] <= threshold) & (smoothed[1:] > threshold))[0]
    n_cycles = len(crossings) / 2.0 if len(crossings) >= 2 else 0.0
    duration_s = len(signal) / fs
    return float(np.clip((n_cycles / duration_s) * 60.0, 0, 60))


def validate_time_window(start: float, end: float) -> Tuple[float, float]:
    if start < 0:
        start = 0.0
    if end <= start:
        end = start + 1.0
    return start, end


# ============================================================================
# SIGNAL GENERATION AND CACHING
# ============================================================================

# generate_demo_ecg_signal() retirada (Fase 5B, 2026-08-30, ver
# CHANGELOG.md) -- reemplazada por DynamicECGGenerator (McSharry et al.
# 2003, oscilador de fase + gaussianas + restitución QT de Bazett),
# `src/signals/ecg/dynamic_ecg_generator.py`. Esta función tenía 3 bugs
# confirmados por ejecución: ignoraba el `hr` pedido (QRS con ciclo fijo
# `t % 1`, `hr_rad` calculado y nunca usado), su HR se medía con un
# detector saturado en 220bpm, y su QRS no toleraba período variable.
# Confirmado por grep antes de retirar: cero llamadores vivos (los 3
# consumidores -- ECG Monitor modo demo, Multisensor Fusion Lab Clínica y
# Vista Simulación -- migrados a DynamicECGGenerator en la misma tanda).



# ============================================================================
# VISUALIZATION HELPERS
# ============================================================================

def plot_signal_matplotlib(signal: np.ndarray, fs: float = 250, title: str = "Signal", unit: str = "mV"):
    """Fallback visualization using Matplotlib (when Plotly unavailable)."""
    try:
        import matplotlib.pyplot as plt
        
        fig, ax = plt.subplots(figsize=(12, 3))
        time = np.arange(len(signal)) / fs
        ax.plot(time, signal, 'b-', linewidth=1)
        ax.set_xlabel('Time (s)')
        ax.set_ylabel(f'Amplitude ({unit})')
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        
        st.pyplot(fig)
    except ImportError:
        st.error("❌ Neither Plotly nor Matplotlib available")


def plot_clinical_ecg_safe(signal: np.ndarray, fs: float, r_peaks: Optional[np.ndarray] = None):
    """Safely plot clinical ECG with fallback."""
    go, sp, plotly_ok = safe_import_plotly()
    
    if plotly_ok:
        try:
            from visualization.medical.plotly_clinical import create_clinical_ecg_figure
            
            fig = create_clinical_ecg_figure(signal, fs, r_peaks=r_peaks)
            st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
            st.warning(f"⚠️ Plotly rendering failed: {e}")
            plot_signal_matplotlib(signal, fs, title="ECG Signal (Matplotlib Fallback)")
    else:
        plot_signal_matplotlib(signal, fs, title="ECG Signal (Matplotlib Fallback)")


# ============================================================================
# ERROR HANDLING
# ============================================================================

def display_error_message(error: Exception, context: str = ""):
    """Display formatted error message."""
    st.error(f"❌ Error in {context}: {str(error)}")


def display_info_message(message: str, icon: str = "ℹ️"):
    """Display formatted info message."""
    st.info(f"{icon} {message}")


def display_success_message(message: str, icon: str = "✅"):
    """Display formatted success message."""
    st.success(f"{icon} {message}")


def display_warning_message(message: str, icon: str = "⚠️"):
    """Display formatted warning message."""
    st.warning(f"{icon} {message}")


# ============================================================================
# SESSION STATE HELPERS
# ============================================================================

def init_session_state_key(key: str, default_value: Any = None):
    """Initialize session state key if not exists."""
    if key not in st.session_state:
        st.session_state[key] = default_value


def cache_signal_in_session(key: str, signal: np.ndarray):
    """Cache signal in session state."""
    st.session_state[key] = signal


def get_cached_signal(key: str) -> Optional[np.ndarray]:
    """Get cached signal from session state."""
    return st.session_state.get(key)


# ============================================================================
# COGNITIVE EXPLORATION HELPERS
# ============================================================================


# ============================================================================
# DATA VALIDATION
# ============================================================================

def validate_signal(signal: np.ndarray, min_length: int = 100, max_length: int = 1000000) -> Tuple[bool, str]:
    """
    Validate signal integrity.
    
    Returns
    -------
    is_valid : bool
        Whether signal is valid
    message : str
        Validation message
    """
    if signal is None:
        return False, "Signal is None"
    
    if len(signal) < min_length:
        return False, f"Signal too short: {len(signal)} < {min_length} samples"
    
    if len(signal) > max_length:
        return False, f"Signal too long: {len(signal)} > {max_length} samples"
    
    if np.isnan(signal).any():
        return False, f"Signal contains {np.isnan(signal).sum()} NaN values"
    
    if np.isinf(signal).any():
        return False, "Signal contains infinite values"
    
    return True, "Signal valid"


# ============================================================================
# PAGE LAYOUT HELPERS
# ============================================================================

def create_metric_row(metrics: Dict[str, Tuple[str, str]], columns: int = 4):
    """Create a row of metrics."""
    cols = st.columns(columns)
    for idx, (label, (value, unit)) in enumerate(metrics.items()):
        with cols[idx % columns]:
            st.metric(label, value, unit)


def create_section(title: str, level: int = 2):
    """Create a formatted section."""
    if level == 1:
        st.markdown(f"# {title}")
    elif level == 2:
        st.markdown(f"## {title}")
    elif level == 3:
        st.markdown(f"### {title}")
    else:
        st.markdown(f"#### {title}")


def create_two_column_layout(left_weight: float = 1.0, right_weight: float = 3.0):
    """Create a two-column layout."""
    return st.columns([left_weight, right_weight])


# ============================================================================
# PERFORMANCE HELPERS
# ============================================================================

@st.cache_resource
def get_analyzer_singleton():
    """Get ECGAnalyzer singleton (cached resource)."""
    try:
        from clinical.ecg_analyzer import ECGAnalyzer
        return ECGAnalyzer(fs=250)
    except ImportError:
        return None


@st.cache_data(ttl=3600)
def cache_mitbih_record_list():
    """Cache MIT-BIH record list."""
    try:
        from signals.loaders import get_mitbih_records
        return get_mitbih_records()
    except ImportError:
        return []
