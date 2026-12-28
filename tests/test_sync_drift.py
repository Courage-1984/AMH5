"""Tests for sync-tap detection and linear clock-drift correction."""

from __future__ import annotations

import numpy as np

from amh5.dsp.sync import (
    SyncTapPair,
    align_to_reference,
    detect_sync_taps,
    estimate_drift_ppm,
    resample_linear,
)


def _make_tapped_signal(fs: float, duration_s: float, tap_times: list[float]) -> np.ndarray:
    """Quiet noise with short, sharp Gaussian taps at the given times."""
    rng = np.random.default_rng(0)
    n = int(round(fs * duration_s))
    x = 0.01 * rng.standard_normal(n)
    t = np.arange(n) / fs
    for tt in tap_times:
        x += 1.0 * np.exp(-0.5 * ((t - tt) / 0.002) ** 2)
    return x


def test_detect_sync_taps_finds_start_and_end() -> None:
    fs = 48_000.0
    x = _make_tapped_signal(fs, 5.0, [1.0, 4.0])
    taps = detect_sync_taps(x, fs)
    assert abs(taps.start_idx - int(1.0 * fs)) < int(0.01 * fs)
    assert abs(taps.end_idx - int(4.0 * fs)) < int(0.01 * fs)
    assert taps.span > 0


def test_estimate_drift_ppm_sign_and_magnitude() -> None:
    fs = 1000.0
    # Reference inter-tap span = 3000 samples (3.000 s).
    ref = SyncTapPair(start_idx=1000, end_idx=4000)
    # Test clock ran slow: same event took 3030 samples (3.030 s) -> +10000 ppm.
    test = SyncTapPair(start_idx=1000, end_idx=4030)
    ppm = estimate_drift_ppm(ref, fs, test, fs)
    assert ppm > 0
    assert abs(ppm - 10_000.0) < 1.0


def test_resample_linear_endpoints_preserved() -> None:
    x = np.linspace(0.0, 1.0, 100)
    y = resample_linear(x, 250)
    assert y.size == 250
    assert np.isclose(y[0], x[0])
    assert np.isclose(y[-1], x[-1])


def test_align_to_reference_corrects_drift() -> None:
    """A drifted MEMS stream aligns to the reference tap grid after correction."""
    ref_fs = 48_000.0
    ref_duration = 10.0
    ref = _make_tapped_signal(ref_fs, ref_duration, [1.0, 9.0])
    ref_taps = detect_sync_taps(ref, ref_fs)
    ref_len = ref.size

    # Simulate a MEMS stream of the same physical take but on a clock running
    # ~300 ppm fast and at a different nominal rate (1.344 kHz), so its taps land
    # at skewed sample positions.
    mems_fs = 1344.0
    drift = 1.0 + 300e-6
    mems_duration = ref_duration / drift
    # Physical tap instants are the same (1 s, 9 s) but measured on the fast clock.
    mems = _make_tapped_signal(mems_fs, mems_duration, [1.0 / drift, 9.0 / drift])
    mems_taps = detect_sync_taps(mems, mems_fs)

    aligned = align_to_reference(mems, mems_taps, ref_taps, ref_len)
    assert aligned.shape[0] == ref_len

    aligned_taps = detect_sync_taps(aligned, ref_fs)
    # After correction the MEMS taps sit on the reference tap positions.
    assert abs(aligned_taps.start_idx - ref_taps.start_idx) < int(0.01 * ref_fs)
    assert abs(aligned_taps.end_idx - ref_taps.end_idx) < int(0.01 * ref_fs)


def test_align_to_reference_multiaxis() -> None:
    """Alignment works per-axis for 3-axis MEMS input."""
    fs = 2000.0
    base = _make_tapped_signal(fs, 4.0, [0.5, 3.5])
    accel = np.column_stack([base, 0.5 * base, 0.2 * base])
    src = detect_sync_taps(accel, fs)
    dst = SyncTapPair(start_idx=200, end_idx=1800)
    out = align_to_reference(accel, src, dst, 2000)
    assert out.shape == (2000, 3)
    out_taps = detect_sync_taps(out, fs)
    assert abs(out_taps.start_idx - dst.start_idx) < int(0.02 * fs)
