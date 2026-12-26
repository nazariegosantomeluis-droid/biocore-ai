"""Mide dónde empieza la señal de los cinco laboratorios (identidad v2, fase 3, aceptación del §6).

Abre cada laboratorio en Chromium (Playwright) a 1440 × 900 y a 390 × 844 contra un servidor local de Biocore que ya
esté corriendo y escribe, por laboratorio y tamaño:

- la altura (en px desde lo alto de la página) donde empieza el lienzo de la señal (`svg[role="img"]` del lienzo);
- el ancho desplazable de la página: el mayor `scrollWidth` entre el documento y `[data-testid="stMain"]` (en
  Streamlit 1.69 la página se desplaza dentro de stMain, no en el documento); si pasa del ancho de la ventana, la página
  se desplaza de lado;
- si pasa la aceptación: a 1440 × 900 la señal empieza dentro de la primera pantalla (antes de 900 px) y a 390 × 844
  antes de 1.5 pantallas (1266 px), sin desplazamiento lateral de la página.

El EMG no trae registro (no hay uno real en el repositorio): el script le carga un CSV de prueba que genera en un
directorio temporal (ruido de amplitud variable, solo para que haya algo que dibujar; no es una señal fisiológica).

No lo corre la suite. Uso (con un Python que tenga Playwright y Chromium). El servidor debe escribir en una base
TEMPORAL, nunca en data/biocore_ups.db: un lanzador local que no se sube a git redirige la ruta de la base
(`domain.physiology.state.db.DEFAULT_DB_PATH`) antes de correr app/main.py. Va dentro de `app/` (Streamlit sirve
`app/static/` junto al script principal) y se arranca desde la raíz del repositorio (para leer `.streamlit/config.toml`):

    # app/_medir_tmpdb.py  (local; no lo agregues a git)
    import runpy, sys, tempfile
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    import domain.physiology.state.db as db
    db.DEFAULT_DB_PATH = Path(tempfile.mkdtemp()) / "biocore_medir.db"
    runpy.run_path(str(root / "app" / "main.py"), run_name="__main__")

    streamlit run app/_medir_tmpdb.py --server.port 8599 --server.headless true &
    python tools/medir_primera_pantalla.py --url http://localhost:8599

Sale con código 1 si algún laboratorio no pasa.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
import tempfile
import time
from pathlib import Path

LABS = (
    # (url_path, nombre del sistema con el que empieza el aria-label del lienzo)
    ("ecg", "Corazón"),
    ("eeg", "Cerebro"),
    ("emg", "Músculo"),
    ("respiratorio", "Respiración"),
    ("hrv", "Corazón"),
)
SIZES = {"escritorio": (1440, 900, 1.0), "celular": (390, 844, 1.5)}


def _csv_emg(folder: Path) -> Path:
    """Un CSV de una columna con ráfagas de ruido (entrada de prueba, no un EMG real)."""
    rng = random.Random(0)
    path = folder / "emg_prueba_medicion.csv"
    rows = []
    for i in range(10000):
        envelope = 0.05 + 0.45 * max(0.0, math.sin(2 * math.pi * i / 2500))
        rows.append(f"{rng.gauss(0, envelope):.5f}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def _idle(page) -> None:
    time.sleep(2)
    for _ in range(60):
        if page.locator('[data-testid="stStatusWidget"]').count() == 0:
            break
        time.sleep(1)
    time.sleep(1.5)


def _gate(page) -> None:
    """El aviso clínico de entrada (`legal.clickwrap_pending`): se acepta como lo haría la persona."""
    if "Ingresar al laboratorio" in page.inner_text("body"):
        page.locator('[data-testid="stCheckbox"] label').first.click()
        time.sleep(1.5)
        page.get_by_role("button", name="Ingresar al laboratorio").click()
        _idle(page)


def _scroll_top(page) -> None:
    page.evaluate("""() => { window.scrollTo(0, 0);
        for (const el of document.querySelectorAll('[data-testid="stMain"], [data-testid="stAppViewContainer"]'))
            el.scrollTop = 0; }""")
    time.sleep(0.5)


def medir(base_url: str, out_dir: Path | None) -> bool:
    from playwright.sync_api import sync_playwright

    todo_bien = True
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        csv = _csv_emg(Path(tmp))
        browser = p.chromium.launch()
        print(f"{'laboratorio':<14}{'tamaño':<12}{'señal y (px)':>14}{'límite':>9}{'scrollWidth':>13}  resultado")
        for nombre, (w, h, pantallas) in SIZES.items():
            for url_path, sistema in LABS:
                page = browser.new_page(viewport={"width": w, "height": h})
                errores: list = []
                page.on("pageerror", lambda e: errores.append(str(e)))
                page.goto(f"{base_url}/{url_path}")
                page.wait_for_selector('[data-testid="stApp"]')
                _idle(page)
                _gate(page)
                if url_path == "emg":
                    page.locator('input[type="file"]').first.set_input_files(str(csv))
                    _idle(page)
                lienzo = page.locator(f'svg[role="img"][aria-label^="{sistema}"]').first
                try:
                    lienzo.wait_for(timeout=90000)
                except Exception:
                    print(f"{url_path:<14}{nombre:<12}{'sin lienzo':>14}")
                    todo_bien = False
                    page.close()
                    continue
                _idle(page)
                _scroll_top(page)
                y = lienzo.bounding_box()["y"]
                ancho = page.evaluate("""() => Math.max(document.documentElement.scrollWidth,
                    ...[...document.querySelectorAll('[data-testid="stMain"]')].map(e => e.scrollWidth))""")
                limite = h * pantallas
                ok = y < limite and ancho <= w and not errores
                todo_bien &= ok
                nota = "" if not errores else f"  errores de página: {errores[:2]}"
                print(f"{url_path:<14}{nombre:<12}{y:>14.0f}{limite:>9.0f}{ancho:>13}  "
                      f"{'pasa' if ok else 'NO PASA'}{nota}")
                if out_dir is not None:
                    page.screenshot(path=str(out_dir / f"{url_path}_{nombre}.png"))
                page.close()
        browser.close()
    return todo_bien


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://localhost:8599", help="dirección del servidor local de Biocore")
    ap.add_argument("--capturas", type=Path, default=None, help="carpeta donde guardar una captura de cada medición")
    args = ap.parse_args(argv)
    if args.capturas is not None:
        args.capturas.mkdir(parents=True, exist_ok=True)
    return 0 if medir(args.url.rstrip("/"), args.capturas) else 1


if __name__ == "__main__":
    sys.exit(main())
