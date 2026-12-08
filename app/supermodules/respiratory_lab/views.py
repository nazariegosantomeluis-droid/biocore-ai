"""Vistas compartidas del laboratorio respiratorio: referencias clínicas, cuestionario e información educativa.

Validación de simulaciones (2026-12-02, Art. I): se borraron las tarjetas, las notas y «Guardar al gemelo» del
generador respiratorio (no implementaba un modelo publicado y validado). La señal del laboratorio es un registro real
(`app/instruments/respiracion.py`); la pregunta del cuestionario sobre la señal lee su FR, y la de contar apneas se
retiró (el registro no tiene flujo oronasal: no hay apneas que contar).
"""

from typing import Optional

import streamlit as st

from clinical.calculators import NEWS2_CITATION
from educational.quiz_bank import numeric_choices

EDUCATION_CITATION = (
    "Epstein LJ, Kristo D, Strollo PJ Jr, et al. Clinical guideline for the evaluation, management and long-term care of "
    "obstructive sleep apnea in adults. J Clin Sleep Med 2009;5(3):263–276 (AASM)"
)
APNEA_CITATION = "Berry RB et al. J Clin Sleep Med 2012;8(5):597–619 (AASM): caída ≥ 90 % de la excursión durante ≥ 10 s"


def render_calculator_link(decorated: bool = True) -> None:
    """Enlace a la calculadora de severidad (el lab no categoriza: su registro dura minutos). `decorated` se acepta
    por compatibilidad (T4: sin emoji en una estación); desde el cierre de la Fase 1 el enlace nunca lleva emoji."""
    st.caption(
        "La severidad de la apnea del sueño se calcula con un índice **por hora de sueño** (Epstein 2009); este laboratorio no la "
        "muestra porque su registro dura minutos."
    )
    from app.utils import navigation as nav

    nav.link("calculadoras", "Abrir la calculadora de severidad (Calculadoras clínicas → Escalas)")



def render_clinical_references() -> None:
    """Pestaña «Referencias Clínicas» del laboratorio (tanda 1 de la fase 1: movida aquí SIN cambiar el texto, para
    que también se lea desde Aprender)."""
    st.markdown("### Referencias clínicas")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(f"""
        #### Frecuencia respiratoria y SpO₂ según NEWS2

        Puntos NEWS2 de la FR: **12–20 resp/min: 0**; 9–11: 1; 21–24: 2; ≤ 8: 3; ≥ 25: 3. Puntos de la SpO₂ (escala 1):
        **≥ 96 %: 0**; 94–95: 1; 92–93: 2; ≤ 91: 3. Es una puntuación de alerta, no una etiqueta diagnóstica: fuera de 12–20
        se dice «fuera de 12–20 (NEWS2)».

        *Fuente: {NEWS2_CITATION}*

        #### Patrones

        - **Apnea (Berry 2012, AASM):** caída ≥ 90 % de la excursión del flujo respecto a la línea basal previa durante ≥ 10 s
        - **Cheyne-Stokes (Berry 2012):** ≥ 3 apneas/hipopneas centrales consecutivas separadas por un cambio creciente y decreciente
          de la amplitud, con ciclo ≥ 40 s (típicamente 45–90 s) y ≥ 5 por hora en ≥ 2 h de registro
        """)

    with col2:
        st.markdown(f"""
        #### Clasificación de la apnea por esfuerzo

        Berry 2012 (§4.1.1, AASM): la clasificación de una apnea como obstructiva, mixta o central **se basa en el esfuerzo
        respiratorio**. Todas cumplen la misma regla de apnea (caída ≥ 90 % de la excursión del flujo durante ≥ 10 s).

        - **Central (Berry 2012):** esfuerzo ausente en todo el evento
        - **Obstructiva (Berry 2012):** esfuerzo presente en todo el evento; Berry 2012 señala que el movimiento paradójico del tórax y el
          abdomen se observa a menudo durante una apnea u hipopnea obstructiva
        - **Mixta (Berry 2012):** esfuerzo ausente al principio del evento, que se reanuda en la segunda parte
        - **Obesidad:** Epstein 2009 incluye la obesidad (IMC > 35) entre los pacientes de alto riesgo que deben evaluarse
          para apnea obstructiva del sueño
        - **Obstructiva, mecanismo (Epstein 2009):** los signos, síntomas y consecuencias son resultado directo del colapso
          repetitivo de la vía aérea superior

        #### Severidad por índice de eventos por hora

        Se calcula con la calculadora de **Calculadoras Clínicas → Escalas** (Epstein 2009): es un índice por hora de
        sueño y este laboratorio solo registra minutos.

        *Fuente: {EDUCATION_CITATION}*
        """)

    st.markdown("---")

    st.markdown(f"""
    #### Implicaciones clínicas (texto educativo; no se deriva de la señal del registro)

    La guía de práctica clínica de la AASM pide evaluar, en una persona con apnea obstructiva del sueño, las condiciones
    secundarias que pueden aparecer como resultado de ella: hipertensión, accidente cerebrovascular, infarto de
    miocardio, cor pulmonale, menor alerta diurna y accidentes de tráfico.

    **Opciones de tratamiento que enumera la guía** (la estrategia la decide un clínico con la persona, caso a caso):
    dispositivos de presión positiva en la vía aérea (CPAP), dispositivos orales, tratamientos conductuales (pérdida de
    peso, ejercicio, terapia posicional, evitar alcohol y sedantes antes de dormir), cirugía y tratamientos adyuvantes.

    *Fuente: {EDUCATION_CITATION}*
    """)



