"""EEG-Neuro-Lab — integra la página EEG original en la pestaña Clínica
y añade las demás vistas requeridas.
"""

import os
import runpy
import streamlit as st

from app.utils.design_system import SYSTEM_OF_PAGE, render_module_header, render_section_header, render_error_state, render_empty_state

# Reubicado (Tanda de eliminación de pages_legacy, Movimiento 1, 2026-07-13):
# antes apuntaba a app/pages_legacy/8_🧠_EEG-Neuro-Lab.py — mismo contenido,
# copiado tal cual a page_content.py junto a este archivo, sin cambiar una línea.
MODULE_EMOJI = os.path.join(os.path.dirname(__file__), 'page_content.py')

def render_views():
    # Consolidación, Tanda 1 (2026-07-13): la pestaña "IA" se eliminó — era una
    # sola línea estática ("Modelos para detección de crisis y herramientas
    # explicables") sin ningún cálculo detrás (Art. I). La Vista Clínica real
    # (tabs[0]) no se tocó.
    # Capa 2, Fase 2.2, Ejecución 2 (2026-08-21): "Educativa"/"Investigación"/
    # "Simulación"/"Gemelo Digital" retiradas -- eran header+write sin
    # contenido (fachada de estructura, R1/R3); llenarlas habría requerido
    # fabricar análisis de bandas/conectividad/simuladores que no existen hoy
    # en el repo. Candidatas a contenido futuro, ver CHANGELOG.md.
    # Fase 2.3 Tanda 3 (2026-08-29): título de módulo con el sistema
    # compartido -- este módulo no tenía ninguno propio.
    # Consolidación Visual Tanda 1 (2026-09-20): el subtítulo se movió aquí
    # desde `page_content.py`, que dibujaba su propio "# 🧠 EEG Neuro Lab"
    # + subtítulo por separado -- título triplicado por carga de página
    # (este `<h1>`, el `<h2>` de "Vista Clínica" abajo, y el `# ` propio de
    # page_content.py). Bug de renderizado, no estética -- ver CHANGELOG.md.
    # Consolidación Visual, Tanda Final (2026-09-22): `validation=None`
    # EXPLÍCITO, firmado por el experto -- no un olvido. EEG Neuro Lab es
    # un contenedor MIXTO: DAR/TBR llevan cita clínica real (Claassen/
    # Boksem, marco de severidad), χ está en observación (Gao/Voytek,
    # marco de estado neutro, sin badge de validación de módulo). Una
    # sola etiqueta de módulo mentiría sobre alguna de esas partes --
    # los badges por-métrica (`render_metric_card`, ya en la vista en
    # vivo desde Tanda 3) hacen el trabajo fino que un `validation=`
    # único no puede.
    render_module_header(
        "Laboratorio de EEG",
        subtitle="Laboratorio de señales electroencefalográficas y análisis de ondas cerebrales",
        validation=None,
        system=SYSTEM_OF_PAGE["eeg"],        # identidad v2, fase 3: «Cerebro» arriba del título (§3.5)
    )
    # 2026-11-14: pestaña del tutorial de EEG en vivo (equipos, electrodos, conexión, estados, calidad y una
    # práctica con simulador). Tiene contenido propio, no es un contenedor vacío como las retiradas en la Fase 2.2.
    from app.supermodules.eeg_neuro_lab.live_source import TUTORIAL_TAB

    tabs = st.tabs(["Clínica", TUTORIAL_TAB])

    with tabs[0]:
        render_section_header("Vista Clínica")
        if os.path.exists(MODULE_EMOJI):
            try:
                runpy.run_path(MODULE_EMOJI, run_name='__main__')
            except Exception as e:
                render_error_state("No se pudo renderizar la Vista Clínica del Laboratorio de EEG.", exception=e)
        else:
            render_empty_state("Laboratorio de EEG no encontrado", action="verifica la instalación del módulo")

    with tabs[1]:
        try:
            from app.supermodules.eeg_neuro_lab.live_tutorial import render_live_tutorial
            render_live_tutorial()
        except Exception as e:
            render_error_state("No se pudo renderizar el tutorial de EEG en vivo.", exception=e)


def main():
    render_views()


def run():
    """Wrapper entrypoint compatible with importing as `run` from supermodules.

    NOTA (2026-07-03): antes había también un `try: main() except ...` a nivel
    de módulo, que se ejecutaba una vez al importar y otra vez aquí — doble
    renderizado la primera vez que se importaba el módulo en un proceso. Se
    eliminó; `run()` es ahora el único punto de entrada, igual que en
    twin_shell/academia."""
    try:
        main()
    except Exception as e:
        render_error_state("No se pudo cargar el Laboratorio de EEG.", exception=e)
