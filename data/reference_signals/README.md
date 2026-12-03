# Registros reales de referencia (PhysioNet)

## `ptb_s0010.npz`

Ground truth del vectocardiograma de "Crea tu modelo 3D": las derivaciones de
Frank (vx, vy, vz) se grabaron a la vez que las 12 estándar, así que sirven
para comprobar la reconstrucción de Kors.

- **Registro**: PTB Diagnostic ECG Database, s0010_re (mujer, 81 años, infarto
  agudo inferolateral).
- **Qué se guarda**: 20 s de las 12 derivaciones + Frank, remuestreados de 1000
  a 500 Hz y cuantizados a int16 con el paso guardado en `meta.step`.
- **Cita**: Bousseljot R, Kreiseler D, Schnabel A. Nutzung der EKG-
  Signaldatenbank CARDIODAT der PTB über das Internet. *Biomed Tech*
  1995;40(S1):317. doi:10.13026/C28C71. PhysioNet: Goldberger AL, et al.
  *Circulation* 2000;101(23):e215-e220.
- **Licencia**: Open Data Commons Attribution License v1.0 (ODC-By 1.0),
  https://opendatacommons.org/licenses/by/1-0/.
- **Verificado** (auditoría 2026-10-22): II, V2, VX y VZ idénticos al original
  de PhysioNet tras el mismo remuestreo (r = 1.0000).
- Generado con `tools/build_reference_signals.py`.

## `cap_n16.npz` (Tanda 2D, 2026-10-24)

EEG real del mapa sobre la cabeza de "Crea tu modelo 3D".

- **Registro**: CAP Sleep Database, n16 (control sano). 5 derivaciones
  bipolares del lado derecho (Fp2-F4, F4-C4, C4-P4, P4-O2, C4-A1).
- **Qué se guarda**: 30 s (660–690 s del registro) a 100 Hz, int16 con el paso
  en `meta.step`.
- **Cómo se eligió el tramo**: por su contenido de alfa. Es la ventana con la
  mayor potencia alfa relativa en P4-O2 de los primeros 40 min, **no** se eligió
  por el hipnograma. Por eso que la alfa domine en ese tramo es el criterio de
  selección, no un hallazgo.
- **Comprobación aparte**: después de elegir el tramo se cotejó con el
  hipnograma de la base (`n16.txt`, inicio del EDF 22:34:47). 660–690 s cae en una
  época puntuada W (vigilia), y la primera época de sueño empieza a los 870 s.
  Que la persona estuviera relajada o con los ojos cerrados no consta.
- **Cita**: Terzano MG, et al. Atlas, rules, and recording techniques for the
  scoring of cyclic alternating pattern (CAP) in human sleep. *Sleep Med*
  2001;2(6):537-553. PhysioNet: Goldberger AL, et al. *Circulation*
  2000;101(23):e215-e220.
- **Licencia**: ODC-By 1.0.
- **Metadatos corregidos**: el aporte decía "tramo de vigilia tranquila". Se
  reescribieron solo `meta.detail` y `meta.hypnogram_check`; la señal es
  idéntica bit a bit a la del aporte.

## `drive02_resp.npz` (validación de simulaciones, 2026-12-02)

Respiración real del laboratorio respiratorio y de la estación «Mide» de la Ruta Respiración. Sustituye al
generador respiratorio de BIOCORE, que se borró (no implementaba un modelo publicado y validado).

- **Registro**: Stress Recognition in Automobile Drivers, drive02, canal RESP (copia del repositorio `wfdb-python`
  de MIT-LCP, `sample-data/`).
- **Qué se guarda**: 300 s (1200–1500 s del registro) a 31 muestras/s (2 muestras por cuadro de 15.5 Hz), la
  frecuencia original, sin filtrar; int16 con el paso en `meta.step`.
- **Cómo se eligió el tramo**: sin mirar su frecuencia respiratoria. No consta en qué parte del recorrido está.
- **Cita**: Healey JA, Picard RW. Detecting stress during real-world driving tasks using physiological sensors.
  *IEEE Trans Intell Transp Syst* 2005;6(2):156-166. PhysioNet: Goldberger AL, et al. *Circulation*
  2000;101(23):e215-e220.
