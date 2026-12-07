"""Módulo `machine` simulado para correr el firmware en la computadora (solo pruebas)."""

import threading
import time


class Pin:
    IN, OUT = 0, 1
    valores = {}                      # número de pin → lo que lee value()

    def __init__(self, n, mode=None, pull=None):
        self.n = n

    def value(self, v=None):
        if v is None:
            return Pin.valores.get(self.n, 0)
        Pin.valores[self.n] = v


class ADC:
    ATTN_11DB = 3
    fuente = None                     # función sin argumentos que devuelve cuentas de 12 bits
    fuentes = {}                      # número de pin → su propia fuente (la placa única lee dos ADC; 2026-12-07)

    def __init__(self, pin):
        self.pin = pin

    def atten(self, a):
        pass

    def read_u16(self):
        propia = ADC.fuentes.get(getattr(self.pin, 'n', None))
        v = propia() if propia else (ADC.fuente() if ADC.fuente else 2048)
        return (int(v) & 0xFFF) << 4


class Timer:
    PERIODIC = 1

    def __init__(self, timer_id):
        self._stop = threading.Event()
        self._thread = None

    def init(self, period, mode, callback):
        def correr():
            siguiente = time.monotonic()
            while not self._stop.is_set():
                siguiente += period / 1000.0
                callback(self)
                espera = siguiente - time.monotonic()
                if espera > 0:
                    time.sleep(espera)

        self._thread = threading.Thread(target=correr, daemon=True)
        self._thread.start()

    def deinit(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(1.0)


class I2C:
    """Bus I2C simulado. `dispositivos`: dirección → objeto con `leer(reg, n) -> bytes` y `escribir(reg, datos)`."""

    dispositivos = {}

    def __init__(self, *args, **kwargs):
        pass

    def scan(self):
        return sorted(I2C.dispositivos)

    def _dispositivo(self, direccion):
        dispositivo = I2C.dispositivos.get(direccion)
        if dispositivo is None:
            raise OSError(19, 'ENODEV')            # lo mismo que lanza MicroPython si nadie responde
        return dispositivo

    def readfrom_mem(self, direccion, reg, n):
        return bytes(self._dispositivo(direccion).leer(reg, n))

    def writeto_mem(self, direccion, reg, datos):
        self._dispositivo(direccion).escribir(reg, bytes(datos))


SoftI2C = I2C
