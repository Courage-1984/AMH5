"""Phase 2 ML target extraction.

Data-integrity rule 5 defines the ML targets derived from the calibrated signals:

* **Intensity (0–1)** — the Hilbert / RMS amplitude envelope.
* **Sharpness (0–1)** — the instantaneous frequency / spectral centroid, mapped
  from the Core Haptics band onto 0–1.
* **Transient onsets** — sharp onset spikes (as sample indices / times).

These three signals feed both the ``.ahap`` exporter and model training.

Three-axis input must never be collapsed to its vector magnitude before a frequency
or Hilbert step: the magnitude is rectified, which moves energy to DC and to twice
the true frequency. Frequency features use the signal along its principal axis, and
the envelope combines the per-axis envelopes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.signal import find_peaks, hilbert

from ..config import TARGETS

__all__ = [
    "HapticTargets",
    "hilbert_envelope",
    "rms_envelope",
    "spectral_centroid",
    "centroid_to_sharpness",
    "instantaneous_frequency",
    "principal_axis_signal",
    "detect_onsets",
    "extract_targets",
]


def _is_multi_axis(a: NDArray[np.float64]) -> bool:
    return a.ndim == 2 and a.shape[1] > 1


def _ensure_1d(x: NDArray[np.floating]) -> NDArray[np.float64]:
    """Coerce to 1-D, collapsing multi-axis input to magnitude (for RMS only)."""
    a = np.asarray(x, dtype=np.float64)
    if _is_multi_axis(a):
        return np.sqrt((a**2).sum(axis=1))
    return a.reshape(-1)


def principal_axis_signal(x: NDArray[np.floating]) -> NDArray[np.float64]:
    """Project multi-axis input onto its direction of greatest variance.

    Keeps the signal's sign, so its spectrum is intact, without assuming which way
    the Taptic Engine moves. One-dimensional input is returned unchanged.
    """
    a = np.asarray(x, dtype=np.float64)
    if not _is_multi_axis(a):
        return a.reshape(-1)
    if a.shape[0] == 0:
        return np.zeros(0, dtype=np.float64)
    centred = a - a.mean(axis=0)
    _, vectors = np.linalg.eigh(centred.T @ centred)
    return centred @ vectors[:, -1]


def hilbert_envelope(x: NDArray[np.floating], *, normalise: bool = False) -> NDArray[np.float64]:
    """Return the analytic (Hilbert) amplitude envelope of *x*.

    Args:
        x: Input signal, 1-D, or multi-axis with one column per axis. Per-axis
            envelopes are combined as a root sum of squares.
        normalise: If True, scale the envelope so its maximum is 1.0.

    Returns:
        The non-negative amplitude envelope, same length as the input.
    """
    a = np.asarray(x, dtype=np.float64)
    if a.size == 0:
        return np.zeros(0, dtype=np.float64)
    if _is_multi_axis(a):
        env = np.sqrt((np.abs(hilbert(a, axis=0)) ** 2).sum(axis=1))
    else:
        env = np.abs(hilbert(a.reshape(-1)))
    if normalise:
        peak = env.max()
        if peak > 0:
            env = env / peak
    return env


def rms_envelope(
    x: NDArray[np.floating],
    fs: float,
    *,
    frame_s: float = 0.02,
    hop_s: float = 0.01,
    normalise: bool = False,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Compute a framed root-mean-square envelope.

    Args:
        x: Input signal.
        fs: Sample rate in hertz.
        frame_s: Analysis frame length in seconds.
        hop_s: Hop between frames in seconds.
        normalise: If True, scale the envelope to a 0–1 peak.

    Returns:
        A tuple ``(times, rms)`` where ``times`` are the frame-centre times in
        seconds and ``rms`` the per-frame RMS values.
    """
    sig = _ensure_1d(x)
    frame = max(1, int(round(frame_s * fs)))
    hop = max(1, int(round(hop_s * fs)))
    if sig.size < frame:
        rms = np.array([np.sqrt(np.mean(sig**2))]) if sig.size else np.array([0.0])
        return np.array([0.0]), rms

    starts = np.arange(0, sig.size - frame + 1, hop)
    rms = np.empty(starts.size, dtype=np.float64)
    for i, s in enumerate(starts):
        seg = sig[s : s + frame]
        rms[i] = np.sqrt(np.mean(seg**2))
    times = (starts + frame / 2.0) / fs
    if normalise and rms.max() > 0:
        rms = rms / rms.max()
    return times, rms


