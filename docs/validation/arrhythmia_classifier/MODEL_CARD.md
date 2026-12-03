# Tarjeta del modelo: clasificación de latidos

Fecha de la evaluación: 2026-12-03. Uso: Educativo. No apto para diagnóstico ni para decisiones clínicas.

## Qué se evalúa

1. **El discriminante lineal de de Chazal 2004.** de Chazal P, O'Dwyer M, Reilly RB. Automatic classification of heartbeats using ECG morphology and heartbeat interval features. IEEE Trans Biomed Eng 2004;51(7):1196-206. doi:10.1109/TBME.2004.827359 (PMID 15248536). Código: `src/ml/dechazal2004.py`, implementado desde el PDF del artículo (filtros de la sección IV-A, rasgos de intervalos RR y morfología de intervalo fijo de la IV-D, discriminante lineal ponderado de las ecuaciones 2-6 y medidas de la tabla V).
2. **Una red bayesiana de BIOCORE.** Código: `src/ml/beat_bayes_net.py`. La estructura (qué nodo depende de cuál) es una elección de BIOCORE; las probabilidades se aprenden de los latidos de DS1 y el desempeño se mide en DS2, registros que la red no vio.

Reemplazan al clasificador LightGBM de 8 rasgos de amplitud (`biomedical/arrhythmia_classifier.py`, retirado), que entre pacientes daba F1 macro 0.30 y detectaba 0.7 % de los latidos supraventriculares.

## Datos

MIT-BIH Arrhythmia Database (PhysioNet mitdb), 360 muestras/s, dos derivaciones. Entrenamiento: DS1 (22 registros, 50977 latidos; el artículo, 51020). Evaluación: DS2 (22 registros, 49668 latidos; el artículo, 49711). Sin registros con marcapasos (102, 104, 107, 217). Verificación: los 144 archivos coinciden con SHA256SUMS.txt (cinco espejos independientes coinciden en esas sumas).

## Lo que no se reprodujo y lo que eligió BIOCORE

- La configuración IX (la que el artículo mide en DS2) necesita la segmentación de cada latido con «ecgpuwave»; BIOCORE no la tiene. Sus cifras van solo como referencia.
- El texto no da las bandas del FIR de 12 coeficientes, solo su punto de −3 dB (35 Hz): BIOCORE usa una transición de 40 Hz y mueve el borde de paso hasta que la ganancia en 35 Hz es 1/√2 (rizado de paso de ~5 %), y lo aplica centrado (media muestra de retraso).
- «El promedio de las diez RR que rodean al latido»: BIOCORE toma las 5 anteriores y las 5 siguientes.
- Latidos que entran: los de las 15 anotaciones de la tabla I con un latido antes y otro después y con sus dos ventanas dentro del registro; el RR se mide contra cualquier anotación de latido (también «!», aleteo ventricular), para no inventar pausas donde la base no marca latidos de la tabla I.

## Validación cruzada por registro en DS1 (tabla VI del artículo entre paréntesis), en %

| Configuración | Exactitud | Especificidad | Sens. S | Sens. V | Sens. F | Sens. Q |
|---|---|---|---|---|---|---|
| III | 74.4 (81.8) | 78.5 (86.5) | 38.1 (56.5) | 40.3 (39.1) | 21.5 (16.1) | 12.5 (12.5) |
| VII | 75.9 (83.0) | 80.9 (88.1) | 27.4 (30.4) | 35.2 (39.9) | 8.2 (32.1) | 0.0 (0.0) |
| XI | 78.3 (86.2) | 82.2 (91.2) | 42.9 (54.7) | 47.7 (40.0) | 13.3 (26.0) | 0.0 (0.0) |

La sensibilidad de los ventriculares queda cerca del artículo (III, VII) o por encima (XI); la exactitud y la especificidad quedan de 7 a 9 puntos por debajo del artículo. No se ajustó nada para acercarse a sus cifras.

Red bayesiana, misma validación: exactitud 77.8 %, especificidad 78.3 %, sensibilidad S 61.4 %, V 79.5 %.

## Medición final en DS2 (tabla V, «gross»), en %

| Modelo | VEB sens. | VEB VPP | VEB falsos positivos | SVEB sens. | SVEB VPP | SVEB falsos positivos |
|---|---|---|---|---|---|---|
| de Chazal, configuración XI (BIOCORE) | 62.8 | 74.9 | 1.5 | 75.5 | 20.2 | 11.4 |
| de Chazal, configuración IX (artículo; con segmentación, no reproducida) | 77.7 | 81.9 | 1.2 | 75.9 | 38.5 | 4.7 |
| Red bayesiana de BIOCORE | 89.3 | 86.7 | 0.9 | 43.2 | 9.1 | 16.6 |

Lectura: la red bayesiana detecta mejor los latidos ventriculares que las dos versiones de de Chazal; ninguna de las dos de BIOCORE llega al valor predictivo de los supraventriculares del artículo (muchos latidos normales se confunden con supraventriculares).

## Reproducir

```bash
python -m domain.physiology.ml.arrhythmia_evaluation   # lee .cache/biocore/mitdb (o BIOCORE_CACHE_DIR) y escribe results.json
```

Versiones: python 3.13.18, numpy 2.5.3, scipy 1.18.1.