- **Licencia**: ODC-By 1.0 (leída en https://physionet.org/content/drivedb/ el 2026-12-02).
- Generado con `tools/build_reference_signals.py --only drive02_resp`.

## `ptbxl_12lead.npz` (validación de simulaciones, 2026-12-02)

Los 13 registros de 12 derivaciones del laboratorio de 12 Derivaciones y de los dos casos guiados de ECG. Sustituyen
al trazado sintético de `src/signals/ecg/twelve_lead_synth.py`, que se borró (no implementaba un modelo publicado y
validado).

- **Registros**: PTB-XL 1.0.3, uno por declaración de cardiólogo (normal, taquicardia y bradicardia sinusales,
  infarto inferior, anteroseptal y anterolateral en estadio I, bloqueos completos de rama derecha e izquierda, HVI,
  fibrilación y flutter auriculares, WPW y QT largo).
- **Cómo se eligió cada uno** (`tools/build_ptbxl_references.py`, regla fija, sin mirar el trazado): validados por una
  persona, sin ruido, deriva, problemas de electrodos, latidos extra ni marcapasos anotados, con la declaración pedida
  (las de ritmo por presencia; las diagnósticas con verosimilitud 100; los infartos en el estadio I); el que tiene
  menos declaraciones además de la pedida y del ritmo sinusal y, si empatan, el `ecg_id` menor.
- **Qué se guarda**: los 10 s completos a 500 muestras/s, sin filtrar ni remuestrear, en las mismas cuentas de 16 bits
  del original (1000 cuentas/mV; `meta.step` = 0.001 mV). `meta.records` guarda las declaraciones, la edad y el sexo
  de cada uno (PTB-XL anota las edades de más de 89 años como 300).
- **Verificado**: cada .hea y .dat contra su línea de `SHA256SUMS.txt` de PTB-XL 1.0.3. Los archivos se tomaron de una
  copia en GitHub (`mohit-agarwalla/fyp-hearts`, `datasets/PTB-XL/`) porque PhysioNet no se alcanza desde el entorno
  de desarrollo; las líneas de `LICENSE.txt` y `ptbxl_database.csv` de ese `SHA256SUMS.txt` coinciden con las que
  publica PhysioNet.
- **Cita**: Wagner P, Strodthoff N, Bousseljot R-D, Kreiseler D, Lunze FI, Samek W, Schaeffter T. PTB-XL, a large
  publicly available electrocardiography dataset. *Sci Data* 2020;7:154. doi:10.1038/s41597-020-0495-6.
  PhysioNet (versión 1.0.3): doi:10.13026/kfzx-aw45.
- **Licencia**: Creative Commons Attribution 4.0 International (leída en https://physionet.org/content/ptb-xl/1.0.3/
  el 2026-12-02).

## `ptbxl_12lead_validation.json` (2026-12-02)

Cuánto acierta el analizador de 12 derivaciones de BIOCORE frente a las lecturas de los cardiólogos de PTB-XL.
`tools/validate_twelve_lead_ptbxl.py` lo corre sobre los primeros 40 registros por `ecg_id` de cada una de las 13
declaraciones (438 registros; menos en las que tienen menos candidatos), con la misma regla de limpieza, y guarda por
criterio y declaración cuántas veces se cumplió, quedó sin evaluar o no se cumplió, y los percentiles de PR, QRS y QTc
medidos. No guarda ningún registro. Es una comparación con etiquetas de diagnóstico, no con mediciones de referencia
de cada intervalo. Desde la tanda R6 (escenarios citados) también mide la FC (p10, mediana y p90) de cada declaración
y de dos que la página no muestra, las taquicardias supraventriculares `SVTAC` (22 registros) y `PSVT` (15): de ahí
sale la FC de los escenarios de arritmia (`src/signals/ecg/arrhythmia_types.py`). Total: 475 registros.
