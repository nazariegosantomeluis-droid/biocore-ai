"""Las herramientas que la IA de «Pregunta a BIOCORE» puede usar (2026-12-03, contrato 5.8 del Plan, Art. I).

Cada herramienta es un cálculo o una lectura que BIOCORE ya hace sin IA; el modelo solo las pide y redacta:
- `buscar_teoria_firmada`: los fragmentos firmados de la base de conocimiento (`knowledge_base.py`), con sus claves y
  las «Decisiones de Luis» de su tema.
- `puntos_news2`: las tablas de NEWS2 de `clinical/calculators.py` (RCP 2017), una por signo.
- `medir_ecg_12_derivaciones`: el analizador de 12 derivaciones sobre los 13 registros reales de PTB-XL, con la línea
  de validación de cada hallazgo. No devuelve la lectura de los cardiólogos de los infartos (la página la guarda para
  la corrección del caso).
- `leer_paciente_activo`: FC, FR y SpO₂ del paciente compuesto de la sesión, cada una con su procedencia; solo existe
  si la pantalla le da un lector (nunca crea al paciente).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Optional

from domain.physiology.narrator.privacy import DataOrigin
from domain.physiology.narrator.tools import NarratorTool
from educational import knowledge_base as kb

NO_PATIENT = "No hay paciente activo en esta sesión: no hay signos que leer."
SIGNOS = {"pulso": "news2_pulse_score", "frecuencia_respiratoria": "news2_respiratory_rate_score",
          "spo2_escala_1": "news2_spo2_scale1_score"}

SYSTEM_PROMPT = """Eres el tutor de BIOCORE, una plataforma educativa de fisiología para estudiantes de medicina.
Tienes herramientas que calculan o leen datos con métodos deterministas de BIOCORE. Reglas obligatorias:
1. Toda cifra y todo hecho que escribas sale del resultado de una herramienta. Cita la etiqueta del resultado entre
   corchetes, como aparece en él (por ejemplo, [H1]); para la teoría, cita además su clave (por ejemplo, [RCP2017]).
2. No calcules tú lo que una herramienta calcula (puntos NEWS2, mediciones del ECG): pídeselo a la herramienta.
3. Si ninguna herramienta da lo que hace falta, dilo y nombra qué falta. No completes el hueco con conocimiento propio.
4. Di la procedencia de los datos del paciente (simulación, sensor, arrastre…) y las limitaciones que traiga cada
   resultado.
