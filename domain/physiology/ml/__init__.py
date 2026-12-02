"""
Tanda 4 (2026-07-04) — Puentes entre el UPS y modelos de puntaje y clasificación
(pesos fijos y reglas por umbral; ninguno se entrena -- corrección 2026-11-05, Art. I) que
antes vivían huérfanos (alcanzables solo con datos de paciente hardcodeados
en app/pages_legacy/4_👥_Patients.py, ya archivado).

Mismo espíritu que `domain/physiology/narrator/`: leen el UPS (nunca lo
reescriben), nunca inventan un valor que el UPS no tenga.
"""

# Validación de simulaciones (2026-12-02, decisión de Luis): se borraron el ECG sintético del gemelo
# (`ecg_signal_source`), la lectura por umbrales (`ecg_classification`) y el vector del índice de riesgo de pesos fijos
# (`risk_context`): ninguno tenía validación publicada. Queda `arrhythmia_evaluation` (clasificador evaluado con
# MIT-BIH, con su ficha).
__all__: list = []
