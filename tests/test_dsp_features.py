"""Tests for stillness calibration and feature extraction on synthetic signals."""

from __future__ import annotations

import numpy as np
import pytest

from amh5.dsp.calibration import (
    calibrate_stillness,
    estimate_gravity_vector,
    orientation_error_deg,
    remove_gravity,
)
from amh5.dsp.features import (
    centroid_to_sharpness,
    detect_onsets,
    extract_targets,
    hilbert_envelope,
    instantaneous_frequency,
    spectral_centroid,
)


def _burst_150hz(fs: float, duration_s: float, burst_start: float, burst_len: float) -> np.ndarray:
    """A 150 Hz sinusoidal burst embedded in silence."""
    n = int(round(fs * duration_s))
    t = np.arange(n) / fs
    sig = np.zeros(n)
    mask = (t >= burst_start) & (t < burst_start + burst_len)
    sig[mask] = np.sin(2 * np.pi * 150.0 * t[mask])
    return sig


# --------------------------------------------------------------------------- #
# Calibration
# --------------------------------------------------------------------------- #


def test_estimate_gravity_vector_recovers_z_gravity() -> None:
    fs = 1344.0
    n = int(fs * 5)
    t = np.arange(n) / fs
    accel = np.zeros((n, 3))
    accel[:, 2] = 1.0  # 1 g on Z (device flat)
    # A 150 Hz lateral burst on X after the 2 s baseline.
    burst = (t >= 2.5) & (t < 3.0)
    accel[burst, 0] = 0.3 * np.sin(2 * np.pi * 150.0 * t[burst])

    gravity = estimate_gravity_vector(accel, fs, baseline_s=2.0)
    assert gravity.shape == (3,)
    assert np.isclose(gravity[2], 1.0, atol=1e-6)
    assert abs(gravity[0]) < 1e-6
    assert abs(gravity[1]) < 1e-6


def test_remove_gravity_zeroes_dc() -> None:
    fs = 1344.0
    accel = np.zeros((int(fs * 3), 3))
    accel[:, 2] = 1.0
    gravity = estimate_gravity_vector(accel, fs)
    out = remove_gravity(accel, gravity)
    assert np.allclose(out, 0.0, atol=1e-9)


def test_calibrate_stillness_flags_quiet_baseline() -> None:
    fs = 1344.0
    n = int(fs * 4)
    rng = np.random.default_rng(1)
    accel = np.zeros((n, 3))
    accel[:, 2] = 1.0
    accel += 0.001 * rng.standard_normal((n, 3))  # tiny noise -> still

    calibrated, result = calibrate_stillness(accel, fs, baseline_s=2.0)
    assert result.is_still
    assert np.isclose(result.gravity[2], 1.0, atol=0.01)
    assert abs(calibrated[: result.baseline_samples, 2].mean()) < 0.01


def test_calibrate_stillness_detects_motion() -> None:
    fs = 1344.0
    n = int(fs * 4)
    t = np.arange(n) / fs
    accel = np.zeros((n, 3))
    accel[:, 2] = 1.0
    accel[:, 0] = 0.5 * np.sin(2 * np.pi * 150.0 * t)  # moving during baseline
    _, result = calibrate_stillness(accel, fs, baseline_s=2.0)
    assert not result.is_still


# --------------------------------------------------------------------------- #
# Features
# --------------------------------------------------------------------------- #


def test_hilbert_envelope_tracks_burst() -> None:
    fs = 48_000.0
    sig = _burst_150hz(fs, 1.0, burst_start=0.4, burst_len=0.2)
    env = hilbert_envelope(sig, normalise=True)
    assert env.shape == sig.shape
    assert env.min() >= 0.0
    assert np.isclose(env.max(), 1.0, atol=1e-6)

    # Energy concentrated inside the burst window.
    inside = env[int(0.45 * fs) : int(0.55 * fs)].mean()
    outside = env[int(0.05 * fs) : int(0.15 * fs)].mean()
    assert inside > 0.8
    assert outside < 0.1


def test_spectral_centroid_near_tone_frequency() -> None:
    fs = 48_000.0
    n = int(fs * 1.0)
    t = np.arange(n) / fs
    tone = np.sin(2 * np.pi * 150.0 * t)
    _, centroid = spectral_centroid(tone, fs, frame_s=0.05, hop_s=0.025)
    # Centroid should sit close to 150 Hz for a pure tone.
    median_c = float(np.median(centroid))
    assert 120.0 < median_c < 200.0


def test_centroid_to_sharpness_clamps_and_maps() -> None:
    c = np.array([0.0, 80.0, 190.0, 300.0, 1000.0])
    s = centroid_to_sharpness(c)  # band 80–300 Hz
    assert s[0] == 0.0  # below band
    assert np.isclose(s[1], 0.0)
    assert 0.4 < s[2] < 0.6  # 190 Hz ~ midway
    assert np.isclose(s[3], 1.0)
    assert s[4] == 1.0  # clamped


def test_detect_onsets_finds_burst_onset() -> None:
    fs = 48_000.0
    sig = _burst_150hz(fs, 1.0, burst_start=0.5, burst_len=0.2)
    onsets = detect_onsets(sig, fs)
    assert onsets.size >= 1
    # First onset near the burst start.
    assert abs(onsets[0] - int(0.5 * fs)) < int(0.02 * fs)


def test_extract_targets_bundle() -> None:
    fs = 48_000.0
    sig = _burst_150hz(fs, 1.0, burst_start=0.3, burst_len=0.3)
    targets = extract_targets(sig, fs)
    assert targets.fs == fs
    assert targets.intensity.shape == sig.shape
    assert 0.0 <= targets.sharpness.min() <= targets.sharpness.max() <= 1.0
    assert targets.onset_indices.size >= 1
    assert np.all(targets.onset_times >= 0.0)


def test_three_axis_features_match_the_single_axis_ones() -> None:
    """A tone along any one direction must not be rectified into its harmonics."""
    fs = 3200.0
    t = np.arange(int(fs)) / fs
    tone = np.sin(2 * np.pi * 150 * t)
    direction = np.array([0.8, 0.0, 0.6])
    for accel in (np.column_stack([tone, 0 * tone, 0 * tone]), tone[:, None] * direction):
        single, multi = extract_targets(tone, fs), extract_targets(accel, fs)
        np.testing.assert_allclose(multi.sharpness, single.sharpness, atol=1e-6)
        np.testing.assert_allclose(multi.intensity, single.intensity, atol=1e-6)
    inst = instantaneous_frequency(tone[:, None] * direction, fs)
    assert np.median(inst) == pytest.approx(150, abs=0.5)


def test_orientation_check_finds_a_flipped_sensor() -> None:
    # Sensor face-down on the rear glass of a screen-up phone: X kept, Y and Z flipped.
    flipped = ((1, 0, 0), (0, -1, 0), (0, 0, -1))
    gravity = np.array([0.0, 0.0, -1.0])
    assert orientation_error_deg(gravity, flipped, screen_up=True) == pytest.approx(0)
    assert orientation_error_deg(gravity, np.eye(3), screen_up=True) == pytest.approx(180)
    assert orientation_error_deg(gravity, np.eye(3), screen_up=False) == pytest.approx(0)
    with pytest.raises(ValueError, match="reflection"):
        orientation_error_deg(gravity, np.diag([1, 1, -1]), screen_up=True)
