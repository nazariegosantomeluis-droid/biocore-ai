"""Vista «Sincronizados» de Fusión de sensores (laboratorio multisensor, 2026-12-03), con placas falsas."""

import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from fake_bio_board import SimulatedBioBoard  # noqa: E402
from fake_ecg_board import SimulatedECGDevice, service_kwargs  # noqa: E402
from biosensor_testkit import wait  # noqa: E402


def _script():
    from app.supermodules.biosensors.sync_view import render_sync_view

    render_sync_view()


def _texts(at):
    return " ".join(str(e.value) for e in list(at.markdown) + list(at.caption) + list(at.warning) + list(at.info))


def test_without_boards_it_says_so_and_does_not_open_the_ecg_port():
    from app.supermodules.biosensors import sync_view as V

    at = AppTest.from_function(_script, default_timeout=60).run()
    assert at.exception == []
    assert "Pulsa «▶ Buscar las placas elegidas»" in _texts(at)
    assert V.ECG_ASKED not in at.session_state


@pytest.fixture
def boards(monkeypatch):
    from app.supermodules.biosensors import live_service, sync_view
    from hardware.ecg_plugplay import AcquisitionConfig, ECGAcquisitionService
    from hardware.sync.timeline import SyncHeuristics

    monkeypatch.setattr(sync_view, "HEURISTICS", SyncHeuristics(min_span_s=1.0))
    emg, ppg = SimulatedBioBoard("emg"), SimulatedBioBoard("ppg")
    services = {
        "emg": live_service.make_board_service("emg", list_ports=emg.list_ports, open_transport=emg.open_transport),
        "ppg": live_service.make_board_service("ppg", list_ports=ppg.list_ports, open_transport=ppg.open_transport),
        "ecg": ECGAcquisitionService(AcquisitionConfig(), None, **service_kwargs(SimulatedECGDevice())),
    }
    yield services, emg
    for s in services.values():
        s.stop()


def test_the_boards_share_one_timeline_with_their_clock_and_the_limit_is_declared(boards):
    from app.supermodules.biosensors import sync_view as V

    services, _ = boards
    at = AppTest.from_function(_script, default_timeout=60)
    at.session_state[V.SERVICES_KEY] = services
    at.run()
    at.button(key="msl_sync_start").click().run()
    assert all(s.is_running for s in services.values())
    assert wait(lambda: all(len((s.snapshot() if k == "ecg" else s.snapshot())["clock_points"]) > 20
                            for k, s in services.items()), 15.0)
    time.sleep(1.5)
    at.button(key="msl_sync_refresh").click().run()
    assert at.exception == [], at.exception
    assert len(at.get("plotly_chart")) == 1
    table = at.dataframe[0].value
    assert list(table["Placa"]) == [V.BOARD_BY_KEY[k].name for k in ("ecg", "emg", "ppg")]
    assert "—" not in set(table["Deriva (ppm)"]) and set(table["Procedencia"]) == {"Simulación"}
    text = _texts(at)
    assert "no** un retardo fijo" in text and "Moon SB" in text and "no guarda nada al gemelo" in text
    assert "sin alinear" not in text
    from tests.test_fase1_t2_pulido import FORBIDDEN, TREATMENT, _without_citations, visible_texts

    texts = [_without_citations(t) for t in visible_texts(at)]
    assert [(m.group(0), t[:100]) for t in texts for m in [FORBIDDEN.search(t)] if m] == []
    assert [(m.group(0), t[:100]) for t in texts for m in [TREATMENT.search(t)] if m] == []


def test_a_board_that_stops_sending_is_announced(boards):
    from app.supermodules.biosensors import sync_view as V

    services, emg = boards
    at = AppTest.from_function(_script, default_timeout=60)
    at.session_state[V.SERVICES_KEY] = {"emg": services["emg"]}
    at.run()
    at.button(key="msl_sync_start").click().run()
    assert wait(lambda: len(services["emg"].snapshot()["clock_points"]) > 20, 10.0)
    time.sleep(1.2)
    at.session_state["msl_sync_boards"] = ["emg"]
    emg.unplug()
    time.sleep(2.5)
    at.button(key="msl_sync_refresh").click().run()
    assert at.exception == []
    text = _texts(at)
    assert "no manda datos desde hace" in text, text[-600:]


def test_the_page_offers_the_synchronized_view():
    at = AppTest.from_file(str(Path("app/main.py").resolve()), default_timeout=120)
    at.session_state["biocore_start_page"] = "multisensor"
    at.run()
    at.radio(key="msl_view").set_value("Sincronizados").run()
    assert at.exception == []
    assert "Placas sincronizadas" in _texts(at)
