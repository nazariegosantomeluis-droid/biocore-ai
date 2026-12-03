"""Las placas anotan el índice de cada muestra y la hora de llegada (laboratorio multisensor, 2026-12-03).

Sin esto no hay reloj que ajustar: el anillo de muestras de cada servicio es continuo aunque se pierdan muestras, así
que el índice de placa (`seq`) se guarda aparte, muestra por muestra, junto con los puntos (llegada, último índice).
"""

import numpy as np

from hardware.biosensors import EMG, SerialBioBackend
from hardware.eeg_live import EegLiveService, LiveConfig, LiveState

from fake_bio_board import SimulatedBioBoard  # noqa: E402
from biosensor_testkit import FastClock, wait  # noqa: E402

QUICK = dict(poll_s=0.01, data_timeout_s=0.5, reconnect_after_s=1.5, retry_s=0.2, rate_window_s=0.5)


def _backend(board):
    return SerialBioBackend(EMG, list_ports=board.list_ports, open_transport=board.open_transport,
                            probe_timeout_s=1.5)


def test_the_backend_gives_the_board_index_of_every_sample_and_the_gap_of_a_loss():
    now = [0.0]
    board = SimulatedBioBoard('emg', clock=lambda: now[0])
    backend = _backend(board)
    backend.open()
    now[0] = 0.5
    first = backend.read()
    assert backend.last_indices.size == first.shape[1]
    assert np.array_equal(backend.last_indices, np.arange(first.shape[1]))
    now[0] = 6.0                                                    # 5.5 s sin leer: la placa se salta muestras
    second = backend.read()
    idx = backend.last_indices
    assert idx.size == second.shape[1] and idx[0] > first.shape[1]  # el salto queda en el índice
    assert np.all(np.diff(idx) == 1)
    assert idx[0] - first.shape[1] == backend.lost_in_transit


def test_the_service_keeps_indices_aligned_with_the_data_and_clock_points():
    board = SimulatedBioBoard('emg', clock=FastClock())
    service = EegLiveService(EMG, lambda: _backend(board), LiveConfig(**QUICK), key='placa:emg')
    service.start()
    try:
        assert service.wait_for(LiveState.STREAMING, 5.0)
        assert wait(lambda: service.snapshot()['total_samples'] > 3000, 10.0)
        snap = service.snapshot()
    finally:
        service.stop()
    data, idx = snap['data'], snap['indices']
    assert idx.size == data.shape[1] and np.all(np.diff(idx) > 0)
    points = snap['clock_points']
    assert len(points) >= 2
    arrival, last_index = map(np.asarray, zip(*points))
    assert np.all(np.diff(arrival) >= 0) and np.all(np.diff(last_index) > 0)
    assert last_index[-1] == idx[-1]


def test_the_ecg_service_keeps_seq_and_clock_points():
    from hardware.ecg_plugplay.config import AcquisitionConfig
    from hardware.ecg_plugplay.service import ECGAcquisitionService
    from fake_ecg_board import SimulatedECGDevice, service_kwargs  # noqa: E402

    svc = ECGAcquisitionService(AcquisitionConfig(), None,
                                **service_kwargs(SimulatedECGDevice(speed=8.0)))
    svc.start()
    try:
        assert wait(lambda: svc.snapshot()['signal_seq'].size > 1000, 15.0)
        snap = svc.snapshot()
    finally:
        svc.stop()
    seq = snap['signal_seq']
    assert seq.size == snap['signal_mv'].size and np.all(np.diff(seq) > 0)
    arrival, last = map(np.asarray, zip(*snap['clock_points']))
    assert np.all(np.diff(arrival) >= 0) and last[-1] == seq[-1]