# ------------------------------------------------------------------------------------------------- cuestionario
# Tanda 1 de la fase 1 (2026-11-15, Art. I): el cuestionario se respondía solo. Las tres preguntas conceptuales llevaban
# «✓» en el texto de la opción correcta, que además venía preseleccionada, y la corrección («✅ Correcto») aparecía antes
# de que el estudiante eligiera nada; las dos numéricas también preseleccionaban la primera opción. Ahora: ninguna opción
# preseleccionada (`index=None`), ningún «✓» en las opciones (la correcta se guarda aparte y no siempre es la primera) y
# ninguna corrección hasta que el estudiante responde. Los textos de las preguntas y de la corrección no cambiaron.
CONCEPT_QUIZ = {
    "Diferenciación Apnea": dict(
        question="""
        **Pregunta:** Según Berry 2012 (AASM), ¿en qué se basa la clasificación de una apnea como obstructiva, mixta o central?

        Pista: mira la pared torácica y el movimiento abdominal durante las apneas.
        """,
        options=[
            "En la duración: las centrales duran 10 s o más y las obstructivas menos",
            "En el esfuerzo respiratorio",
            "En la caída del flujo: las centrales caen ≥ 90 % y las obstructivas ≥ 30 %",
        ],
        correct=1,
        ok=("✅ Correcto: Berry 2012 (§4.1.1) clasifica la apnea según el esfuerzo respiratorio. En este laboratorio, "
            "central = esfuerzo ausente en todo el evento, obstructiva = esfuerzo presente en todo el evento y mixta = "
            "ausente al principio y se reanuda después."),
        wrong=("❌ Incorrecto: todas las apneas cumplen la misma regla: caída ≥ 90 % de la excursión del flujo durante ≥ 10 s "
               "(Berry 2012); una caída de ≥ 30 % es el criterio de hipopnea, no de apnea. Lo que las separa es el esfuerzo "
               "respiratorio."),
    ),
    "Factores de Riesgo": dict(
        question="""
        **Pregunta:** Según la guía de la AASM (Epstein 2009), ¿cuál de estos pacientes pertenece a un grupo de ALTO RIESGO
        que debe evaluarse para apnea obstructiva del sueño?
        """,
        options=[
            "Una persona de 25 años con IMC 22, sin síntomas ni otras condiciones",
            "Una persona sana que viaja como pasajera",
            "Una persona con obesidad (IMC > 35)",
        ],
        correct=2,
        ok=("✅ Correcto: la guía de la AASM (Epstein 2009) lista como alto riesgo la obesidad (IMC > 35), la insuficiencia "
            "cardíaca congestiva, la fibrilación auricular, la hipertensión refractaria al tratamiento, la diabetes tipo 2, "
            "el ACV, las disritmias nocturnas, la hipertensión pulmonar, las poblaciones de conducción de alto riesgo y la "
            "evaluación previa a cirugía bariátrica."),
        wrong=("❌ Incorrecto: esa persona no figura en la lista de alto riesgo de la guía de la AASM (Epstein 2009: obesidad "
               "con IMC > 35, insuficiencia cardíaca congestiva, fibrilación auricular, hipertensión refractaria, diabetes "
               "tipo 2, ACV, disritmias nocturnas, hipertensión pulmonar, conducción de alto riesgo, cirugía bariátrica)."),
    ),
    "Correlación cardiovascular (guía AASM)": dict(
        question="""
        **Pregunta:** ¿Qué condiciones del ritmo cardíaco figuran entre los pacientes de alto riesgo que la guía de la AASM
        (Epstein 2009) pide evaluar para apnea obstructiva del sueño?
        """,
        options=[
            "Ninguna: la guía no menciona alteraciones del ritmo cardíaco",
            "Fibrilación auricular y disritmias nocturnas",
            "Solo la taquicardia sostenida",
        ],
        correct=1,
        ok=("✅ Correcto: la fibrilación auricular y las disritmias nocturnas figuran en la lista de alto riesgo de la guía. "
            "Berry 2012 añade que un estudio con la definición de hipopnea de ≥ 3 % de desaturación encontró asociación "
            "entre el índice de eventos y la fibrilación auricular o la ectopia ventricular compleja en hombres mayores "
            "sin insuficiencia cardíaca declarada."),
        wrong=("❌ Incorrecto: la guía de la AASM (Epstein 2009) sí las menciona: la fibrilación auricular y las disritmias "
               "nocturnas están en su lista de pacientes de alto riesgo."),
    ),
}
SIGNAL_QUIZ = ("Frecuencia de esta señal",)


