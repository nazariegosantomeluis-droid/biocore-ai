"""Firmware de la placa única de BIOCORE · ESP32-S3 + AD8232 + MyoWare 2.0 + MAX30102 + DS18B20 · MicroPython 1.20+.

Qué hace (2026-12-07)
  - Junta en una sola placa lo que hacían los cuatro firmwares de un solo sensor, con su mismo código de muestreo:
      ECG  (AD8232)      250 muestras/s, ADC de 12 bits, y LO+ / LO− (electrodo suelto)
      EMG  (MyoWare 2.0) 1000 muestras/s, ADC de 12 bits, salida RAW
      Pulso (MAX30102)   100 muestras/s de luz roja e infrarroja, leídas de su FIFO por I2C
      Temperatura (DS18B20) una lectura por segundo, 12 bits, por 1-Wire
  - Un Timer de 1 ms lee el EMG en cada vuelta y el ECG cada 4 vueltas: los dos salen del mismo reloj.
  - Cada línea lleva la etiqueta de su canal y después la trama de siempre:
        KIT:HELLO,fw=1.0,board=esp32s3,streams=ecg;emg;ppg;temp
        @ecg|ECG:D,<seq>,<lo>,<v1>,...,<v10>
        @emg|BIO:D,<seq>,<v1>,...,<v20>
        @ppg|BIO:D,<seq>,<rojo>;<ir>,...
        @temp|BIO:D,<seq>,<grados>
    La computadora quita la etiqueta y lee cada canal como si fuera su propia placa (`hardware/kit/hub.py`).
  - Se presenta (todos los HELLO) al arrancar, cada 2 s y cuando la computadora manda KIT?, ECG? o BIO?.
  - Va por el USB nativo de la ESP32-S3 (el conector marcado «USB», no el «UART»): sin el límite de 115200 baudios,
    los cuatro sensores caben con holgura.

Conexión (ESP32-S3-DevKitC-1; números de GPIO impresos en la tarjeta) · circuito v1.1 (2026-12-23)
    3V3 y GND de la placa → los rieles + y − de la protoboard; de ahí sale la alimentación de los cuatro sensores.
    3V3 (J1, pin 1) → riel + digital.   G (J3, pin 1 o 22) → riel −.
    Rama analógica: una resistencia de 10 Ω del riel + digital a un riel + analógico, con 22 µF de ese riel al −.
    AD8232      LO+ → GPIO4   LO− → GPIO5   OUTPUT → GPIO6   3.3V → riel + analógico   GND → riel −   SDN sin conectar
    MyoWare 2.0 RAW → GPIO8   VIN → riel + analógico   GND → riel −   ENV sin conectar
    MAX30102    SCL → GPIO11  SDA → GPIO12  VIN → riel + digital   GND → G (J1, pin 22)   INT, IRD y RD sin conectar
                Con la placa encendida, SDA en reposo debe medir más de 2.5 V; si mide 1.8 V, el módulo tiene sus
                resistencias de I2C a 1.8 V (mueve su puente a 3.3 V o cambia de módulo).
    DS18B20     DQ (amarillo) → GPIO1   VDD (rojo) → riel + digital   GND (negro) → riel −,
                con una resistencia de 4.7 kΩ entre DQ y el riel + digital.
    Junto a cada módulo, 100 nF y 10 µF entre su alimentación y el riel −.
    Los pines del AD8232 (4, 5, 6), del MyoWare (8) y del MAX30102 (11, 12) están en el conector J1, en el mismo orden
    que los pines de cada módulo: cada señal sube recta a su pin. GPIO6 y GPIO8 son entradas del ADC1.
    Se evitan GPIO0, 3, 45 y 46 (arranque), 19 y 20 (USB), 35 a 37 (memoria
    interna en los módulos con PSRAM octal) y 38 o 48 (LED RGB de la tarjeta).

Cargar: en Thonny, con la placa por el conector «USB», guarda este archivo en la placa como main.py, cierra Thonny y
presiona RST. Thonny detiene el programa al conectarse: con Thonny abierto, la computadora verá '>>>'.

Seguridad (2026-12-23, auditoría de la fase 0): por ahora, solo en banco con simulador de ECG, generador de funciones
y cargas resistivas. No pegar electrodos a ninguna persona: los electrodos quedan unidos eléctricamente a la
computadora por el USB, y desconectar el cargador no basta (un proyector por HDMI o un hub con eliminador también
conectan a la red). Las pruebas en personas esperan la barrera de aislamiento (decisión K1) y su evaluación. Esto es
material educativo, no un dispositivo médico: no mide la saturación de oxígeno ni sirve para diagnosticar.

Banco: `python -m hardware.kit.banco` mide la frecuencia real, las pérdidas y la dispersión de cada canal (el Timer de
MicroPython en la ESP32 no es un reloj de hardware: una vuelta que no corre no deja hueco en seq).
"""

