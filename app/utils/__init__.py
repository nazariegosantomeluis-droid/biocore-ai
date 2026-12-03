"""
__init__.py - INICIALIZADOR DE UTILIDADES
===========================================
Importa y exporta utilidades de la aplicación.
"""

# Validación de simulaciones (2026-12-02): se borró `data_generator` (pacientes y señales inventados, sin validación).
__all__ = []

# Backwards-compatibility: if a legacy module `app/utils.py` exists (single-file
# utils), import it and re-export its public symbols so `import app.utils` keeps
# providing the expected helpers (safe_import_plotly, render_view_selector, etc.).
try:
    import importlib.util
    import pathlib
    import sys

    legacy_path = pathlib.Path(__file__).parent.parent / 'utils.py'
    if legacy_path.exists():
        spec = importlib.util.spec_from_file_location('app._legacy_utils', str(legacy_path))
        legacy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(legacy)

        # Re-export public names from the legacy module
        for name in dir(legacy):
            if not name.startswith('_') and name not in globals():
                globals()[name] = getattr(legacy, name)
                __all__.append(name)
except Exception:
    # Silently ignore if legacy utils file is not present or fails to load
    pass