# Calibración de la confianza (2026-11-17; `app/utils/confidence.py`). Aquí la respuesta se corrige al elegirla, así que
# la confianza se pide ANTES de las opciones y se guarda al responder: cambiarla después no cuenta. Todo el cuestionario
# es del concepto `respiracion_y_apnea` del contrato `session_learning`.
QUIZ_CONCEPT = "respiracion_y_apnea"
QUIZ_BANK = "respiratorio"


def _confidence_first(key: str):
    from app.utils.confidence import CONFIDENCE_FIRST_HINT, render_confidence_input

    st.caption(CONFIDENCE_FIRST_HINT)
    return render_confidence_input(key=key)


def _record(item: str, correct: bool, confidence, label: str) -> None:
    from app.utils.confidence import record_answer

    record_answer(f"{QUIZ_BANK}:{item}", QUIZ_CONCEPT, correct, confidence, mark=(QUIZ_BANK, item), label=label)


def render_quiz(analysis=None, key_prefix: str = "") -> None:
    """Cuestionario del laboratorio. Con `analysis` (el registro actual: `respiratory_rate`, `respiratory_rate_rounded`)
    incluye la pregunta de la FR de la señal; sin él (p. ej. desde Practicar) solo las tres conceptuales."""
    st.markdown("### Cuestionario interactivo: apnea del sueño")
    options = list(CONCEPT_QUIZ)
    if analysis is not None:
        options += list(SIGNAL_QUIZ)
    quiz_type = st.radio("Seleccionar Tipo de Pregunta:", options, key=f"{key_prefix}resp_quiz_type" if key_prefix else None)
    if analysis is None:
        st.caption("La pregunta sobre la frecuencia de la señal está en el laboratorio respiratorio, porque su respuesta "
                   "sale del registro real que estás viendo.")

    if quiz_type == "Frecuencia de esta señal":
        st.info("**Pregunta:** ¿Cuál es la frecuencia respiratoria de la señal actual (redondeada al entero)?")
        correct = analysis.respiratory_rate_rounded
        if correct is None:
            st.warning("La frecuencia no está disponible en este registro: no hay pregunta que responder.")
            return
        # Integración 2026-11-16 (Art. I): con `sorted({c, c+4, c-4, c+9})` la correcta quedaba casi siempre segunda;
        # `numeric_choices` reparte su lugar (determinista por el valor, para que no cambie en cada rerun).
        choices = numeric_choices(correct, 4, f"fr:{correct}", minimum=1)
        confidence = _confidence_first(f"{key_prefix}resp_quiz_fr_confidence")
        picked = st.radio("Tu respuesta (resp/min):", choices, index=None, key=f"{key_prefix}resp_quiz_fr")
        if picked is None:
            return
        _record(f"fr:{correct}", picked == correct, confidence,
                f"Frecuencia del registro real (respuesta: {correct}/min)")
        if picked == correct:
            from app.instruments.respiracion import fr_band_text

            st.success(f"✅ Correcto: {analysis.respiratory_rate:.1f}/min contada respiración por respiración; "
                       f"{fr_band_text(correct)}.")
        else:
            st.error("❌ Incorrecto: mide cuánto dura una respiración (de un pico al siguiente): FR = 60 / esa duración "
                     "(s).")
        return

    item = CONCEPT_QUIZ[quiz_type]
    st.info(item["question"])
    confidence = _confidence_first(f"{key_prefix}resp_quiz_{quiz_type}_confidence")
    answer = st.radio("Tu respuesta:", item["options"], index=None, key=f"{key_prefix}resp_quiz_{quiz_type}")
    if answer is None:
        return
    _record(f"concepto:{quiz_type}", answer == item["options"][item["correct"]], confidence, quiz_type)
    if answer == item["options"][item["correct"]]:
        st.success(item["ok"])
    else:
        st.error(item["wrong"])


