"""Protocolo de la placa única: una etiqueta de canal delante de cada trama de siempre (2026-12-07).

    KIT:HELLO,fw=1.0,board=esp32s3,streams=ecg;emg;ppg;temp
        La placa se presenta como placa única (al arrancar, cada 2 s y al recibir 'KIT?', 'ECG?' o 'BIO?').
    @<canal>|<trama>
        Una trama del canal, igual a la de una placa de un solo sensor: `@ecg|ECG:D,…`, `@emg|BIO:HELLO,…`,
        `@ppg|BIO:D,…`, `@temp|BIO:E,…`. La computadora quita la etiqueta y entrega la trama al lector de ese canal.

De la computadora a la placa van las mismas preguntas de siempre ('ECG?\\n', 'BIO?\\n') y 'KIT?\\n'; la placa
contesta con todos sus HELLO.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

KIT_PREFIX = 'KIT:'
KIT_QUERY = b'KIT?\n'
TAG_START, TAG_END = '@', '|'
STREAMS = ('ecg', 'emg', 'ppg', 'temp')


def tag(stream: str, line: str) -> str:
    return f'{TAG_START}{stream}{TAG_END}{line}'


def split_tagged(line: str) -> Optional[Tuple[str, str]]:
    """(canal, trama) de una línea etiquetada; None si no lo es."""
    s = line.strip()
    if not s.startswith(TAG_START):
        return None
    head, sep, inner = s[1:].partition(TAG_END)
    stream = head.strip().lower()
    if not sep or not stream or not stream.isalnum():
        return None
    return stream, inner


def parse_kit_hello(line: str) -> Optional[Dict[str, str]]:
    s = line.strip()
    if not s.startswith(KIT_PREFIX + 'HELLO'):
        return None
    params: Dict[str, str] = {}
    for part in s[len(KIT_PREFIX) + 5:].split(','):
        if '=' in part:
            key, value = part.split('=', 1)
            params[key.strip().lower()] = value.strip()
    return params


def kit_streams(params: Dict[str, str]) -> Tuple[str, ...]:
    raw = params.get('streams', '')
    return tuple(s.strip().lower() for s in raw.split(';') if s.strip())


def is_kit_line(line: str) -> bool:
    """¿La línea viene de una placa única? (la usan los sondeos de las placas de un solo sensor)."""
    s = line.strip()
    return s.startswith(KIT_PREFIX) or split_tagged(s) is not None
