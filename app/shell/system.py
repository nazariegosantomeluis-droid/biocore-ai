"""Diagnóstico del sistema, en Ajustes (Foundation Release, 2026-12-07; brief §5 y §13, «System Settings y Diagnostics»).

Todo se lee en el momento de abrir la página; nada es un estado guardado ni supuesto. Lo que no se puede saber desde
aquí se dice: por ejemplo, si la clave de IA funciona solo se sabe al usarla (Ajustes la verifica al guardarla), y un
puerto serie listado no dice qué placa tiene conectada hasta que un laboratorio lo abre.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

import streamlit as st

# (apartado, valor, detalle). El texto de cada apartado es el que la prueba busca.
Row = Tuple[str, str, str]


def _code_rows() -> List[Row]:
    from app.utils import version as app_version

    return [("Versión del código", app_version.version_text(),
             "Si difiere de la versión con la que arrancó el proceso, el pie de cada página pide reiniciar.")]


def _database_rows() -> List[Row]:
    from domain.physiology.state import db as ups_db

    path = Path(ups_db.DEFAULT_DB_PATH)
    if not path.exists():
        return [("Base de datos", f"todavía no existe ({path.name})",
                 "Se crea la primera vez que se guarda un estado al gemelo."),
                ("Pacientes guardados", "sin dato", "No hay base de datos todavía.")]
    size_kb = path.stat().st_size / 1024
    count = _patient_count()
    return [("Base de datos", f"{path.name} · {size_kb:.0f} kB",
             "SQLite en esta computadora o, si la app corre en internet, en el servidor (compartida y temporal)."),
            ("Pacientes guardados", "sin dato" if count is None else str(count),
             "Pacientes del UPS en esta base." if count is not None else "No se pudo leer la base.")]


def _patient_count() -> Optional[int]:
    try:
        from sqlalchemy import func, select

        from app.utils.patient_session import get_active_session_factory
        from domain.physiology.state.models import PatientRecord

        with get_active_session_factory()() as session:
            return int(session.execute(select(func.count()).select_from(PatientRecord)).scalar_one())
    except Exception:
        return None


def _ai_rows() -> List[Row]:
    from app.shell.context_bar import ai_state_text

    return [("IA", ai_state_text(),
             "Que la clave funcione solo se sabe al usarla: Ajustes la verifica con el proveedor al guardarla.")]


def _port_rows() -> List[Row]:
    try:
        from hardware.ecg_plugplay.ports import system_ports

        ports = system_ports()
    except Exception as exc:                                # pyserial ausente o el sistema no deja listar
        return [("Puertos serie", "sin dato", f"No se pudieron listar: {exc}")]
    if not ports:
        return [("Puertos serie", "ninguno", "No hay ninguna placa conectada por USB en este momento.")]
    names = ", ".join(p.device for p in ports)
    return [("Puertos serie", f"{len(ports)}: {names}",
             "Un puerto listado no dice qué placa tiene: cada laboratorio la reconoce al abrirlo («Buscar»).")]


def system_rows() -> List[Row]:
    return _code_rows() + _database_rows() + _ai_rows() + _port_rows()


def render_system_page() -> None:
    from app.utils.design_system import render_module_header

    render_module_header("Diagnóstico del sistema")
    st.caption("Leído al abrir esta página. Para volver a leer, recárgala.")
    for title, value, detail in system_rows():
        with st.container(border=True):
            st.markdown(f"**{title}**: {value}")
            st.caption(detail)
