"""Escenarios citados -- FUENTE ÚNICA de los valores de los escenarios del simulador (tanda R6, 2026-12-02, Art. I).

Decisión de Luis (2026-12-02): «Estados citados». Cada escenario es uno o dos estados publicados (antes y después),
sin trayectoria inventada; los que no tienen fuente se retiraron (ejercicio, estrés, ansiedad, fatiga y convulsión).
Cada valor es la media o la mediana que da la fuente, tal cual; lo que la fuente no mide es None («sin dato») y no
se escribe al UPS. Evidencia y búsqueda: `docs/evolution/05_ESCENARIOS_CITADOS.md`.

Los escenarios de arritmia no viven aquí: su FC sale de registros de PTB-XL (`src/signals/ecg/arrhythmia_types.py`).
Módulo puro (sin imports del proyecto), como `arrhythmia_types.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Source:
    key: str
    citation: str
    pmid: str
    doi: str
    read: str            # «texto completo» o «resumen»: qué se leyó para tomar la cifra
    where: str           # tabla o apartado de donde sale la cifra
    statistic: str       # «media ± EE», «mediana», …

    @property
    def short(self) -> str:
        return f"{self.citation.split('.')[0]} (PMID {self.pmid}; {self.where}, {self.statistic})"


@dataclass(frozen=True)
class CitedState:
    key: str             # etiqueta del estado: es el «horizonte» del UPS (`:horizonte:<key>`)
    label: str           # lo que se ve
    population: str      # quiénes son, cuántos
    hr: Optional[float] = None
    respiratory_rate: Optional[float] = None
    spo2: Optional[float] = None
    ahi: Optional[float] = None
    note: str = ""


@dataclass(frozen=True)
class CitedScenario:
    key: str
    title: str
    source: Source
    states: Tuple[CitedState, ...]
    reading: str         # qué representa (y qué no) el escenario


HALLIWILL_2003 = Source(
    "halliwill2003",
    "Halliwill JR, Morgan BJ, Charkoudian N. Peripheral chemoreflex and baroreflex interactions in cardiovascular "
    "regulation in humans. J Physiol 2003;552(Pt 1):295-302. doi:10.1113/jphysiol.2003.050708",
    "12897165", "10.1113/jphysiol.2003.050708", "texto completo", "tablas 1 y 2", "media ± EE",
)
WOLFERTZ_2022 = Source(
    "wolfertz2022",
    "Wolfertz N, Böhm L, Keitel V, Hannappel O, Kümpers P, Bernhard M, Michael M. Epidemiology, management, and "
    "outcome of infection, sepsis, and septic shock in a German emergency department (EpiSEP study). Front Med "
    "2022;9:997992. doi:10.3389/fmed.2022.997992",
    "36325382", "10.3389/fmed.2022.997992", "texto completo", "tabla 1, al ingreso", "mediana",
)
FLATTET_2017 = Source(
    "flattet2017",
    "Flattet Y, et al. Determining prognosis in acute exacerbation of COPD. Int J Chron Obstruct Pulmon Dis "
    "2017;12:467-475. doi:10.2147/COPD.S122382",
    "28203070", "10.2147/COPD.S122382", "texto completo", "tabla 1, signos al ingreso", "mediana",
)
BOULOUKAKI_2025 = Source(
    "bouloukaki2025",
    "Bouloukaki I, et al. Polysomnography differences between sleepy and non-sleepy obstructive sleep apnea (OSA) "
    "patients. Healthcare 2025;13(5):478. doi:10.3390/healthcare13050478",
    "40077040", "10.3390/healthcare13050478", "texto completo", "tabla 2", "media ± DE",
)

_REST = CitedState(
    "normoxia", "Reposo en normoxia", "12 adultos sanos de 19 a 36 años, supinos, en laboratorio",
    hr=61.2, respiratory_rate=12.9, spo2=98.8,
)

SCENARIOS: Dict[str, CitedScenario] = {s.key: s for s in (
    CitedScenario(
        "healthy", "Sano", HALLIWILL_2003, (_REST,),
        "El estado basal en normoxia de 12 adultos sanos en un laboratorio. No es «el adulto normal»: es la media de "
        "ese grupo.",
    ),
    CitedScenario(
        "hypoxia", "Hipoxia", HALLIWILL_2003,
        (_REST, CitedState(
            "hipoxia", "Hipoxia isocápnica (SpO₂ objetivo 85 %)", "las mismas 12 personas",
            hr=74.7, respiratory_rate=14.1, spo2=85.7,
            note="Hipoxia inducida en el laboratorio, con el CO₂ mantenido constante.",
        )),
        "Las mismas personas antes y durante una hipoxia de laboratorio: la diferencia es la respuesta de la FC y "
        "de la respiración a la hipoxia, no la evolución de una enfermedad.",
    ),
    CitedScenario(
        "infection", "Infección", WOLFERTZ_2022,
        (CitedState("infeccion", "Infección sin sepsis, al llegar a urgencias", "1103 pacientes",
                    hr=90.0, respiratory_rate=18.0, spo2=97.0),),
        "La mediana de los pacientes con infección sin sepsis (Sepsis-3) de un servicio de urgencias alemán.",
    ),
    CitedScenario(
        "sepsis", "Sepsis", WOLFERTZ_2022,
        (CitedState("sepsis", "Sepsis, al llegar a urgencias", "133 pacientes",
                    hr=99.0, respiratory_rate=18.0, spo2=96.0),
         CitedState("choque_septico", "Choque séptico, al llegar a urgencias", "42 pacientes",
                    hr=110.0, respiratory_rate=20.0, spo2=94.0)),
        "Dos grupos distintos del mismo estudio (sepsis y choque séptico, Sepsis-3), no la evolución de una persona.",
    ),
    CitedScenario(
        "copd", "EPOC", FLATTET_2017,
        (CitedState("exacerbacion", "Exacerbación de EPOC, al ingreso", "335 pacientes (FC) y 322 (FR)",
                    hr=98.0, respiratory_rate=24.0,
                    note="La fuente no da la SpO₂."),),
        "La mediana de los pacientes ingresados por una exacerbación de EPOC en un hospital de Ginebra.",
    ),
    CitedScenario(
        "apnea", "Apnea del sueño", BOULOUKAKI_2025,
        (CitedState("aos_grave", "Apnea obstructiva grave (IAH ≥ 30) sin somnolencia (ESS ≤ 10)",
                    "subgrupo de 704 pacientes con AOS grave", spo2=91.0, ahi=55.0,
                    note="SpO₂ media del registro; la mínima fue 78 ± 7 %. La fuente no da FC ni FR."),),
        "Lo que mide una polisomnografía en la apnea obstructiva grave: el IAH y la saturación. No es un evento "
        "apneico aislado.",
    ),
    CitedScenario(
        "hypertension", "Hipertensión", Source(
            "sin_fuente_fc", "Sin fuente con la FC de vigilia de un grupo hipertenso", "", "", "", "", "",
        ),
        (CitedState("hipertension", "Hipertensión", "—",
                    note="Solo las referencias de presión citadas (`BLOOD_PRESSURE_REFERENCES`); sin FC, FR ni SpO₂."),),
        "Las referencias de presión ya citadas en la plataforma; no se encontró una FC de vigilia con su cifra.",
    ),
)}

RETIRED = ("exercise", "stress", "anxiety", "fatigue", "seizure")
RETIRED_REASON = ("Se retiró el 2026-12-02 (escenarios citados): no se encontró una fuente con los signos vitales "
                  "de un grupo que se pudiera leer.")


def get(key: str) -> CitedScenario:
    try:
        return SCENARIOS[key]
    except KeyError:
        raise ValueError(f"Escenario citado desconocido: {key!r}. Disponibles: {sorted(SCENARIOS)}") from None


def state(scenario_key: str, state_key: str) -> CitedState:
    for s in get(scenario_key).states:
        if s.key == state_key:
            return s
    raise ValueError(f"{scenario_key!r} no tiene el estado {state_key!r}")


def state_keys() -> Tuple[str, ...]:
    """Todas las etiquetas de estado (son los «horizontes» que el UPS puede llevar)."""
    out = []
    for s in SCENARIOS.values():
        out += [st.key for st in s.states if st.key not in out]
    return tuple(out)


def _fmt(v: Optional[float], unit: str) -> str:
    return "sin dato" if v is None else (f"{v:.0f} {unit}" if float(v).is_integer() else f"{v:.1f} {unit}")


def declare(scenario_key: str) -> str:
    """Texto (markdown) que la UI muestra: los estados con sus valores, quiénes son y la fuente."""
    s = get(scenario_key)
    rows = ["| Estado | Quiénes | FC | FR | SpO₂ | IAH |", "|---|---|---|---|---|---|"]
    for st in s.states:
        rows.append(f"| {st.label} | {st.population} | {_fmt(st.hr, 'lpm')} | {_fmt(st.respiratory_rate, 'rpm')} | "
                    f"{_fmt(st.spo2, '%')} | {_fmt(st.ahi, '/h')} |")
    notes = " ".join(st.note for st in s.states if st.note)
    src = (f"Fuente: {s.source.citation} (PMID {s.source.pmid}; {s.source.where}, {s.source.statistic}, leída en "
           f"{s.source.read}).") if s.source.pmid else s.source.citation + "."
    return f"**{s.title}.** {s.reading}\n\n" + "\n".join(rows) + (f"\n\n{notes}" if notes else "") + f"\n\n{src}"
