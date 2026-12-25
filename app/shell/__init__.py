"""El marco común de la app (Foundation Release del espacio de trabajo, 2026-12-07).

- `spaces`: los siete espacios del menú y qué página vive en cada uno (única fuente; `app/main.py` la usa).
- `menu`: el menú lateral propio, con los siete espacios y los cuatro sistemas bajo Laboratorios (identidad v2).
- `context_bar`: la barra de contexto con el paciente activo, la procedencia de cada valor y el estado de la IA.
- `palette`: la paleta de comandos (Ctrl/Cmd + K) para abrir cualquier página por nombre.
- `system`: el diagnóstico del sistema, en Ajustes.

Decisiones de Luis (2026-12-07): «Dentro de Streamlit» y «Los del brief, en español». Auditoría y plan en
`docs/evolution/07_AUDITORIA_WORKSPACE.md`. Nada de este paquete calcula un valor fisiológico: solo lee el UPS.
"""
