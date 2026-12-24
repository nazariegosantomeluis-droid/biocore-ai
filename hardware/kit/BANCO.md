# Banco del kit de una placa (fase 3a)

Guía paso a paso para medir la placa real **sin personas conectadas**. Al final tendrás la frecuencia real de cada
canal, sus pérdidas, la dispersión del instante de muestreo y la escala real del ECG y del EMG. Con esos números se
decide si el firmware de MicroPython basta o hace falta el firmware 2.0 (decisión K3).

> **Nadie se conecta a los electrodos en esta fase.** Los electrodos quedan unidos a la computadora por el USB y el
> aislador del kit v1.1 es aislamiento funcional, no médico. Las pruebas en personas esperan la decisión K1 y su
> evaluación de seguridad.

## 1. Qué necesitas

| Para | Qué |
| --- | --- |
| El kit | Circuito v1.1 armado (lista de materiales, grupo A), con el aislador USB |
| ECG | Simulador de paciente con salida de broche y, de preferencia, una senoidal de 10 Hz y 1 mV |
| EMG | Generador de funciones (senoidal), una resistencia de 10 kΩ y una de 100 Ω |
| Temperatura | Un vaso de agua y un termómetro de referencia |
| Medir | Multímetro con escala de voltaje alterno (True RMS) |
| Computadora | Biocore instalado (`pip install -r requirements-dev.txt`), Thonny y la app de Biocore **cerrada** durante las capturas |

## 2. Antes de conectar el USB

1. Revisa la tabla de conexiones del circuito v1.1 cable por cable.
2. Con el multímetro en continuidad: el riel + y el riel − **no** deben pitar entre sí.
3. Ningún cable en el pin 5V de la placa.
4. Los capacitores electrolíticos con su franja (−) hacia el riel −.

## 3. Cargar el firmware

1. Conecta el aislador al conector marcado **USB** de la placa (no al «UART») y el aislador a la laptop.
2. En Thonny, abre `hardware/kit/firmware/biocore_s3.py` y guárdalo en la placa como `main.py`.
3. Cierra Thonny y presiona **RST** en la placa.

## 4. Comprobar el bus I2C del pulso

1. Con la placa encendida, multímetro en voltaje directo entre SDA (GPIO12) y el riel −.
2. Debe marcar **más de 2.5 V**. Si marca cerca de 1.8 V, el módulo MAX30102 tiene sus resistencias a 1.8 V: mueve su
   puente a 3.3 V o cambia de módulo. Anota el valor.

## 5. Captura 1: temporización con señales de frecuencia conocida (10 min)

**Conexiones**

- **ECG:** el simulador a los broches RA, LA y RL. Elige la senoidal de 10 Hz (si no la tiene, cualquier ritmo a
  60 lpm sirve para la temporización por reloj, pero no para la medición por la señal).
- **EMG:** arma el divisor para bajar el generador a unos pocos milivoltios:
  - salida del generador → resistencia de 10 kΩ → nodo A;
  - nodo A → resistencia de 100 Ω → tierra del generador;
  - nodo A → pad **MID** del MyoWare; tierra del generador → pads **END** y **REF**.
  - Generador: senoidal de **97 Hz** y **500 mV pico a pico** (unos 5 mV en el MyoWare). Se usa 97 y no 100 para que
    las muestras no caigan siempre en los mismos puntos de la onda.
- **Importante:** el generador enchufado a la pared tiene su tierra unida a la tierra física, y REF del MyoWare está a
  la mitad de la alimentación. El aislador USB deja el kit flotando y evita un corto por la tierra de la red: **no
  quites el aislador** para esta prueba.
- **Pulso:** una tarjeta blanca fija a 1 cm del sensor (solo prueba el bus y la FIFO).
- **Temperatura:** la sonda en el vaso de agua junto al termómetro de referencia.

**Captura** (Windows: el puerto aparece en el Administrador de dispositivos, por ejemplo COM5)

```bash
python -m hardware.kit.banco capturar --puerto COM5 --segundos 600 --salida banco_temporizacion.txt
python -m hardware.kit.banco analizar banco_temporizacion.txt --senal ecg:10 --senal emg:97 --json banco_temporizacion.json
```

Anota la temperatura del termómetro de referencia al principio y al final.

## 6. Captura 2: escala del ECG y del EMG (2 min)

1. Mide la amplitud real del generador: multímetro en voltaje alterno sobre su salida (sin el divisor). Pico a pico =
   2.83 × lo que marque.
2. Mide las dos resistencias del divisor con el multímetro (sueltas). La señal en el MyoWare es
   pico a pico × R₁₀₀ / (R₁₀ₖ + R₁₀₀).
3. Captura 120 s con las mismas conexiones y calibra cada canal con su amplitud en la entrada:

```bash
python -m hardware.kit.banco capturar --puerto COM5 --segundos 120 --salida banco_escala.txt
python -m hardware.kit.banco calibrar banco_escala.txt --canal ecg --amplitud-pp-mv 1 --senal 10
python -m hardware.kit.banco calibrar banco_escala.txt --canal emg --amplitud-pp-mv 4.95 --senal 97
```

(Pon en `--amplitud-pp-mv` los milivoltios que calculaste en el paso 2, no 4.95, que es solo el valor nominal.)

El «factor» junta la referencia real del ADC, la ganancia real del módulo y sus filtros a esa frecuencia. **No se
aplica solo:** cambiar la conversión de la app necesita tu firma.

## 7. Captura 3: recuperación

1. Captura 3 minutos. Al minuto, desconecta el cable de datos del MAX30102 (SDA) 10 segundos y reconéctalo.
2. Al minuto y medio, desconecta el cable amarillo de la sonda 10 segundos y reconéctalo.
3. A los 2 minutos, presiona RST en la placa.

```bash
python -m hardware.kit.banco capturar --puerto COM5 --segundos 180 --salida banco_recuperacion.txt
python -m hardware.kit.banco analizar banco_recuperacion.txt
```

Debe verse: avisos `BIO:E` del pulso y de la temperatura que se detienen al reconectar, el ECG y el EMG sin huecos
durante esas desconexiones, y un reinicio de la placa.

## 8. Qué anotar y entregar

Guarda las capturas, los `.json` y esta tabla en `docs/validation/kit_banco/` (una carpeta por fecha):

| Medida | ECG | EMG | Pulso | Temperatura |
| --- | --- | --- | --- | --- |
| Frecuencia declarada (muestras/s) | 250 | 1000 | 100 | 1 |
| Frecuencia por el reloj | | | | |
| Frecuencia por la señal | | | — | — |
| Estabilidad (mín. a máx.) | | | | |
| Dispersión del instante (µs) | | | — | — |
| Ruido (cuentas rms) | | | — | — |
| Muestras perdidas en 10 min | | | | |
| Factor de escala (medido/supuesto) | | | — | — |
| SDA en reposo (V) | | | | — |
| Diferencia con el termómetro (°C) | — | — | — | |

**Cómo leerlo.** Si la frecuencia por la señal queda por debajo de la declarada y no hay huecos de `seq`, el Timer de
MicroPython está perdiendo vueltas sin avisar: eso decide el firmware 2.0. La dispersión es una cota superior. Ni esta
prueba ni ninguna de esta fase mide la latencia, la seguridad eléctrica ni la exactitud del generador.
