# 04 · Inventario de validación: qué simulación se queda y cuál se retira

**2026-12-02, rama `validacion-simulaciones`.** Pedido de Luis: «quiero que todo lo heurístico y simulado sea retirado a menos que tenga validación (por ejemplo, los ECG); para ello busca valores y propuestas en PubMed».

Decisiones de Luis del mismo día:

- **Criterio:** una simulación se queda solo si implementa un **modelo publicado y validado**, es decir, revisado por pares y comparado con datos reales, y lleva una prueba contra sus cifras publicadas.
- **Retirar:** si la búsqueda en PubMed no encuentra pruebas de esa validación, **se borra el código**.
- **Escenarios:** se quedan solo los escenarios con cita. Hay que buscar más escenarios con cita e implementarlos en el gemelo.
- **Después:** Fase 1 (contratos).

Las búsquedas se hicieron en PubMed el 2026-12-02. Cada fila dice el PMID y el DOI del modelo que la sostiene, o «sin evidencia» si la búsqueda no encontró un modelo validado que el código implemente.

## 1. Generadores de señal

| Generador | Dónde se usa | Evidencia (PubMed) | Veredicto |
|---|---|---|---|
| ECG dinámico (`src/signals/ecg/dynamic_ecg_generator.py`) | ECG Monitoreo, estación de la Ruta, caso del paciente activo | McSharry PE, Clifford GD, Tarassenko L, Smith LA. *IEEE Trans Biomed Eng* 2003;50(3):289–94. PMID 12669985, [doi:10.1109/TBME.2003.808805](https://doi.org/10.1109/TBME.2003.808805). El modelo reproduce la variación latido a latido del ECG humano y el espectro de RR. | **Se queda.** Falta una prueba que fije sus parámetros contra la tabla del artículo. |
| Serie RR de la variabilidad cardiaca (`app/instruments/hrv.py`, la del modelo de McSharry) | Variabilidad cardiaca, Ruta Integración | El mismo artículo: el operador fija la media, la desviación y el espectro (ondas de Mayer y arritmia respiratoria). | **Se queda**, con la misma prueba. |
| ECG de 12 derivaciones (`src/signals/ecg/twelve_lead_synth.py`), propio | 12 Derivaciones, Desafío ECG, los dos casos guiados firmados | El modelo publicado más cercano es Clifford GD, Nemati S, Sameni R. *Physiol Meas* 2010;31(5):595–609. PMID 20308774, [doi:10.1088/0967-3334/31/5/001](https://doi.org/10.1088/0967-3334/31/5/001). Genera un dipolo con núcleos gaussianos ajustados a vectocardiogramas reales y ritmos anormales, **pero no infartos ni bloqueos de rama**. El generador de BIOCORE no implementa ese modelo. | **Retirado el 2026-12-02 (tanda R5).** Lo sustituyen 13 registros reales de PTB-XL 1.0.3 (Wagner 2020, PMID 32451379, [doi:10.1038/s41597-020-0495-6](https://doi.org/10.1038/s41597-020-0495-6); CC BY 4.0), uno por declaración de cardiólogo, comprobados con el SHA256SUMS de la versión 1.0.3, más PTB s0010_re. Los dos casos guiados pasan a PTB-XL 532 y 11944 (versión 2, pendiente de firma). |
| Analizador de 12 derivaciones (`twelve_lead_measure.py`): delineación con umbrales técnicos propios | 12 Derivaciones, casos guiados | Solo se había probado contra el trazado sintético. **Validación nueva** (`tools/validate_twelve_lead_ptbxl.py`, 438 registros de PTB-XL, comparados con las lecturas de cardiólogos): bloqueo de rama izquierda en 23 de 40 y derecha en 15 de 40 (0 de 40 en ECG normales); HVI 33 de 40 (4 de 40 en normales); elevación del ST en 5 de 17 infartos inferiores, 19 de 34 anteroseptales y 7 de 8 anterolaterales (0 en normales); QTc prolongado 25 de 40 QT largos. En los ECG normales el PR medido pasó de 200 ms en 11 de 40 y el QTc quedó en ≤ 390 ms en 19 de 40. | **Se queda con su validación a la vista:** cada hallazgo muestra su acierto. **Se retiran dos juicios:** bloqueo AV de primer grado y QT corto (la medida queda, el juicio no). |
| ECG de 12 derivaciones viejo (`twelve_lead_generator.py`) y la cadena del clasificador del gemelo (`domain/physiology/ml/ecg_signal_source.py`, `ecg_classification.py`) | Solo el clasificador del gemelo, oculto desde el 2026-11-16 | Sin evidencia. | **Se retira.** |
| Patrones avanzados (`advanced_patterns.py`) | Ninguna página; solo una prueba | Sin evidencia. | **Se retira.** |
| Casos clínicos sintéticos (`src/clinical/case_database.py`, `src/signal_generator.py`) | ECG Monitoreo → «Caso clínico (61)» | Los casos de MIT-BIH son reales; los demás (FA, extrasístoles, TV, FV, bloqueos, STEMI…) salen de generadores propios sin evidencia. | **Retirados el 2026-12-02 (tanda R4a):** la fuente «Caso clínico (61 disponibles)» y `case_database.py`. Los 61 eran sintéticos; los registros reales siguen por las fuentes MIT-BIH y PTB-XL. |
| EEG por mezcla de bandas (`src/signals/eeg/eeg_generator.py`) | EEG, estación Cerebro (y la regla BAR de la Ruta) | El generador suma senos por banda; no implementa ningún modelo publicado. El modelo validado más usado es el de masas neuronales de Jansen BH, Rit VG. *Biol Cybern* 1995;73(4):357–66. PMID 7578475, [doi:10.1007/BF00199471](https://doi.org/10.1007/BF00199471): reproduce el alfa y el beta y su distribución. | **Retirado de la app el 2026-12-02 (tanda R3b).** La fuente es el EEG real CAP n16 (no se guarda en el gemelo) y los equipos en vivo. El archivo del generador sigue solo para el simulador de práctica del EEG en vivo, que se retira con los equipos. Implementar Jansen-Rit queda propuesto (§5). |
| Eventos inyectados del EEG (imaginación motora, *engagement*) | EEG, panel de ERD mu | Sin evidencia de que la inyección reproduzca datos reales. | **Retirados el 2026-12-02 (tanda R3b):** los paneles y sus patrones. Los detectores (métodos citados) siguen. |
| EMG de práctica (`generate_demo_emg_signal`: envolvente × ruido blanco) | EMG, estación Músculo | Sin evidencia. El modelo validado es Fuglevand AJ, Winter DA, Patla AE. *J Neurophysiol* 1993;70(6):2470–88. PMID 8120594, [doi:10.1152/jn.1993.70.6.2470](https://doi.org/10.1152/jn.1993.70.6.2470): 120 unidades motoras, comparado con relaciones EMG-fuerza experimentales. | **Retirado el 2026-12-02 (tanda R3c).** **Implementado el modelo de Fuglevand (tanda R7)** desde el PDF que entregó Luis: reclutamiento, descarga y fuerza, comprobados contra las cifras del artículo (límites de reclutamiento 46.9 % y 74.6 %, 85 % de la fuerza a tasa normalizada 1.0, sacudida/tétanos 0.11). No da EMG de superficie (necesita Fuglevand 1992). Sigue sin haber un registro real de EMG. |
| Respiración (`src/signals/respiration/respiratory_generator.py`) y su modelo de SpO₂ | Respiración, estación Respiración, golden tests del detector | La búsqueda no encontró un modelo validado de la onda respiratoria que el generador implemente. Sus tasas de SpO₂ (Howarth 2026, Kwon 2020) son cifras citadas dentro de un modelo propio. | **Retirado el 2026-12-02 (tanda R3a).** Lo sustituye el registro real drive02 con la FR contada por Count-orig (Schäfer y Kratky 2008, PMID 18188703, [doi:10.1007/s10439-007-9428-1](https://doi.org/10.1007/s10439-007-9428-1); Charlton 2016, PMID 27027672, [doi:10.1088/0967-3334/37/4/610](https://doi.org/10.1088/0967-3334/37/4/610)). El detector calibrado con el generador se borró con él. |
| Simuladores de práctica de los equipos (`hardware/biosensors/simulator.py`, `hardware/eeg_live/simulator.py`, la placa ECG simulada) | Tutoriales «en vivo» (modo práctica) | Sin evidencia: imitan un flujo de datos, no fisiología. | **Retirados de la app el 2026-12-03 (tanda R9)**, junto con el tablero sintético de BrainFlow y el EEG por mezcla de bandas (`eeg_generator.py`). Las pruebas usan sus copias en `tests/` (`fake_*.py`). |

## 2. Modelos fisiológicos y escenarios

| Modelo | Dónde se usa | Evidencia (PubMed) | Veredicto |
|---|---|---|---|
| Lazo cerrado hemodinámico (`domain/physiology/hemodynamics/`): Windkessel RCR, barorreflejo proporcional propio, Frank-Starling, techo diastólico, capacitancia venosa | ¿Qué pasa si…?, Detective (PA), cierre de Integración, sepsis del gemelo | El Windkessel de tres elementos está revisado en Westerhof N, Lankhaar JW, Westerhof BE. *Med Biol Eng Comput* 2009;47(2):131–41. PMID 18543011, [doi:10.1007/s11517-008-0359-2](https://doi.org/10.1007/s11517-008-0359-2). El lazo completo es propio y no está validado. El modelo de lazo cerrado validado con experimentos es Ursino M. *Am J Physiol* 1998;275(5):H1733–47. PMID 9815081, [doi:10.1152/ajpheart.1998.275.5.H1733](https://doi.org/10.1152/ajpheart.1998.275.5.H1733). | **Se retiran la PA y el gasto cardiaco calculados por el lazo propio.** Implementar el modelo de Ursino con sus parámetros publicados queda propuesto (§5). |
| Organismo del gemelo (`DigitalTwinOrganism`) | Gemelo | No simula nada: solo calcula los puntos NEWS2 [RCP 2017] y la razón FC:FR a partir de lo que recibe. | **Se queda.** |
| Escenarios (`app/engines/simulation_engine.py`; eran 15) | Gemelo, Ruta, Detective, casos | Casi todas las magnitudes están marcadas `PENDING_VALIDATION` en el propio código. Solo algunos valores llevan cita (umbrales de la sepsis, SpO₂ de la EPOC exacerbada, nadir y bradicardia del evento apneico). | **Rehechos el 2026-12-02 (tanda R6, decisión de Luis «Estados citados»).** Quedan 11 escenarios, cada uno con uno o dos estados publicados y sin trayectoria inventada: sano e hipoxia (Halliwill 2003, PMID 12897165), infección, sepsis y choque séptico (Wolfertz 2022, PMID 36325382), exacerbación de EPOC (Flattet 2017, PMID 28203070), apnea obstructiva grave (Bouloukaki 2025, PMID 40077040), hipertensión (solo referencias de presión) y cuatro arritmias con la FC medida en PTB-XL. Retirados ejercicio, estrés, ansiedad, fatiga y convulsión (sin cifras con fuente) y el «HRV». Detalle en `05_ESCENARIOS_CITADOS.md`. |

## 3. Registros reales disponibles sin red en este entorno

PhysioNet no responde desde el contenedor. El repositorio público de `wfdb-python` (MIT-LCP, en GitHub) trae copias de registros de PhysioNet:

| Registro | Canales | Uso propuesto |
|---|---|---|
| `drive02` (Stress Recognition in Automobile Drivers) | ECG, frecuencia cardiaca, GSR del pie, respiración (31 Hz), unos 84 min | Respiración real |
| `03700181` | ECG (MCL1), presión arterial invasiva, respiración (125 Hz) | Respiración y presión arterial reales |
| `a103l` (PhysioNet/CinC 2015) | ECG II y V, pletismografía (250 Hz) | Pulso por luz real |
| `12726` (mesa basculante) | Presión arterial, ECG y ángulo de la mesa (250 Hz) | Respuesta real de la presión a un cambio de postura |
| `100` (MIT-BIH), `s0010_re` (PTB), `n16` (CAP) | — | Ya están en el repositorio o en sus pruebas |

**Antes de copiarlos:** hay que confirmar la licencia de cada base en PhysioNet (la mayoría es ODC-By 1.0) y anotarla en `THIRD_PARTY_NOTICES.md` con su cita.

## 4. Orden de ejecución

Primero va lo que menos depende de otras cosas. Cada paso lleva su suite y su commit.

1. **Código muerto y generadores sin uso en pantalla:** el ECG de 12 derivaciones viejo y el clasificador del gemelo, los patrones avanzados, y los módulos sin uso de `01_DEPENDENCY_MAP.md` §3.
2. **Registros reales:** copiarlos con su licencia, con un lector único (`data/reference_signals/`, como PTB s0010 y CAP n16).
3. **Respiración, EEG y EMG con señal real**, y retiro de sus generadores. El EMG pasa al modelo de Fuglevand.
4. **12 derivaciones y casos guiados:** hecho el 2026-12-02 (tanda R5) con 13 registros de PTB-XL; los dos casos guiados esperan la firma de su versión 2.
5. **Escenarios con cita:** retiro de lo que no la tenga, más escenarios nuevos de cohortes publicadas.
6. **Hemodinámica:** retiro del lazo propio: hecho el 2026-12-03 en la app (tanda R11); el código de `domain/` espera a Ursino 1998, cuyo PDF se pidió.

## 4b. Redes bayesianas (búsqueda del 2026-12-03)

Decisión de Luis: «Buscar una red publicada»; si no la hay con cifras legibles, no se construye. Búsquedas en PubMed («Bayesian network» con sepsis, cardiac, respiratory, ECG, physiological, intensive care, monitoring, hemodynamic, oxygenation, arrhythmia) y en Consensus. Resultado:

| Candidata | Qué es | Por qué no sirve |
|---|---|---|
| Metaanálisis «Bayesian network» (la mayoría de los resultados) | Comparación de tratamientos | No es una red bayesiana de variables fisiológicas |
| Magrini A, et al. *Biometrical Journal* 2017 (red probabilística de enfermedades cardiopulmonares agudas, 63 enfermedades, 167 hallazgos) | Estructura de expertos y parámetros bayesianos actualizados con registros hospitalarios | Las tablas no están en el resumen y el texto completo no está abierto; diagnóstico, no fisiología |
| Ordovás JM, et al. *Comput Methods Programs Biomed* 2023 (riesgo cardiovascular) | Factores de riesgo poblacionales | No modela fisiología; datos de exámenes laborales |
| Roberts JM, et al. EMBC 2006 («Bayesian Networks for Cardiovascular Monitoring») | Red simple del sistema cardiovascular | Congreso, sin validación externa publicada |
| Hasumi K, et al. 2026 (fatiga muscular con EMG, FC y FR) | Cuatro sujetos | Sin validación |

**Veredicto:** no se construye ninguna publicada. Decisión de Luis del 2026-12-03: «si no, crea unas que puedan ser validadas»; se construyó una red de clases de latido aprendida en DS1 y validada en DS2 de MIT-BIH (`src/ml/beat_bayes_net.py`, tanda R10, cifras en `docs/validation/arrhythmia_classifier/`).

## 5. Propuestas con modelo validado (para después)

- **EEG:** masas neuronales de Jansen-Rit (PMID 7578475), con la prueba de que sus parámetros publicados dan alfa cerca de 10 Hz.
- **Lazo cardiovascular:** Ursino 1998 (PMID 9815081), con la prueba de su respuesta publicada al estímulo del seno carotídeo.
- **ECG de 12 derivaciones:** el dipolo de Clifford 2010 (PMID 20308774) para ritmos; los infartos y bloqueos solo con registros reales.
