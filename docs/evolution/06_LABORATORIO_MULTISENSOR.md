# Laboratorio multisensor sincronizado: diseño (2026-12-03)

Estado: **APROBADO por Luis el 2026-12-03** («Apruebo el diseño»).

## Para qué

El Plan («BIOCORE AI: cómo convertirlo en una plataforma biomédica extraordinaria», laboratorio de hardware): conectar
varios equipos a la vez y ver sus señales **alineadas en el tiempo**, con avisos de desconexión de electrodos, pérdida de
paquetes, saturación, desincronización y calidad insuficiente. Ejemplo del Plan: en una contracción, el EMG registra la
actividad, el pulso cambia y el ECG responde; BIOCORE las muestra alineadas. Decisión de Luis del 2026-12-03:
«Laboratorio multisensor sincronizado», alineado con el reloj de la computadora.

## Lo que ya existe y se reutiliza

- Una ESP32 por sensor: EMG (MyoWare 2.0), pulso por luz (MAX30102) y temperatura (DS18B20), protocolo `BIO:`
  (`hardware/biosensors/`), un servicio por sensor (`app/supermodules/biosensors/live_service.py`, `st.cache_resource`
  por clave), y la placa de ECG AD8232 (`hardware/ecg_plugplay/`). Pueden correr a la vez.
- Cada bloque trae `seq` (índice de su primera muestra): las pérdidas ya se cuentan (`serial_backend.lost_in_transit`).
- Calidad por sensor ya medida: ECG con las banderas de electrodo suelto del AD8232; EMG «saturada», «plana», «red»;
  pulso «sin dedo», «saturada», «sin pulso», «irregular»; temperatura «arranque» y estabilidad.
- Consentimiento D1 (`legal.own_signals_consent`) antes de usar un equipo real.

## Diseño

1. **Reloj de cada placa → reloj de la computadora** (`hardware/sync/clock.py`, nuevo). Por placa se guardan pares
   (índice de muestra, hora de llegada a la computadora). Se ajusta la recta `hora = t0 + índice / fs_real` que queda
   **por debajo de todos los puntos** minimizando la distancia total (Moon, Skelly y Towsley 1999, programación lineal;
   la llegada es la hora de muestreo más un retardo no negativo). Da la deriva de cada placa (fs real frente a la que
   declara su HELLO) y su desfase.
2. **Lo que se declara (Art. I):** la dispersión del retardo sobre la recta (lo que el ajuste sí mide) se muestra como
   «dispersión de la llegada: ±x ms». **No se afirma** una exactitud de alineación: un retardo FIJO distinto entre dos
   placas (USB, búfer del sistema) no se puede ver con el reloj de la computadora (el mismo artículo: el residuo es la
   parte variable del retardo). La pantalla lo dice.
3. **Línea de tiempo común** (`hardware/sync/timeline.py`): las últimas N s de cada placa en la hora de la computadora,
   cada señal en su eje y sus unidades, sin remuestrear (cada una con su fs).
4. **Avisos** (cada uno con su texto y su procedencia): electrodo suelto (banderas del AD8232; EMG «plana» o
   «saturada»; pulso «sin dedo»), muestras perdidas (saltos de `seq`), saturación (la de cada sensor), desincronía (la
   deriva o la dispersión salen del rango que la placa sostuvo en los primeros 30 s, o una placa deja de mandar datos) y
   calidad insuficiente (los avisos que ya tiene cada sensor). Los umbrales nuevos de desincronía son de ingeniería, se
   rotulan como tales y no juzgan nada fisiológico.
5. **Pantalla:** una pestaña «Sincronizados» en Fusión de sensores (`multisensor`), junto a la vista actual. Elige qué
   placas usar, muestra su estado, las señales alineadas y los avisos. Valores por señal: los que ya calcula cada
   instrumento (FC del ECG, frecuencia del pulso, RMS del EMG, temperatura), con su procedencia.
6. **Pruebas:** placas falsas (`tests/fake_bio_board.py`, `tests/fake_ecg_board.py`) con deriva, desfase, retardos y
   pérdidas conocidos: el ajuste debe recuperar la deriva y el desfase dentro de lo que permite el retardo; las
   pérdidas, desconexiones y desincronías deben avisarse; la página se recorre con AppTest.

## Fuera de alcance (ahora)

- Guardar al gemelo desde esta pestaña (cada sensor ya guarda en su propia vista).
- Medidas que crucen señales (por ejemplo, el tiempo de llegada del pulso desde la onda R): necesitan su propia cita
  y su firma.
- SpO₂ (sin curva de calibración), EEG (otra cadena de equipos) y una marca física compartida.

## Fuentes

- Moon SB, Skelly P, Towsley D. Estimation and removal of clock skew from network delay measurements. IEEE INFOCOM
  1999 (informe técnico UM-CS-1998-043, UMass Amherst).