def render_education_topics() -> None:
    """«Información educativa» del laboratorio (tanda 1 de la fase 1: movida aquí SIN cambiar el texto; el
    laboratorio la sigue mostrando en su barra lateral y Aprender la muestra en la página)."""
    st.markdown("### Información educativa")

    edu_section = st.radio("Seleccionar Tema:", [
        "Introducción",
        "Patrones Clínicos",
        "Apnea del Sueño",
        "Correlación cardiovascular (guía AASM)"
    ], key="edu_sidebar")

    if edu_section == "Introducción":
        st.markdown("""
        #### ¿Cómo se mide? (Berry 2012, AASM)

        - **Flujo de aire:** sensor térmico oronasal (termistor, termopar o PVDF)
        - **Esfuerzo respiratorio:** cinturones toracoabdominales
        - **Oxígeno:** pulsioximetría (SpO2)

        Este laboratorio muestra el canal de respiración de un registro real, sin flujo oronasal ni oximetría.
        """)

    elif edu_section == "Patrones Clínicos":
        st.markdown("""
        #### Frecuencia respiratoria (NEWS2)

        - 12–20 resp/min: 0 puntos
        - 9–11 resp/min: 1 punto; 21–24: 2 puntos
        - ≤ 8 o ≥ 25 resp/min: 3 puntos
        - Fuera de 12–20 se dice «fuera de 12–20 (NEWS2)», sin etiqueta diagnóstica

        **Cheyne-Stokes (Berry 2012):**
        - Se puntúa con ≥ 3 apneas/hipopneas centrales consecutivas con ciclo ≥ 40 s y ≥ 5 por hora en ≥ 2 h de registro
        - Puede reflejar una insuficiencia cardíaca congestiva no reconocida
        """)

    elif edu_section == "Apnea del Sueño":
        st.markdown("""
        #### Datos de la guía AASM (Epstein 2009)

        - **Prevalencia:** al menos 2–4 % de la población adulta
        - **Condiciones secundarias que la guía pide evaluar:** hipertensión, ACV, infarto de miocardio, cor pulmonale,
          menor alerta diurna y accidentes de tráfico

        **Síntomas que la guía pide evaluar:**
        - Apneas presenciadas
        - Ronquido
        - Ahogo o asfixia nocturnos
        - Somnolencia excesiva no explicada por otros factores

        **Diagnóstico:** la guía acepta dos métodos objetivos: polisomnografía en laboratorio y monitores portátiles en casa
        """)

    else:  # Correlación
        st.markdown("""
        #### Correlación cardiovascular (guía AASM)

        - Epstein 2009: las consecuencias de la apnea obstructiva del sueño son resultado directo de las alteraciones que produce
          el colapso repetitivo de la vía aérea superior: fragmentación del sueño, hipoxemia, hipercapnia, grandes oscilaciones
          de la presión intratorácica y aumento de la actividad simpática
        - La fibrilación auricular y las disritmias nocturnas figuran entre los pacientes de alto riesgo que se evalúan para AOS
        - Berry 2012 cita un estudio que asoció el índice de eventos con fibrilación auricular o ectopia ventricular compleja
          en hombres mayores sin insuficiencia cardíaca declarada
        """)
