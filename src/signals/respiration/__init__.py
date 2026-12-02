"""Señal respiratoria: preprocesamiento y conteo de respiraciones.

Validación de simulaciones (2026-12-02): se borraron el generador respiratorio de BIOCORE y el detector calibrado con
él (`respiratory_generator.py`, `respiratory_analyzer.py`): el generador no implementaba un modelo publicado y validado.
La FR de un registro real sale de `breath_count.count_orig` (Schäfer y Kratky 2008, como lo implementó Charlton 2016).
"""
from .preprocessing import preprocess_respiration
from .breath_count import BreathCount, count_orig

__all__ = ['preprocess_respiration', 'BreathCount', 'count_orig']
