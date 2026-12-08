"""Los siete espacios del menú y la página de cada uno (decisión de Luis del 2026-12-07: «Los del brief, en español»).

Reemplaza los cinco destinos de la T5 (Hoy, Ruta, Paciente, Biblioteca y Ajustes). Ninguna dirección cambia: las
páginas siguen abriendo en su `url_path`; lo que cambia es el espacio que las agrupa en el menú y en las migas de pan.
Los nombres siguen el manual de marca v1.1 (p. 7): descriptivos, en español, sin «AI» ni «OS».

`PAGES` es la única tabla de páginas: `app/main.py` le pone a cada una su función, y la paleta de comandos busca en
ella. Una página nueva se agrega aquí, en `_RENDERERS` de `app/main.py` y en `NAV_ICONS` (su ícono).
"""

from __future__ import annotations

from typing import Dict, Sequence, Tuple

# (url_path del espacio, nombre). El orden es el del menú.
SPACES: Sequence[Tuple[str, str]] = (
    ("inicio", "Hoy"),
    ("paciente", "Paciente"),
    ("laboratorios", "Laboratorios"),
    ("ruta", "Ruta"),
    ("biblioteca", "Biblioteca"),
    ("pregunta", "Pregunta a Biocore"),
    ("ajustes", "Ajustes"),
)
SPACE_TITLE: Dict[str, str] = dict(SPACES)

# Qué se hace en cada espacio (la paleta de comandos busca también aquí). Solo describe; ninguna afirmación clínica.
SPACE_DESCRIPTIONS: Dict[str, str] = {
    "inicio": "El estado de tu paciente y por dónde seguir.",
    "paciente": "El gemelo digital de tu paciente, su historia y el taller 3D.",
    "laboratorios": "Mide con un instrumento: ECG, EEG, EMG, respiración, variabilidad cardiaca, sensores en vivo y "
                    "calculadoras clínicas.",
    "ruta": "Unidades por sistema y práctica libre: quiz, casos y desafíos.",
    "biblioteca": "Teoría firmada y sus fuentes.",
    "pregunta": "Pregunta y la IA responde solo con la teoría firmada y las herramientas de Biocore, citando cada dato.",
    "ajustes": "Clave de IA, diagnóstico del sistema y textos legales.",
}

# (url_path del espacio, url_path de la página, título). Los títulos son los del manual de marca v1.1.
PAGES: Sequence[Tuple[str, str, str]] = (
    ("inicio", "inicio", "Hoy"),
    ("paciente", "paciente", "Paciente"),
    ("paciente", "gemelo", "Gemelo digital"),
    ("paciente", "pacientes", "Pacientes"),
    ("paciente", "comparar", "Comparar pacientes"),
    ("paciente", "modelo-3d", "Taller 3D"),
    ("laboratorios", "laboratorios", "Laboratorios"),
    ("laboratorios", "ecg", "ECG"),
    ("laboratorios", "multisensor", "Fusión de sensores"),
    ("laboratorios", "respiratorio", "Respiración"),
    ("laboratorios", "eeg", "EEG"),
    ("laboratorios", "emg", "EMG"),
    ("laboratorios", "hrv", "Variabilidad cardiaca"),
    ("laboratorios", "biomarcadores", "Biomarcadores"),
    ("laboratorios", "calculadoras", "Calculadoras clínicas"),
    ("ruta", "ruta", "Ruta"),
    ("ruta", "quiz", "Quiz de la Academia"),
    ("ruta", "caso-ciego", "Caso ciego"),
    ("ruta", "desafio-ecg", "Desafío ECG de 12 derivaciones"),
    ("ruta", "caso-guiado", "Caso guiado de ECG"),
    ("ruta", "cuestionarios", "Cuestionarios de los laboratorios"),
    ("ruta", "casos-simulador", "Casos clínicos del simulador"),
    ("ruta", "what-if", "¿Qué pasa si…?"),
    ("ruta", "detective", "Detective fisiológico"),
    ("ruta", "mi-sesion", "Tu aprendizaje en esta sesión"),
    ("biblioteca", "biblioteca", "Biblioteca"),
    ("biblioteca", "temas", "Temas"),
    ("biblioteca", "teoria", "Teoría (Academia)"),
    ("biblioteca", "referencias", "Referencias de los laboratorios"),
    ("biblioteca", "ecg-3d", "ECG en 3D"),
    ("biblioteca", "bibliografia", "Bibliografía"),
    ("pregunta", "pregunta", "Pregunta a Biocore"),
    ("ajustes", "ajustes", "Ajustes"),
    ("ajustes", "sistema", "Diagnóstico del sistema"),
    ("ajustes", "terminos", "Términos y condiciones"),
    ("ajustes", "privacidad", "Aviso de privacidad"),
)

# Retiradas (decisiones de Luis): la dirección abre y dice por qué, pero ningún espacio la enlaza ni la paleta la ofrece.
# Biomarcadores (2026-11-19) y «¿Qué pasa si…?» (R11, 2026-12-03: calificaba contra el lazo cerrado no validado).
RETIRED = frozenset({"biomarcadores", "what-if"})

SPACE_OF: Dict[str, str] = {url: space for space, url, _title in PAGES}
TITLE_OF: Dict[str, str] = {url: title for _space, url, title in PAGES}


def is_space(url: str) -> bool:
    return url in SPACE_TITLE