import sys
import time
from array import array

try:
    import select
except ImportError:  # algunos puertos viejos de MicroPython
    import uselect as select

import ds18x20
import onewire
from machine import ADC, Pin, Timer

try:
    from machine import SoftI2C as BusI2C
except ImportError:  # MicroPython viejo: I2C por software con el nombre de siempre
    from machine import I2C as BusI2C

try:
    import micropython

    micropython.alloc_emergency_exception_buf(100)
except Exception:
    pass

try:
    ticks_ms, ticks_us, ticks_diff, sleep_ms = time.ticks_ms, time.ticks_us, time.ticks_diff, time.sleep_ms
except AttributeError:  # CPython: permite probar este mismo archivo en la computadora
    ticks_ms = lambda: int(time.monotonic() * 1000)
    ticks_us = lambda: int(time.monotonic() * 1000000)
    ticks_diff = lambda a, b: a - b
    sleep_ms = lambda ms: time.sleep(ms / 1000)

FW = '1.0'
STREAMS = 'ecg;emg;ppg;temp'
HELLO_CADA_MS = 2000
REINTENTO_MS = 2000
TIMER_ID = 0

# Pines (ESP32-S3-DevKitC-1)
PIN_ECG, PIN_LO_MAS, PIN_LO_MENOS = 6, 4, 5
PIN_EMG = 8
PIN_SDA, PIN_SCL = 12, 11
PIN_TEMP = 1

# ECG (como hardware/ecg_plugplay/firmware/main.py)
FS_ECG = 250
BLOQUE_ECG = 10
ANILLO_ECG = 256
GANANCIA_ECG = 1100       # supuesto: la de la config. «monitor cardiaco» del AD8232 (hoja de datos Rev. D, Fig. 66)
CADA_ECG = 4              # vueltas del Timer de 1 ms por muestra de ECG

# EMG (como hardware/biosensors/firmware/emg_myoware.py)
FS_EMG = 1000
BLOQUE_EMG = 20
ANILLO_EMG = 1024
GANANCIA_EMG = 200        # la de la salida RAW del MyoWare 2.0, fija (guía avanzada)

# Pulso (como hardware/biosensors/firmware/ppg_max30102.py; registros de la hoja de datos del MAX30102)
FS_PPG = 100
BLOQUE_PPG = 10
I2C_HZ = 400000
DIRECCION = 0x57
LED = 0x24                # 36 pasos de 0.2 mA = 7.2 mA en cada LED
PPG_CADA_MS = 10
REG_FIFO_WR, REG_OVF, REG_FIFO_RD, REG_FIFO_DATOS = 0x04, 0x05, 0x06, 0x07
REG_FIFO_CFG, REG_MODO, REG_SPO2_CFG, REG_LED_ROJO, REG_LED_IR, REG_PART_ID = 0x08, 0x09, 0x0A, 0x0C, 0x0D, 0xFF
PART_ID = 0x15
FIFO_CFG = 0x1F           # sin promediar, FIFO circular; FIFO_A_FULL = 15 lugares libres = aviso con 17 sin leer
SPO2_CFG = 0x27           # rango 4096 nA, 100 muestras/s, 411 µs = 18 bits
MODO_SPO2 = 0x03
MODO_REINICIO = 0x40
MASCARA = 0x3FFFF
FIFO_LUGARES = 32

# Temperatura (como hardware/biosensors/firmware/temp_ds18b20.py)
FS_TEMP = 1
PERIODO_TEMP_MS = 1000
CONVERSION_MS = 750       # lo más que tarda una conversión a 12 bits (hoja de datos)

DETENER = False           # las pruebas lo ponen en True para salir del ciclo
ENTRADA = SALIDA = None   # en la computadora, las pruebas conectan aquí una terminal simulada

_ecg = array('H', [0] * ANILLO_ECG)
_lo = bytearray(ANILLO_ECG)
_emg = array('H', [0] * ANILLO_EMG)
_vueltas = 0
_escritas_ecg = _escritas_emg = 0
_tarde = 0
_ultimo_us = 0
_adc_ecg = _adc_emg = _lo_mas = _lo_menos = None


