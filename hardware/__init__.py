"""Adquisición de los equipos reales: placa de ECG (`ecg_plugplay`), placas de sensores (`biosensors`), EEG en vivo
(`eeg_live`) y la sincronía entre placas (`sync`).

Los lectores viejos (`esp32_stream.py`, `emg_stream.py`, `sensor_manager.py`) se borraron el 2026-12-03: sin placa caían
en silencio a una señal inventada (`simulate_if_missing=True`) y ninguna página los usaba.
"""