def spectral_centroid(
    x: NDArray[np.floating],
    fs: float,
    *,
    frame_s: float = 0.02,
    hop_s: float = 0.01,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Compute the per-frame spectral centroid in hertz.

    Args:
        x: Input signal; multi-axis input is projected onto its principal axis.
        fs: Sample rate in hertz.
        frame_s: Analysis frame length in seconds.
        hop_s: Hop between frames in seconds.

    Returns:
        A tuple ``(times, centroid_hz)``.
    """
    sig = principal_axis_signal(x)
    frame = max(2, int(round(frame_s * fs)))
    hop = max(1, int(round(hop_s * fs)))
    if sig.size < frame:
        frame = sig.size if sig.size >= 2 else 2
    window = np.hanning(frame)
    freqs = np.fft.rfftfreq(frame, d=1.0 / fs)

    starts = np.arange(0, max(1, sig.size - frame + 1), hop)
    centroid = np.zeros(starts.size, dtype=np.float64)
    for i, s in enumerate(starts):
        seg = sig[s : s + frame]
        if seg.size < frame:
            seg = np.pad(seg, (0, frame - seg.size))
        mag = np.abs(np.fft.rfft(seg * window))
        total = mag.sum()
        centroid[i] = float((freqs * mag).sum() / total) if total > 0 else 0.0
    times = (starts + frame / 2.0) / fs
    return times, centroid


def centroid_to_sharpness(
    centroid_hz: NDArray[np.floating],
    *,
    f_min: float = TARGETS.sharpness_freq_min_hz,
    f_max: float = TARGETS.sharpness_freq_max_hz,
) -> NDArray[np.float64]:
    """Map a spectral centroid (Hz) onto the 0–1 Core Haptics Sharpness range.

    Values below ``f_min`` clamp to 0.0 and above ``f_max`` clamp to 1.0.
    """
    c = np.asarray(centroid_hz, dtype=np.float64)
    if f_max <= f_min:
        raise ValueError("f_max must be greater than f_min")
    return np.clip((c - f_min) / (f_max - f_min), 0.0, 1.0)


def instantaneous_frequency(x: NDArray[np.floating], fs: float) -> NDArray[np.float64]:
    """Estimate instantaneous frequency (Hz) from the analytic-signal phase.

    Returns an array one sample shorter than the input (first difference of the
    unwrapped phase).
    """
    sig = principal_axis_signal(x)
    if sig.size < 2:
        return np.zeros(0, dtype=np.float64)
    analytic = hilbert(sig)
    phase = np.unwrap(np.angle(analytic))
    return np.diff(phase) / (2.0 * np.pi) * fs


def detect_onsets(
    x: NDArray[np.floating],
    fs: float,
    *,
    threshold_ratio: float = 0.25,
    min_separation_s: float = 0.03,
) -> NDArray[np.intp]:
    """Detect transient onset spikes.

    Onsets are peaks in the positive first difference (half-wave rectified) of the
    Hilbert envelope — i.e. moments of rapid energy increase.

    Args:
        x: Input signal.
        fs: Sample rate in hertz.
        threshold_ratio: Peak height as a fraction of the maximum onset strength.
        min_separation_s: Minimum spacing between onsets, in seconds.

    Returns:
        Sample indices of detected onsets.
    """
    env = hilbert_envelope(x)
    if env.size < 2:
        return np.zeros(0, dtype=np.intp)
    flux = np.diff(env)
    flux[flux < 0] = 0.0
    if flux.max() <= 0:
        return np.zeros(0, dtype=np.intp)
    distance = max(1, int(round(min_separation_s * fs)))
    peaks, _ = find_peaks(
        flux,
        height=threshold_ratio * flux.max(),
        distance=distance,
    )
    return peaks.astype(np.intp)


@dataclass
class HapticTargets:
    """Bundle of the Phase 2 ML targets for one take.

    Attributes:
        fs: Sample rate of the sample-aligned signals in hertz.
        intensity: Hilbert amplitude envelope normalised to 0–1 (sample-rate aligned).
        sharpness_times: Frame-centre times (s) for the sharpness series.
        sharpness: Spectral-centroid-derived sharpness, 0–1.
        onset_indices: Sample indices of transient onsets.
    """

    fs: float
    intensity: NDArray[np.float64]
    sharpness_times: NDArray[np.float64]
    sharpness: NDArray[np.float64]
    onset_indices: NDArray[np.intp]

    @property
    def onset_times(self) -> NDArray[np.float64]:
        """Onset times in seconds."""
        return self.onset_indices / self.fs


def extract_targets(
    x: NDArray[np.floating],
    fs: float,
    *,
    frame_s: float = 0.02,
    hop_s: float = 0.01,
) -> HapticTargets:
    """Extract the full set of Phase 2 ML targets from a calibrated signal.

    Args:
        x: Calibrated input signal (e.g. the lateral X-axis Taptic channel, or
            the 48 kHz piezo onset channel).
        fs: Sample rate in hertz.
        frame_s: Frame length for the sharpness series.
        hop_s: Hop for the sharpness series.

    Returns:
        A populated :class:`HapticTargets`.
    """
    intensity = hilbert_envelope(x, normalise=True)
    s_times, centroid = spectral_centroid(x, fs, frame_s=frame_s, hop_s=hop_s)
    sharpness = centroid_to_sharpness(centroid)
    onsets = detect_onsets(x, fs)
    return HapticTargets(
        fs=float(fs),
        intensity=intensity,
        sharpness_times=s_times,
        sharpness=sharpness,
        onset_indices=onsets,
    )