def _muestrear(_t):
    """Corre 1000 veces por segundo (Timer): EMG en cada vuelta, ECG cada 4. Sin crear objetos nuevos."""
    global _vueltas, _escritas_ecg, _escritas_emg, _tarde, _ultimo_us
    ahora = ticks_us()
    if _ultimo_us and ticks_diff(ahora, _ultimo_us) > 1500:    # llegó 1.5 periodos tarde
        _tarde += 1
    _ultimo_us = ahora
    _emg[_escritas_emg & (ANILLO_EMG - 1)] = _adc_emg.read_u16() >> 4
    _escritas_emg += 1
    if _vueltas % CADA_ECG == 0:
        i = _escritas_ecg & (ANILLO_ECG - 1)
        _ecg[i] = _adc_ecg.read_u16() >> 4
        _lo[i] = _lo_mas.value() | (_lo_menos.value() << 1)
        _escritas_ecg += 1
    _vueltas += 1


def etiquetar(canal, linea):
    return '@' + canal + '|' + linea


def hello_kit():
    return 'KIT:HELLO,fw=%s,board=esp32s3,streams=%s' % (FW, STREAMS)


def hello_ecg(perdidas):
    return ('ECG:HELLO,fw=%s,fs=%d,bits=12,vref=3.3,gain=%d,blk=%d,tarde=%d,perdidas=%d'
            % (FW, FS_ECG, GANANCIA_ECG, BLOQUE_ECG, _tarde, perdidas))


def hello_emg(perdidas):
    return ('BIO:HELLO,sensor=emg,fw=%s,fs=%d,ch=EMG,unit=adc,bits=12,vref=3.3,gain=%d,blk=%d,sim=0,'
            'tarde=%d,perdidas=%d' % (FW, FS_EMG, GANANCIA_EMG, BLOQUE_EMG, _tarde, perdidas))


def hello_ppg(perdidas):
    return ('BIO:HELLO,sensor=ppg,fw=%s,fs=%d,ch=ROJO;IR,unit=cuentas,bits=18,led_ma=%.1f,blk=%d,sim=0,perdidas=%d'
            % (FW, FS_PPG, LED * 0.2, BLOQUE_PPG, perdidas))


def hello_temp(tarde, perdidas):
    return ('BIO:HELLO,sensor=temp,fw=%s,fs=%d,ch=TEMP,unit=C,res=12,blk=1,sim=0,tarde=%d,perdidas=%d'
            % (FW, FS_TEMP, tarde, perdidas))


class SensorAusente(Exception):
    pass


def _leer(i2c, reg, n=1):
    return i2c.readfrom_mem(DIRECCION, reg, n)


def _escribir(i2c, reg, valor):
    i2c.writeto_mem(DIRECCION, reg, bytes([valor]))


def configurar_max30102(i2c):
    try:
        presentes = i2c.scan()
    except OSError:
        presentes = []
    if DIRECCION not in presentes:
        raise SensorAusente('No se encontró el MAX30102 en el bus I2C (SDA=GPIO12, SCL=GPIO11): revisa VIN, GND, SDA '
                            'y SCL.')
    parte = _leer(i2c, REG_PART_ID)[0]
    if parte != PART_ID:
        raise SensorAusente('En la dirección 0x57 hay otro sensor (PART_ID 0x%02x), no un MAX30102.' % parte)
    _escribir(i2c, REG_MODO, MODO_REINICIO)
    for _ in range(100):
        if not _leer(i2c, REG_MODO)[0] & MODO_REINICIO:
            break
        sleep_ms(1)
    _escribir(i2c, REG_FIFO_CFG, FIFO_CFG)
    _escribir(i2c, REG_SPO2_CFG, SPO2_CFG)
    _escribir(i2c, REG_LED_ROJO, LED)
    _escribir(i2c, REG_LED_IR, LED)
    for reg in (REG_FIFO_WR, REG_OVF, REG_FIFO_RD):
        _escribir(i2c, reg, 0)
    _escribir(i2c, REG_MODO, MODO_SPO2)