5. Respeta al pie de la letra las «Decisiones de Luis» que devuelva la teoría.
6. Es un contexto educativo: no des diagnósticos, tratamientos ni indicaciones para una persona real.
7. Escribe en español, claro y breve, para un estudiante."""


def _theory_tool(db_path: Optional[Path]) -> NarratorTool:
    def run(inp: dict) -> dict:
        consulta = str(inp.get("consulta", "")).strip()
        kb.asegurar_base(db_path=db_path)
        frags = kb.buscar(consulta, limite=5, db_path=db_path) if consulta else []
        if not frags:
            return {"fragmentos": [], "motivo": kb.NO_DISPONIBLE}
        temas = list(dict.fromkeys((f["documento"], f["tema_id"]) for f in frags))
        decisiones = [d for doc, tema in temas for d in kb.decisiones_de(doc, tema, db_path=db_path)]
        return {"fragmentos": [{k: f[k] for k in ("tema_titulo", "subtema", "capa", "texto", "claves", "referencias")}
                               for f in frags],
                "decisiones_de_luis": decisiones}

    return NarratorTool(
        name="buscar_teoria_firmada",
        description="Busca en la teoría firmada de BIOCORE (temas citados que firmó Luis) y devuelve los fragmentos "
                    "que mejor responden, con sus claves de cita y sus referencias.",
        input_schema={"type": "object", "properties": {"consulta": {"type": "string", "description": "Términos a buscar"}},
                      "required": ["consulta"]},
        source="docs/contenido/teoria_citada*.md (firmados), vía educational/knowledge_base.py",
        limitations="Solo cubre los temas firmados; lo marcado «sin fuente verificada» no es una fuente.",
        errors="Lista vacía con el motivo «no disponible» si nada firmado responde.",
        origin=DataOrigin.SIMULADO, run=run)


def _news2_tool() -> NarratorTool:
    def run(inp: dict) -> dict:
        from clinical import calculators as c

        signo, valor = inp.get("signo"), inp.get("valor")
        if signo not in SIGNOS:
            return {"error": f"Signo desconocido: {signo!r}. Opciones: {', '.join(SIGNOS)}."}
        if not isinstance(valor, (int, float)) or isinstance(valor, bool):
            return {"error": "El valor debe ser un número."}
        return {"signo": signo, "valor": valor, "puntos": getattr(c, SIGNOS[signo])(valor), "fuente": c.NEWS2_CITATION}

    return NarratorTool(
        name="puntos_news2",
        description="Puntos NEWS2 de un signo vital con las tablas de la plataforma (pulso en lpm, frecuencia "
                    "respiratoria en respiraciones por minuto, SpO₂ escala 1 en %).",
        input_schema={"type": "object", "properties": {
            "signo": {"type": "string", "enum": list(SIGNOS)}, "valor": {"type": "number"}},
            "required": ["signo", "valor"]},
        source="clinical/calculators.py (NEWS2_CITATION: Royal College of Physicians 2017)",
        limitations="Un componente aislado, no el NEWS2 total; la SpO₂ escala 2 no está modelada.",
        errors="Error si el signo no es uno de los tres o el valor no es un número.",
        origin=DataOrigin.SIMULADO, run=run)


def _ecg_tool() -> NarratorTool:
    from src.signals.reference_recordings import ptbxl_12lead

    data = ptbxl_12lead()
    keys = sorted(data["records"])

    def run(inp: dict) -> dict:
        from src.signals.ecg import twelve_lead_validation as V
        from src.signals.ecg.twelve_lead_measure import analyze_twelve_lead

        key = inp.get("registro")
        if key not in data["records"]:
            return {"error": f"Registro desconocido: {key!r}."}
        rec = data["records"][key]
        rep = analyze_twelve_lead(rec["leads"], fs=data["fs"])
        r = lambda x, n=0: None if x is None else round(x, n) if n else round(x)
        return {
            "registro": key, "ecg_id": rec["ecg_id"],
            "frecuencia_cardiaca_lpm": r(rep.heart_rate_bpm, 1), "onda_p": rep.p_wave, "pr_ms": r(rep.pr_ms),
            "qrs_ms": r(rep.qrs_ms), "qtc_ms": r(rep.qtc_ms),
            "eje_qrs_grados": None if rep.axis is None else r(rep.axis.axis_degrees),
            "criterios_que_se_cumplen": [
                {"criterio": c.title, "detalle": c.detail, "fuente": c.source, "validacion": V.criterion_line(c.key)}
                for c in rep.criteria if c.met],
            "no_disponible": list(rep.unavailable),
            "fuente": f"Registro real de PTB-XL 1.0.3 (ecg_id {rec['ecg_id']}); {data['citation']}",
        }

    return NarratorTool(
        name="medir_ecg_12_derivaciones",
        description="Mide con el analizador de BIOCORE uno de los registros reales de 12 derivaciones de PTB-XL que "
                    "tiene la plataforma y dice qué criterios citados se cumplen.",
        input_schema={"type": "object", "properties": {"registro": {"type": "string", "enum": keys}},
                      "required": ["registro"]},
        source="src/signals/ecg/twelve_lead_measure.py sobre data/reference_signals/ptbxl_12lead.npz",
        limitations="Un método de medición propio, contrastado con 438 registros de PTB-XL: cada criterio trae cuánto "
                    "acertó. No devuelve la lectura de los cardiólogos de los infartos.",
        errors="Error si el registro no existe.",
        origin=DataOrigin.BASE_PUBLICA, run=run)


def _patient_tool(vitals_reader: Callable) -> NarratorTool:
    def run(inp: dict) -> dict:
        vitals = vitals_reader()
        if vitals is None or getattr(vitals, "patient_id", None) is None:
            return {"paciente": None, "motivo": NO_PATIENT}
        from app.utils.patient_banner import VITALS, vital_provenance_text

        out = {"paciente": vitals.short_id, "signos": {}}
        for key, label, _domain, _name, _component in VITALS:
            d = vitals.values.get(key)
            out["signos"][label] = ({"valor": None, "motivo": "el UPS no tiene este valor"} if d is None else
                                    {"valor": d.value, "unidad": d.unit,
                                     "procedencia": vital_provenance_text(d, vitals.origins.get(key))})
        return out

    return NarratorTool(
        name="leer_paciente_activo",
        description="Lee la FC, la FR y la SpO₂ del paciente activo de la sesión, cada una con su procedencia.",
        input_schema={"type": "object", "properties": {}},
        source="app/utils/patient_banner.py::read_active_vitals (paciente compuesto del UPS)",
        limitations="Escalares guardados, no en vivo; un valor arrastrado dice su edad.",
        errors="Sin paciente activo devuelve el motivo y ningún valor.",
        origin=DataOrigin.DESCONOCIDO, run=run)


def build_tools(vitals_reader: Optional[Callable] = None, kb_db_path: Optional[Path] = None) -> List[NarratorTool]:
    tools = [_theory_tool(kb_db_path), _news2_tool(), _ecg_tool()]
    if vitals_reader is not None:
        tools.append(_patient_tool(vitals_reader))
    return tools
