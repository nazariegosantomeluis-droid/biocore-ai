"""Cliente falso con la forma de la API de mensajes de Anthropic para las pruebas de la IA con herramientas."""

from types import SimpleNamespace


def text(t):
    return SimpleNamespace(type="text", text=t)


def use(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


class FakeClient:
    """Devuelve las respuestas del guion en orden y guarda lo que recibió en cada llamada."""

    def __init__(self, script, allows_personal_data=True):
        self.script = list(script)
        self.calls = []
        self.allows_personal_data = allows_personal_data
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        content, stop = self.script.pop(0)
        return SimpleNamespace(content=content, stop_reason=stop)


def news2_script():
    return [([text("Reviso."), use("tu1", "puntos_news2", {"signo": "pulso", "valor": 135})], "tool_use"),
            ([text("Una FC de 135 lpm suma 3 puntos de NEWS2 [H1]; la mortalidad sube 40 % [H9].")], "end_turn")]
