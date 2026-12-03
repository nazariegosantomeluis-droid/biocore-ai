"""La IA con herramientas deterministas: contrato de herramienta y bucle de llamadas (2026-12-03, Art. I).

Plan de evolución, contrato 5.8: «El modelo de lenguaje no debe recalcular ECG, HRV, EEG o EMG a partir de una
descripción textual cuando ya existe un procesador determinista para ello. Su función será orquestar herramientas,
recuperar evidencia, contextualizar resultados y explicar sus limitaciones.»

- `NarratorTool`: nombre, descripción, parámetros (esquema JSON), fuente, limitaciones, errores posibles y el origen
  de los datos que devuelve (privacidad). La descripción que ve el modelo incluye las limitaciones.
- `run_with_tools`: el bucle de la API de mensajes de Anthropic (bloques `tool_use` → resultados `tool_result`). Cada
  resultado lleva una etiqueta [H1], [H2]… para que el modelo cite de qué herramienta sale cada dato.
- `verify`: revisa la respuesta sin modelo: etiquetas [H…] que no existen, claves de teoría que ninguna herramienta
  devolvió y números que no aparecen en ningún resultado. Avisa; no corrige.

Privacidad: la pregunta es texto libre de una persona (origen DESCONOCIDO), así que el nivel gratuito de Gemini no la
recibe, igual que en el tutor citado. Gemini, además, no tiene llamadas a funciones en el cliente de BIOCORE
(`gemini.py` solo manda texto): `ToolsNotSupportedError`.

**No verificado por ejecución contra la API real**: sin clave en el entorno, las pruebas usan un cliente falso con la
forma de la API (`tests/test_ia_herramientas.py`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from .client import resolve_model
from .errors import NarratorNotConfiguredError
from .privacy import DataOrigin, check_provider_allows

DEFAULT_MAX_ROUNDS = 6
DEFAULT_MAX_TOKENS = 2048
STOPPED_ROUNDS = "límite de rondas de herramientas"
STOPPED_DONE = "terminó"

_LABEL = re.compile(r"\[(H\d+)\]")
_KEY = re.compile(r"\[([A-Z][A-Z0-9]+)\]")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")


class ToolsNotSupportedError(NarratorNotConfiguredError):
    """El cliente de IA de la sesión no puede llamar herramientas (hoy, Gemini: su cliente solo manda texto)."""


@dataclass(frozen=True)
class NarratorTool:
    name: str
    description: str
    input_schema: Dict[str, Any]
    source: str
    limitations: str
    errors: str
    origin: DataOrigin
    run: Callable[[dict], dict]

    def api_spec(self) -> dict:
        return {"name": self.name, "description": f"{self.description} Limitaciones: {self.limitations}",
                "input_schema": self.input_schema}


@dataclass
class ToolCall:
    label: str
    name: str
    input: dict
    output: dict = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class ToolRun:
    text: str
    calls: List[ToolCall]
    stopped: str


@dataclass
class Verification:
    invented_labels: List[str]
    unknown_keys: List[str]
    unsourced_numbers: List[str]

    @property
    def warnings(self) -> List[str]:
        out = []
        if self.invented_labels:
            out.append("La respuesta cita " + ", ".join(f"[{x}]" for x in self.invented_labels)
                       + ", que no corresponde a ninguna herramienta que la IA haya usado.")
        if self.unknown_keys:
            out.append("La respuesta cita " + ", ".join(f"[{x}]" for x in self.unknown_keys)
                       + ", una fuente que ninguna herramienta le devolvió. No la tomes como fuente.")
        if self.unsourced_numbers:
            out.append("Estos números no salen de ninguna herramienta: " + ", ".join(self.unsourced_numbers)
                       + ". Pueden ser conocimiento del modelo sin fuente; revísalos.")
        return out


def _block(b, attr):
    return b.get(attr) if isinstance(b, dict) else getattr(b, attr, None)


def _as_param(b) -> dict:
    """El bloque de la respuesta, de vuelta como parámetro del siguiente mensaje."""
    if _block(b, "type") == "tool_use":
        return {"type": "tool_use", "id": _block(b, "id"), "name": _block(b, "name"), "input": _block(b, "input") or {}}
    return {"type": "text", "text": _block(b, "text") or ""}


def run_with_tools(client, system: str, question: str, tools: Sequence[NarratorTool], model: Optional[str] = None,
                   max_tokens: int = DEFAULT_MAX_TOKENS, max_rounds: int = DEFAULT_MAX_ROUNDS) -> ToolRun:
    """Pregunta al modelo con herramientas hasta que responda en texto o se agoten las rondas."""
    if client is None:                                              # sin clave de la sesión: la del entorno
        from .client import is_configured

        if not is_configured():
            raise NarratorNotConfiguredError("No hay clave de IA: la IA con herramientas necesita una llamada real.")
        import anthropic

        client = anthropic.Anthropic()
    check_provider_allows(client, DataOrigin.DESCONOCIDO)          # la pregunta es texto libre de una persona
    create = getattr(getattr(client, "messages", None), "create", None)
    if create is None:
        raise ToolsNotSupportedError("El proveedor de IA de esta sesión no puede usar herramientas en BIOCORE (el "
                                     "cliente de Gemini solo manda texto). Usa una clave de Anthropic en «Ajustes».")
    by_name = {t.name: t for t in tools}
    messages: List[dict] = [{"role": "user", "content": question}]
    calls: List[ToolCall] = []
    for _ in range(max_rounds):
        resp = create(model=resolve_model(client, model), max_tokens=max_tokens, system=system, messages=messages,
                      tools=[t.api_spec() for t in tools])
        content = list(resp.content or [])
        uses = [b for b in content if _block(b, "type") == "tool_use"]
        if resp.stop_reason != "tool_use" or not uses:
            text = "".join(_block(b, "text") or "" for b in content if _block(b, "type") == "text").strip()
            return ToolRun(text, calls, STOPPED_DONE)
        messages.append({"role": "assistant", "content": [_as_param(b) for b in content]})
        results = []
        for b in uses:
            call = ToolCall(label=f"H{len(calls) + 1}", name=_block(b, "name"), input=dict(_block(b, "input") or {}))
            tool = by_name.get(call.name)
            if tool is None:
                call.error = f"La herramienta «{call.name}» no existe en BIOCORE."
            else:
                check_provider_allows(client, tool.origin)
                try:
                    call.output = tool.run(call.input)
                except Exception as exc:                 # una herramienta que falla se dice, no se inventa
                    call.error = f"La herramienta «{call.name}» falló: {exc}"
            calls.append(call)
            payload = {"etiqueta": f"[{call.label}]", **({"error": call.error} if call.error else call.output)}
            results.append({"type": "tool_result", "tool_use_id": _block(b, "id"),
                            "content": json.dumps(payload, ensure_ascii=False), "is_error": bool(call.error)})
        messages.append({"role": "user", "content": results})
    return ToolRun("", calls, STOPPED_ROUNDS)


def _numbers_in(obj) -> set:
    found = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            found |= _numbers_in(k) | _numbers_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            found |= _numbers_in(v)
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, (int, float)):
        found |= {_norm(str(obj)), _norm(f"{obj:g}")}
        if isinstance(obj, float):
            found |= {_norm(f"{obj:.0f}"), _norm(f"{obj:.1f}")}
    else:
        found |= {_norm(n) for n in _NUMBER.findall(str(obj))}
    return found


def _norm(n: str) -> str:
    n = n.replace(",", ".")
    return n[:-2] if n.endswith(".0") else n


def verify(run: ToolRun, question: str = "") -> Verification:
    labels = {c.label for c in run.calls}
    cited = list(dict.fromkeys(_LABEL.findall(run.text)))
    keys_seen = set()
    for c in run.calls:
        keys_seen |= set(_KEY.findall(json.dumps(c.output, ensure_ascii=False)))
        for f in c.output.get("fragmentos", []) if isinstance(c.output, dict) else []:
            keys_seen |= set(f.get("claves", [])) | set(f.get("referencias", {}))
    unknown = [k for k in dict.fromkeys(_KEY.findall(run.text)) if not k.startswith("H") and k not in keys_seen]
    sourced = _numbers_in([c.output for c in run.calls] + [c.input for c in run.calls]) | _numbers_in(question)
    sourced |= {c.label[1:] for c in run.calls}
    text_wo_tags = _KEY.sub(" ", _LABEL.sub(" ", run.text))
    unsourced = [n for n in dict.fromkeys(_NUMBER.findall(text_wo_tags)) if _norm(n) not in sourced]
    return Verification([x for x in cited if x not in labels], unknown, unsourced)
