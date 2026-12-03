"""
La nota de «meseta» de la línea de tiempo del simulador de Twin OS se retiró (escenarios citados, 2026-12-02, Art. I).

Desde el 2026-08-12 la gráfica avisaba que «los últimos horizontes de esta trayectoria son idénticos» porque el
simulador «alcanzó su techo de progresión». Con los escenarios citados el motor ya no tiene trayectorias: cada escenario
es uno o dos estados publicados. La nota habría afirmado un techo que no existe (por ejemplo, al correr «sano» dos
veces seguidas), así que se retiró con su función de detección.
"""

from pathlib import Path

from app.engines.simulation_engine import SimulationEngine, SimulationScenario


def test_the_cited_scenarios_have_one_or_two_states():
    for scenario in SimulationScenario:
        assert 1 <= len(SimulationEngine().simulate_scenario(scenario)) <= 2, scenario


def test_the_plateau_note_is_gone_from_the_simulator():
    import app.supermodules.twin_shell.pages as pages

    source = Path(pages.__file__).read_text(encoding="utf-8")
    assert not hasattr(pages, "_tail_is_plateaued")
    assert "Los últimos horizontes de esta trayectoria son idénticos" not in source