def ejecutar(ciclos=None):
    global _adc_ecg, _adc_emg, _lo_mas, _lo_menos, _vueltas, _escritas_ecg, _escritas_emg, _tarde, _ultimo_us
    _adc_ecg = ADC(Pin(PIN_ECG))
    _adc_ecg.atten(ADC.ATTN_11DB)                              # rango completo del ADC
    _adc_emg = ADC(Pin(PIN_EMG))
    _adc_emg.atten(ADC.ATTN_11DB)
    _lo_mas = Pin(PIN_LO_MAS, Pin.IN)
    _lo_menos = Pin(PIN_LO_MENOS, Pin.IN)
    _vueltas = _escritas_ecg = _escritas_emg = _tarde = _ultimo_us = 0
    i2c = BusI2C(scl=Pin(PIN_SCL), sda=Pin(PIN_SDA), freq=I2C_HZ)
    sonda = ds18x20.DS18X20(onewire.OneWire(Pin(PIN_TEMP)))

    salida = SALIDA or sys.stdout
    entrada = ENTRADA or sys.stdin
    try:
        poll = select.poll()
        poll.register(entrada, select.POLLIN)
    except Exception:
        poll = None                                            # sin entrada: el HELLO periódico basta

    def escribir(canal, texto):
        salida.write(etiquetar(canal, texto) + '\n' if canal else texto + '\n')

    # Estado de cada canal
    leidas_ecg = leidas_emg = 0
    perdidas_ecg = perdidas_emg = perdidas_ppg = 0
    seq_ppg = 0
    pendientes_ppg = []
    ppg_listo = False
    t_ppg = t_intento_ppg = ticks_ms() - REINTENTO_MS
    sondas = []
    seq_temp = tarde_temp = perdidas_temp = 0
    convirtiendo = False
    t_intento_temp = ticks_ms() - REINTENTO_MS
    t_siguiente_temp = t_conversion = ticks_ms()

    def presentarse():
        escribir('', hello_kit())
        escribir('ecg', hello_ecg(perdidas_ecg))
        escribir('emg', hello_emg(perdidas_emg))
        escribir('ppg', hello_ppg(perdidas_ppg))
        escribir('temp', hello_temp(tarde_temp, perdidas_temp))

    pedido = ''
    presentarse()
    t_hello = ticks_ms()
    timer = Timer(TIMER_ID)
    timer.init(period=1, mode=Timer.PERIODIC, callback=_muestrear)
    n = 0
    try:
        while not DETENER and (ciclos is None or n < ciclos):
            n += 1
            ahora = ticks_ms()
            # 1) ¿La computadora pidió los handshakes (KIT?, ECG? o BIO?)?
            if poll is not None:
                for _ in range(64):
                    if not poll.poll(0):
                        break
                    c = entrada.read(1)
                    if not c:
                        break
                    if c == '\n':
                        if 'KIT?' in pedido or 'ECG?' in pedido or 'BIO?' in pedido:
                            t_hello = ahora - HELLO_CADA_MS
                        pedido = ''
                    elif len(pedido) < 32:
                        pedido += c
            # 2) Handshakes periódicos.
            if ticks_diff(ahora, t_hello) >= HELLO_CADA_MS:
                presentarse()
                t_hello = ahora
            # 3) EMG y ECG: bloques listos. Si el ciclo se atrasó más que el anillo, se salta y seq lo delata.
            disponibles = _escritas_emg - leidas_emg
            if disponibles > ANILLO_EMG - BLOQUE_EMG:
                saltar = disponibles - BLOQUE_EMG
                perdidas_emg += saltar
                leidas_emg += saltar
            while _escritas_emg - leidas_emg >= BLOQUE_EMG:
                partes = []
                for k in range(BLOQUE_EMG):
                    partes.append(str(_emg[(leidas_emg + k) & (ANILLO_EMG - 1)]))
                escribir('emg', 'BIO:D,%d,%s' % (leidas_emg, ','.join(partes)))
                leidas_emg += BLOQUE_EMG
            disponibles = _escritas_ecg - leidas_ecg
            if disponibles > ANILLO_ECG - BLOQUE_ECG:
                saltar = disponibles - BLOQUE_ECG
                perdidas_ecg += saltar
                leidas_ecg += saltar
            while _escritas_ecg - leidas_ecg >= BLOQUE_ECG:
                lo = 0
                partes = []
                for k in range(BLOQUE_ECG):
                    j = (leidas_ecg + k) & (ANILLO_ECG - 1)
                    partes.append(str(_ecg[j]))
                    lo |= _lo[j]
                escribir('ecg', 'ECG:D,%d,%d,%s' % (leidas_ecg, lo, ','.join(partes)))
                leidas_ecg += BLOQUE_ECG
            # 4) Pulso: cada 10 ms, las muestras nuevas de la FIFO del MAX30102.
            if ticks_diff(ahora, t_ppg) >= PPG_CADA_MS:
                t_ppg = ahora
                if not ppg_listo:
                    if ticks_diff(ahora, t_intento_ppg) >= REINTENTO_MS:
                        t_intento_ppg = ahora
                        try:
                            configurar_max30102(i2c)
                            ppg_listo = True
                            pendientes_ppg = []
                        except SensorAusente as exc:
                            escribir('ppg', 'BIO:E,' + str(exc))
                        except OSError as exc:
                            escribir('ppg', 'BIO:E,Falla del bus I2C (%s): revisa SDA y SCL.' % exc)
                else:
                    try:
                        escritura = _leer(i2c, REG_FIFO_WR)[0] & 0x1F
                        desbordes = _leer(i2c, REG_OVF)[0] & 0x1F
                        lectura = _leer(i2c, REG_FIFO_RD)[0] & 0x1F
                        nuevas = (escritura - lectura) & 0x1F
                        if desbordes and nuevas == 0:
                            nuevas = FIFO_LUGARES                  # llena: los dos punteros coinciden
                        datos = _leer(i2c, REG_FIFO_DATOS, 6 * nuevas) if nuevas else b''
                    except OSError as exc:
                        escribir('ppg', 'BIO:E,Se perdió la comunicación con el MAX30102 (%s): revisa los cables.'
                                 % exc)
                        ppg_listo = False
                        nuevas = desbordes = 0
                        datos = b''
                    if desbordes:
                        if pendientes_ppg:
                            escribir('ppg', 'BIO:D,%d,%s' % (seq_ppg, ','.join(pendientes_ppg)))
                            seq_ppg += len(pendientes_ppg)
                            pendientes_ppg = []
                        seq_ppg += desbordes
                        perdidas_ppg += desbordes
                    for k in range(nuevas):
                        b = datos[6 * k:6 * k + 6]
                        rojo = ((b[0] << 16) | (b[1] << 8) | b[2]) & MASCARA
                        ir = ((b[3] << 16) | (b[4] << 8) | b[5]) & MASCARA
                        pendientes_ppg.append('%d;%d' % (rojo, ir))
                    while len(pendientes_ppg) >= BLOQUE_PPG:
                        escribir('ppg', 'BIO:D,%d,%s' % (seq_ppg, ','.join(pendientes_ppg[:BLOQUE_PPG])))
                        seq_ppg += BLOQUE_PPG
                        pendientes_ppg = pendientes_ppg[BLOQUE_PPG:]
            # 5) Temperatura: una conversión por segundo, sin bloquear (se lee 750 ms después de pedirla).
            if not sondas:
                if ticks_diff(ahora, t_intento_temp) >= REINTENTO_MS:
                    t_intento_temp = ahora
                    try:
                        sondas = sonda.scan()
                    except Exception:
                        sondas = []
                    if sondas:
                        convirtiendo = False
                        t_siguiente_temp = ahora
                    else:
                        escribir('temp', 'BIO:E,No se encontró ningún DS18B20 en GPIO1: revisa el cable de datos y '
                                         'la resistencia de 4.7 kΩ entre DQ y 3V3.')
            elif not convirtiendo and ticks_diff(ahora, t_siguiente_temp) >= 0:
                atraso = ticks_diff(ahora, t_siguiente_temp)
                if atraso >= PERIODO_TEMP_MS:
                    saltadas = atraso // PERIODO_TEMP_MS
                    seq_temp += saltadas
                    perdidas_temp += saltadas
                    t_siguiente_temp += saltadas * PERIODO_TEMP_MS
                elif atraso > PERIODO_TEMP_MS // 10:
                    tarde_temp += 1
                try:
                    sonda.convert_temp()
                    convirtiendo = True
                    t_conversion = ahora
                    t_siguiente_temp += PERIODO_TEMP_MS
                except Exception as exc:
                    escribir('temp', 'BIO:E,No se pudo iniciar la lectura del DS18B20 (%s): revisa el cable de datos.'
                             % exc)
                    sondas = []
            elif convirtiendo and ticks_diff(ahora, t_conversion) >= CONVERSION_MS:
                convirtiendo = False
                try:
                    grados = sonda.read_temp(sondas[0])
                    escribir('temp', 'BIO:D,%d,%.4f' % (seq_temp, grados))
                    seq_temp += 1
                except Exception as exc:
                    escribir('temp', 'BIO:E,No se pudo leer el DS18B20 (%s): revisa el cable de datos.' % exc)
                    sondas = []
            sleep_ms(2)
    finally:
        timer.deinit()


if __name__ == '__main__':
    ejecutar()
