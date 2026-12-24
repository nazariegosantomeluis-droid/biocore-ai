"""Banco de pruebas del kit: mide la placa real sin personas conectadas (2026-12-23, fase 3a).

Para qué existe. El firmware no manda marcas de tiempo y su Timer de MicroPython no es un reloj de hardware: si una
vuelta del Timer no llega a correr, esa muestra no existe y `seq` sigue seguido, así que la computadora no ve ningún
hueco. Esta herramienta lo mide de dos formas independientes:

  1. Por el reloj de la computadora: cuántas muestras avanza `seq` por segundo, ajustado sobre toda la captura
     (regresión de la hora de llegada contra el número de muestra; el reparto del USB en paquetes se promedia).
  2. Por una señal de frecuencia conocida (un generador de funciones o el simulador de ECG): si la placa muestrea más
     lento de lo que declara, la senoidal aparece con más ciclos por muestra. `fs real = f del generador / ciclos por
     muestra`. Con la misma senoidal se estima la dispersión del instante de muestreo y el ruido.

Además cuenta las muestras perdidas que sí delata `seq` (anillo desbordado, FIFO del MAX30102), los reinicios de la
placa y los avisos `BIO:E` de cada sensor, y compara la escala del ADC con la conversión que usa hoy la computadora
(`calibrar`). No cambia ninguna conversión: informa.

Qué no mide: la latencia de punta a punta (pide un disparo externo visible en las dos puntas) ni la exactitud del
generador (se toma su frecuencia como verdadera; un generador barato puede errar 0.01 % o más).

Uso (con la app de Biocore CERRADA: el puerto solo se abre una vez):
    python -m hardware.kit.banco capturar --puerto COM5 --segundos 600 --salida banco_10min.txt
    python -m hardware.kit.banco analizar banco_10min.txt --senal emg:40 --senal ecg:10 --json resultados.json
    python -m hardware.kit.banco calibrar banco_cal.txt --canal ecg --amplitud-pp-mv 1 --senal 10
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, TextIO, Tuple

import numpy as np

from .protocol import KIT_QUERY, split_tagged

FORMATO = '# biocore-banco v1'
BANDA_BUSQUEDA = (0.8, 1.25)     # la senoidal se busca entre 0.8 y 1.25 veces su lugar esperado
CICLOS_POR_VENTANA = 20          # ventana del ajuste local de la senoidal para la dispersión
MIN_CICLOS = 10                  # menos ciclos que esto en el tramo continuo: no se estima por la señal


# ------------------------------------------------------------ captura
def escribir_encabezado(f: TextIO, puerto: str) -> None:
    f.write(f'{FORMATO}\n# inicio {datetime.now().isoformat(timespec="seconds")}\n# puerto {puerto}\n')


def escribir_linea(f: TextIO, t: float, linea: str) -> None:
    f.write(f'{t:.6f}\t{linea}\n')


def capturar(puerto: str, segundos: float, salida: Path, abrir=None, reloj=time.monotonic) -> int:
    """Graba cada línea del puerto con la hora de llegada (segundos desde el inicio). Devuelve cuántas grabó.

    `abrir(puerto)` debe dar un objeto con read(n), write(b) y close(); por omisión, pyserial.
    """
    from hardware.ecg_plugplay.protocol import LineReader

    if abrir is None:
        import serial  # pyserial

        def abrir(p):
            return serial.Serial(p, 115200, timeout=0.02)

    lector = LineReader()
    puerto_abierto = abrir(puerto)
    n = 0
    try:
        with Path(salida).open('w', encoding='utf-8', newline='\n') as f:
            escribir_encabezado(f, puerto)
            puerto_abierto.write(KIT_QUERY)
            t0 = reloj()
            while True:
                datos = puerto_abierto.read(4096)
                ahora = reloj() - t0
                for linea in lector.feed(datos):
                    escribir_linea(f, ahora, linea)
                    n += 1
                if ahora >= segundos:
                    break
    finally:
        puerto_abierto.close()
    return n


def leer_captura(ruta: Path) -> List[Tuple[float, str]]:
    lineas: List[Tuple[float, str]] = []
    with Path(ruta).open(encoding='utf-8') as f:
        for crudo in f:
            if crudo.startswith('#'):
                continue
            t, sep, linea = crudo.rstrip('\n').partition('\t')
            if not sep:
                continue
            try:
                lineas.append((float(t), linea))
            except ValueError:
                continue
    return lineas


# ------------------------------------------------------------ lectura por canal
@dataclass
class Bloque:
    t: float
    seq: int
    valores: np.ndarray


@dataclass
class Canal:
    nombre: str
    hello: Dict[str, str] = field(default_factory=dict)
    bloques: List[Bloque] = field(default_factory=list)
    errores: Dict[str, int] = field(default_factory=dict)
    bloques_electrodo_suelto: int = 0


def _hello(trama: str) -> Optional[Dict[str, str]]:
    cabeza, _, resto = trama.partition(',')
    if not cabeza.endswith(':HELLO'):
        return None
    campos = {}
    for parte in resto.split(','):
        k, sep, v = parte.partition('=')
        if sep:
            campos[k.strip().lower()] = v.strip()
    return campos


def leer_canales(lineas: Iterable[Tuple[float, str]]) -> Dict[str, Canal]:
    canales: Dict[str, Canal] = {}
    for t, linea in lineas:
        partes = split_tagged(linea)
        if partes is None:
            continue
        nombre, trama = partes
        canal = canales.setdefault(nombre, Canal(nombre))
        hello = _hello(trama)
        if hello is not None:
            canal.hello = hello
            continue
        if trama.startswith(('BIO:E,', 'ECG:E,')):
            msg = trama[6:].strip()
            canal.errores[msg] = canal.errores.get(msg, 0) + 1
            continue
        campos = trama.split(',')
        try:
            if campos[0] == 'ECG:D':
                seq, lo = int(campos[1]), int(campos[2])
                valores = np.array([float(v) for v in campos[3:]])
                if lo:
                    canal.bloques_electrodo_suelto += 1
            elif campos[0] == 'BIO:D':
                seq = int(campos[1])
                # El pulso manda «rojo;infrarrojo»: se mide en el infrarrojo.
                valores = np.array([float(v.split(';')[-1]) for v in campos[2:]])
            else:
                continue
        except (IndexError, ValueError):
            continue
        if valores.size:
            canal.bloques.append(Bloque(t, seq, valores))
    return canales


# ------------------------------------------------------------ análisis
@dataclass
class Resultado:
    canal: str
    fs_declarada: Optional[float]
    bloques_recibidos: int
    muestras_recibidas: int
    muestras_perdidas: int
    reinicios: int
    duracion_s: float
    fs_por_reloj: Optional[float]
    fs_ventana_min: Optional[float]
    fs_ventana_max: Optional[float]
    f_senal_hz: Optional[float] = None
    fs_por_senal: Optional[float] = None
    dispersion_us: Optional[float] = None
    ruido_cuentas_rms: Optional[float] = None
    amplitud_cuentas: Optional[float] = None
    tarde_declarada: Optional[int] = None
    perdidas_declaradas: Optional[int] = None
    bloques_electrodo_suelto: int = 0
    errores: Dict[str, int] = field(default_factory=dict)
    avisos: List[str] = field(default_factory=list)

    @property
    def diferencia_por_reloj_pct(self) -> Optional[float]:
        return _dif(self.fs_por_reloj, self.fs_declarada)

    @property
    def diferencia_por_senal_pct(self) -> Optional[float]:
        return _dif(self.fs_por_senal, self.fs_declarada)


def _dif(medida, declarada):
    if medida is None or not declarada:
        return None
    return (medida / declarada - 1.0) * 100.0


def _num(d: Dict[str, str], k: str) -> Optional[float]:
    try:
        return float(d[k])
    except (KeyError, ValueError):
        return None


def _segmentos(bloques: Sequence[Bloque]) -> Tuple[List[List[Bloque]], int, int]:
    """Parte en tramos entre reinicios (seq que retrocede). Devuelve (tramos, perdidas, reinicios)."""
    tramos: List[List[Bloque]] = []
    perdidas = reinicios = 0
    esperado = None
    for b in bloques:
        if esperado is None or b.seq < esperado - 0:
            if esperado is not None and b.seq < esperado:
                reinicios += 1
            tramos.append([b])
        else:
            perdidas += b.seq - esperado
            tramos[-1].append(b)
        esperado = b.seq + b.valores.size
    return tramos, perdidas, reinicios


def _fs_reloj(tramo: Sequence[Bloque]) -> Optional[float]:
    if len(tramo) < 3:
        return None
    fin = np.array([b.seq + b.valores.size for b in tramo], dtype=float)
    t = np.array([b.t for b in tramo])
    if t[-1] - t[0] <= 0:
        return None
    pendiente = np.polyfit(fin, t, 1)[0]             # segundos por muestra
    return 1.0 / pendiente if pendiente > 0 else None


def _continuo_mas_largo(tramo: Sequence[Bloque]) -> np.ndarray:
    mejor: List[np.ndarray] = []
    actual: List[np.ndarray] = []
    esperado = None
    for b in tramo:
        if esperado is not None and b.seq != esperado:
            actual = []
        actual.append(b.valores)
        if sum(v.size for v in actual) > sum(v.size for v in mejor):
            mejor = list(actual)
        esperado = b.seq + b.valores.size
    return np.concatenate(mejor) if mejor else np.array([])


def _ciclos_por_muestra(x: np.ndarray, guia: float) -> Optional[float]:
    """Frecuencia de la senoidal en ciclos por muestra, por la pendiente de la fase de la señal analítica."""
    n = x.size
    xc = x - x.mean()
    espectro = np.abs(np.fft.rfft(xc * np.hanning(n)))
    f = np.fft.rfftfreq(n)
    banda = (f >= guia * BANDA_BUSQUEDA[0]) & (f <= guia * BANDA_BUSQUEDA[1])
    if not banda.any():
        return None
    k = int(np.argmax(np.where(banda, espectro, 0.0)))
    if espectro[k] <= 0 or k in (0, f.size - 1) or not banda[k]:
        return None
    # Tiene que ser lo que domina el espectro: un armónico de otra senoidal (la cuantización los crea) o el ruido de
    # la banda no cuentan como la señal del generador.
    if espectro[k] < 0.5 * espectro[1:].max():
        return None
    nu0 = f[k]
    F = np.fft.fft(xc)
    fa = np.fft.fftfreq(n)
    Z = np.zeros_like(F)
    deja = (fa > 0.7 * nu0) & (fa < 1.3 * nu0)
    Z[deja] = 2 * F[deja]
    z = np.fft.ifft(Z)
    recorte = n // 20
    idx = np.arange(recorte, n - recorte)
    fase = np.unwrap(np.angle(z[idx]))
    pendiente = np.polyfit(idx, fase, 1)[0]
    return pendiente / (2 * math.pi)


def _ajuste_local(x: np.ndarray, nu: float, f_hz: float) -> Tuple[Optional[float], float, float]:
    """Dispersión del instante de muestreo (s), ruido (cuentas rms) y amplitud, con una senoidal ajustada por ventanas.

    En cada ventana se ajusta a·cos + b·sin + c a la frecuencia medida. Un error de tiempo δ mueve una muestra
    pendiente·δ, y el ruido de amplitud la mueve igual en toda la onda, así que residuo² = ruido² + δ²·pendiente².
    Una regresión del residuo² contra la pendiente² de cada muestra separa los dos: la ordenada es el ruido² y la
    pendiente de la recta es la dispersión² (en s²).
    """
    largo = max(200, int(CICLOS_POR_VENTANA / nu))
    r2: List[np.ndarray] = []
    p2: List[np.ndarray] = []
    amplitudes: List[float] = []
    for i0 in range(0, x.size - largo + 1, largo):
        n = np.arange(i0, i0 + largo)
        w = 2 * math.pi * nu * n
        M = np.column_stack([np.cos(w), np.sin(w), np.ones(largo)])
        (a, b, c), *_ = np.linalg.lstsq(M, x[n], rcond=None)
        A = math.hypot(a, b)
        if A <= 0:
            continue
        fase = w + math.atan2(a, b)                          # x ≈ A·sin(fase) + c
        resid = x[n] - (A * np.sin(fase) + c)
        r2.append(resid ** 2)
        p2.append((A * 2 * math.pi * f_hz * np.cos(fase)) ** 2)   # pendiente², en (cuentas/s)²
        amplitudes.append(A)
    if not r2:
        return None, float('nan'), float('nan')
    y, xp = np.concatenate(r2), np.concatenate(p2)
    var_t, var_a = np.polyfit(xp, y, 1)
    return math.sqrt(max(float(var_t), 0.0)), math.sqrt(max(float(var_a), 0.0)), float(np.median(amplitudes))


def analizar_canal(canal: Canal, f_senal_hz: Optional[float] = None, ventana_s: float = 60.0) -> Resultado:
    fs_decl = _num(canal.hello, 'fs')
    tramos, perdidas, reinicios = _segmentos(canal.bloques)
    tramo = max(tramos, key=len) if tramos else []
    duracion = (tramo[-1].t - tramo[0].t) if len(tramo) > 1 else 0.0
    r = Resultado(
        canal=canal.nombre, fs_declarada=fs_decl, bloques_recibidos=len(canal.bloques),
        muestras_recibidas=int(sum(b.valores.size for b in canal.bloques)), muestras_perdidas=int(perdidas),
        reinicios=reinicios, duracion_s=duracion, fs_por_reloj=_fs_reloj(tramo), fs_ventana_min=None,
        fs_ventana_max=None, f_senal_hz=f_senal_hz, tarde_declarada=_entero(canal.hello, 'tarde'),
        perdidas_declaradas=_entero(canal.hello, 'perdidas'),
        bloques_electrodo_suelto=canal.bloques_electrodo_suelto, errores=dict(canal.errores))
    if not canal.hello:
        r.avisos.append('No llegó el HELLO de este canal: no se sabe qué frecuencia declara.')
    if reinicios:
        r.avisos.append(f'La placa se reinició {reinicios} vez(veces); se analizó el tramo más largo.')
    # Estabilidad: la frecuencia por el reloj en ventanas de `ventana_s`.
    if tramo:
        t0 = tramo[0].t
        ventanas: Dict[int, List[Bloque]] = {}
        for b in tramo:
            ventanas.setdefault(int((b.t - t0) // ventana_s), []).append(b)
        completas = [v for v in ventanas.values() if v[-1].t - v[0].t >= 0.8 * ventana_s]
        fs_v = [f for f in (_fs_reloj(v) for v in completas) if f is not None]
        if fs_v:
            r.fs_ventana_min, r.fs_ventana_max = min(fs_v), max(fs_v)
    if f_senal_hz is not None:
        if not fs_decl:
            r.avisos.append('Sin frecuencia declarada no se puede buscar la senoidal.')
            return r
        x = _continuo_mas_largo(tramo)
        guia = f_senal_hz / fs_decl
        if x.size * guia < MIN_CICLOS:
            r.avisos.append(f'El tramo continuo tiene menos de {MIN_CICLOS} ciclos de {f_senal_hz:g} Hz.')
            return r
        nu = _ciclos_por_muestra(x, guia)
        if nu is None or nu <= 0:
            r.avisos.append(f'No se encontró una senoidal de {f_senal_hz:g} Hz que sobresalga del ruido: revisa el '
                            'generador, su amplitud y el canal.')
            return r
        r.fs_por_senal = f_senal_hz / nu
        disp, ruido, amp = _ajuste_local(x.astype(float), nu, f_senal_hz)
        r.dispersion_us = None if disp is None else disp * 1e6
        r.ruido_cuentas_rms, r.amplitud_cuentas = ruido, amp
    return r


def _entero(d: Dict[str, str], k: str) -> Optional[int]:
    v = _num(d, k)
    return None if v is None else int(v)


# ------------------------------------------------------------ calibración de amplitud
@dataclass
class Calibracion:
    canal: str
    amplitud_pp_mv: float
    amplitud_pp_cuentas: float
    mv_por_cuenta_medido: float
    mv_por_cuenta_supuesto: Optional[float]
    factor: Optional[float]                 # medido / supuesto: por cuánto habría que multiplicar los mV de hoy
    forma: str


def calibrar(canal: Canal, amplitud_pp_mv: float, f_senal_hz: Optional[float] = None,
             forma: str = 'senoidal') -> Calibracion:
    """Escala real del canal con una señal de amplitud conocida en la ENTRADA del sensor (en mV pico a pico).

    Compara los mV de entrada por cuenta medidos con los que supone hoy la conversión de la computadora
    (vref / (2^bits − 1) / ganancia × 1000, con lo que anuncia el HELLO). No separa el error de la referencia del ADC
    del error de la ganancia del módulo ni de la respuesta de sus filtros a esa frecuencia: da el factor combinado.
    """
    tramos, _, _ = _segmentos(canal.bloques)
    x = _continuo_mas_largo(max(tramos, key=len) if tramos else []).astype(float)
    if x.size < 10:
        raise ValueError(f'El canal {canal.nombre} no tiene muestras suficientes para calibrar.')
    if forma == 'cuadrada':
        m = float(np.median(x))
        pp = float(np.median(x[x > m]) - np.median(x[x <= m]))
    elif f_senal_hz is not None:
        fs = _num(canal.hello, 'fs')
        if not fs:
            raise ValueError('Sin la frecuencia declarada (HELLO) no se puede ajustar la senoidal.')
        nu = _ciclos_por_muestra(x, f_senal_hz / fs)
        if nu is None:
            raise ValueError(f'No se encontró una senoidal de {f_senal_hz:g} Hz en el canal {canal.nombre}.')
        _, _, amp = _ajuste_local(x, nu, f_senal_hz)
        pp = 2.0 * amp
    else:
        pp = 2.0 * math.sqrt(2.0) * float(np.std(x))
    if pp <= 0:
        raise ValueError('La señal no tiene amplitud: revisa la conexión del generador o del simulador.')
    medido = amplitud_pp_mv / pp
    vref, bits, gan = (_num(canal.hello, k) for k in ('vref', 'bits', 'gain'))
    supuesto = (vref / (2 ** int(bits) - 1) / gan * 1000.0) if vref and bits and gan else None
    return Calibracion(canal.nombre, amplitud_pp_mv, pp, medido, supuesto,
                       (medido / supuesto) if supuesto else None, forma)


# ------------------------------------------------------------ informe
def _f(v, fmt='{:.2f}', nada='—'):
    return nada if v is None or (isinstance(v, float) and math.isnan(v)) else fmt.format(v)


def informe(resultados: Sequence[Resultado]) -> str:
    renglones = ['# Resultado del banco del kit', '',
                 'Medido sobre la captura. Sin personas conectadas. La latencia no se mide con esta prueba.', '']
    for r in resultados:
        renglones += [f'## Canal {r.canal}', '',
                      '| Medida | Valor |', '| --- | --- |',
                      f'| Frecuencia declarada | {_f(r.fs_declarada, "{:g}")} muestras/s |',
                      f'| Frecuencia por el reloj de la computadora | {_f(r.fs_por_reloj, "{:.3f}")} muestras/s '
                      f'({_f(r.diferencia_por_reloj_pct, "{:+.3f}")} %) |',
                      f'| Frecuencia por la senoidal de {_f(r.f_senal_hz, "{:g}")} Hz | '
                      f'{_f(r.fs_por_senal, "{:.3f}")} muestras/s ({_f(r.diferencia_por_senal_pct, "{:+.3f}")} %) |',
                      f'| Estabilidad (mín. a máx. por ventana) | {_f(r.fs_ventana_min, "{:.2f}")} a '
                      f'{_f(r.fs_ventana_max, "{:.2f}")} muestras/s |',
                      f'| Dispersión del instante de muestreo | {_f(r.dispersion_us, "{:.1f}")} µs |',
                      f'| Ruido y distorsión (sin la senoidal) | {_f(r.ruido_cuentas_rms)} cuentas rms |',
                      f'| Amplitud de la senoidal | {_f(r.amplitud_cuentas, "{:.1f}")} cuentas |',
                      f'| Muestras recibidas / perdidas (huecos de seq) | {r.muestras_recibidas} / '
                      f'{r.muestras_perdidas} |',
                      f'| Reinicios de la placa | {r.reinicios} |',
                      f'| Duración del tramo analizado | {r.duracion_s:.1f} s |',
                      f'| «tarde» y «perdidas» del último HELLO | {_f(r.tarde_declarada, "{}")} y '
                      f'{_f(r.perdidas_declaradas, "{}")} |']
        if r.canal == 'ecg':
            renglones.append(f'| Bloques con electrodo suelto (LO) | {r.bloques_electrodo_suelto} |')
        renglones.append('')
        for msg, n in r.errores.items():
            renglones.append(f'- Aviso de la placa ({n} veces): {msg}')
        for aviso in r.avisos:
            renglones.append(f'- {aviso}')
        if r.errores or r.avisos:
            renglones.append('')
    renglones += ['Cómo leerlo: si la frecuencia por la senoidal está por debajo de la declarada y no hay huecos de seq, '
                  'el Timer está perdiendo vueltas sin avisar. La dispersión incluye lo que el ruido no explicó; '
                  'tómala como cota superior. La frecuencia por la senoidal vale tanto como la exactitud del '
                  'generador.', '']
    return '\n'.join(renglones)


def informe_calibracion(c: Calibracion) -> str:
    return '\n'.join([
        f'# Calibración del canal {c.canal}', '',
        '| Medida | Valor |', '| --- | --- |',
        f'| Señal en la entrada | {c.amplitud_pp_mv:g} mV pico a pico ({c.forma}) |',
        f'| Amplitud medida | {c.amplitud_pp_cuentas:.1f} cuentas pico a pico |',
        f'| mV de entrada por cuenta, medido | {c.mv_por_cuenta_medido:.6g} |',
        f'| mV de entrada por cuenta, que supone hoy la computadora | {_f(c.mv_por_cuenta_supuesto, "{:.6g}")} |',
        f'| Factor medido / supuesto | {_f(c.factor, "{:.4f}")} |', '',
        'El factor junta la referencia real del ADC, la ganancia real del módulo y la respuesta de sus filtros a esa '
        'frecuencia. No se aplica solo: cambiar la conversión de la computadora necesita la firma de Luis.', ''])


# ------------------------------------------------------------ línea de comandos
def _senales(valores: Sequence[str]) -> Dict[str, float]:
    out = {}
    for v in valores:
        canal, sep, hz = v.partition(':')
        try:
            out[canal.strip().lower()] = float(hz)
        except ValueError:
            raise argparse.ArgumentTypeError(f'«{v}» no es canal:Hz (por ejemplo emg:40).') from None
        if not sep:
            raise argparse.ArgumentTypeError(f'«{v}» no es canal:Hz (por ejemplo emg:40).')
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(prog='python -m hardware.kit.banco',
                                description='Banco de pruebas del kit de Biocore (sin personas conectadas).')
    sub = p.add_subparsers(dest='orden', required=True)
    c = sub.add_parser('capturar', help='graba lo que manda la placa, con la hora de llegada')
    c.add_argument('--puerto', required=True, help='COM5 en Windows, /dev/ttyACM0 en Linux')
    c.add_argument('--segundos', type=float, default=600.0)
    c.add_argument('--salida', type=Path, required=True)
    a = sub.add_parser('analizar', help='frecuencia real, pérdidas, dispersión y ruido por canal')
    a.add_argument('captura', type=Path)
    a.add_argument('--senal', action='append', default=[], help='canal:Hz de la senoidal del generador (emg:40)')
    a.add_argument('--ventana', type=float, default=60.0, help='segundos por ventana de estabilidad')
    a.add_argument('--json', type=Path)
    k = sub.add_parser('calibrar', help='escala real de un canal con una señal de amplitud conocida')
    k.add_argument('captura', type=Path)
    k.add_argument('--canal', required=True)
    k.add_argument('--amplitud-pp-mv', type=float, required=True, help='en la entrada del sensor')
    k.add_argument('--senal', type=float, help='Hz de la senoidal (si es senoidal)')
    k.add_argument('--forma', choices=('senoidal', 'cuadrada'), default='senoidal')
    args = p.parse_args(argv)

    if args.orden == 'capturar':
        n = capturar(args.puerto, args.segundos, args.salida)
        print(f'{n} líneas grabadas en {args.salida}')
        return 0
    canales = leer_canales(leer_captura(args.captura))
    if args.orden == 'analizar':
        try:
            senales = _senales(args.senal)
        except argparse.ArgumentTypeError as exc:
            p.error(str(exc))
        if not canales:
            print('La captura no tiene ninguna línea de la placa única. ¿Estaba la app abierta con el puerto?')
            return 1
        resultados = [analizar_canal(canales[n], senales.get(n), args.ventana) for n in sorted(canales)]
        print(informe(resultados))
        if args.json:
            datos = {'canales': {r.canal: {**asdict(r), 'diferencia_por_reloj_pct': r.diferencia_por_reloj_pct,
                                            'diferencia_por_senal_pct': r.diferencia_por_senal_pct}
                                 for r in resultados}}
            args.json.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=float), encoding='utf-8')
        return 0
    if args.canal not in canales:
        print(f'La captura no tiene el canal {args.canal}.')
        return 1
    print(informe_calibracion(calibrar(canales[args.canal], args.amplitud_pp_mv, args.senal, args.forma)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
