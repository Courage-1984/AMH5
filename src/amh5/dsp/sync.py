"""Sync-tap detection and linear clock-drift correction.

Data-integrity rule 2: every take carries a sharp Start tap and a sharp End tap.
Because the ESP32-S3 MEMS clock and the USB sound-card audio clock drift relative
to one another (~20–100 ppm), the two taps give two shared fiducial points. A
linear map built from those two points resamples one stream onto the other's
timeline, correcting the drift across the whole take.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..config import CONTROLS

__all__ = [
    "SyncTapPair",
    "SyncPulse",
    "detect_sync_pulses",
    "detect_sync_taps",
    "estimate_drift_ppm",
    "resample_linear",
    "align_to_reference",
]


@dataclass(frozen=True)
class SyncTapPair:
    """Sample indices of the Start and End taps within one stream."""

    start_idx: int
    end_idx: int

    @property
    def span(self) -> int:
        """Number of samples between the two taps."""
        return self.end_idx - self.start_idx


def _magnitude(signal: NDArray[np.floating]) -> NDArray[np.float64]:
    """Return a 1-D positive activity envelope.

    For multi-axis MEMS input the per-sample vector magnitude is used (after
    removing each axis' mean so a static gravity bias does not swamp the taps).
    """
    x = np.asarray(signal, dtype=np.float64)
    if x.ndim == 2 and x.shape[1] > 1:
        x = x - x.mean(axis=0, keepdims=True)
        return np.sqrt((x**2).sum(axis=1))
    return np.abs(x.reshape(-1))


def detect_sync_taps(
    signal: NDArray[np.floating],
    fs: float,
    *,
    height_ratio: float = 0.4,
    min_separation_s: float = 0.25,
) -> SyncTapPair:
    """Locate the Start and End sync taps in a stream.

    The taps are the first and last short, high-amplitude transients. Samples
    whose activity envelope exceeds ``height_ratio`` of the peak are grouped into
    clusters separated by at least ``min_separation_s``; the Start tap is the
    peak of the earliest cluster and the End tap the peak of the latest.

    Args:
        signal: One stream, shape ``(n,)`` or ``(n, 3)``.
        fs: Sample rate in hertz.
        height_ratio: Threshold as a fraction of the peak envelope value.
        min_separation_s: Minimum spacing between distinct taps, in seconds.

    Returns:
        The detected :class:`SyncTapPair`.

    Raises:
        ValueError: If fewer than two distinct taps can be found.
    """
    env = _magnitude(signal)
    if env.size == 0 or env.max() <= 0:
        raise ValueError("signal is empty or silent; cannot detect sync taps")

    threshold = height_ratio * env.max()
    above = np.flatnonzero(env >= threshold)
    if above.size == 0:
        raise ValueError("no samples exceed the tap threshold")

    gap = max(1, int(round(min_separation_s * fs)))
    # Split the super-threshold indices into clusters separated by >= gap.
    split_points = np.flatnonzero(np.diff(above) > gap) + 1
    clusters = np.split(above, split_points)
    if len(clusters) < 2:
        raise ValueError("only one tap cluster found; a take needs both a Start and an End tap")

    def peak_of(cluster: NDArray[np.intp]) -> int:
        return int(cluster[int(np.argmax(env[cluster]))])

    return SyncTapPair(start_idx=peak_of(clusters[0]), end_idx=peak_of(clusters[-1]))


@dataclass(frozen=True)
class SyncPulse:
    """An electrical pulse found in an audio channel."""

    index: int  # first sample of the rising edge
    length_ms: float


def detect_sync_pulses(
    signal: NDArray[np.floating],
    fs: float,
    *,
    lengths_ms: tuple[float, ...] = (CONTROLS.sync_pulse_ms, CONTROLS.mark_pulse_ms),
    tolerance: float = 0.3,
) -> list[SyncPulse]:
    """Find the cradle's button pulses in the audio channel that carries them.

    A pulse is a run above half the channel's peak whose length matches one of
    *lengths_ms*. Anything else, such as a plug being pushed in, is ignored. An input that
    turns the signal upside down is handled.

    Returns:
        The pulses in order. Empty if the channel is silent.
    """
    x = np.asarray(signal, dtype=np.float64).reshape(-1)
    if x.size == 0:
        return []
    x = x - np.median(x)
    if -x.min() > x.max():
        x = -x
    if x.max() <= 0:
        return []
    high = np.concatenate(([0], (x >= 0.5 * x.max()).astype(np.int8), [0]))
    starts, stops = np.flatnonzero(np.diff(high) == 1), np.flatnonzero(np.diff(high) == -1)
    found = []
    for start, stop in zip(starts, stops, strict=True):
        length = (stop - start) / fs * 1000
        nominal = min(lengths_ms, key=lambda ms: abs(ms - length))
        if abs(length - nominal) <= tolerance * nominal:
            found.append(SyncPulse(index=int(start), length_ms=nominal))
    return found


def estimate_drift_ppm(
    ref: SyncTapPair,
    ref_fs: float,
    test: SyncTapPair,
    test_fs: float,
) -> float:
    """Estimate the test clock's drift relative to the reference, in ppm.

    A positive value means the test clock ran *slow* (its measured inter-tap
    interval took longer than the reference's), a negative value that it ran fast.

    Args:
        ref: Tap pair on the reference stream.
        ref_fs: Nominal reference sample rate in hertz.
        test: Tap pair on the test stream.
        test_fs: Nominal test sample rate in hertz.

    Returns:
        Drift in parts per million.
    """
    ref_dt = ref.span / ref_fs
    test_dt = test.span / test_fs
    if ref_dt <= 0:
        raise ValueError("reference tap span must be positive")
    return (test_dt / ref_dt - 1.0) * 1e6


def resample_linear(signal: NDArray[np.floating], n_out: int) -> NDArray[np.float64]:
    """Resample a signal to ``n_out`` samples by linear interpolation.

    Works per-axis for 2-D input. Used to stretch/compress a stream onto a new
    sample count after drift correction.
    """
    x = np.asarray(signal, dtype=np.float64)
    if n_out < 1:
        raise ValueError("n_out must be >= 1")
    if x.ndim == 1:
        src = np.linspace(0.0, x.size - 1, num=x.size)
        dst = np.linspace(0.0, x.size - 1, num=n_out)
        return np.interp(dst, src, x)
    cols = [resample_linear(x[:, c], n_out) for c in range(x.shape[1])]
    return np.column_stack(cols)


def align_to_reference(
    signal: NDArray[np.floating],
    src_taps: SyncTapPair,
    dst_taps: SyncTapPair,
    dst_length: int,
) -> NDArray[np.float64]:
    """Resample *signal* onto the reference timeline using both sync taps.

    A linear map sends ``src_taps.start_idx -> dst_taps.start_idx`` and
    ``src_taps.end_idx -> dst_taps.end_idx``. The output, sampled on the
    reference grid of ``dst_length`` samples, therefore has its Start and End
    taps sitting exactly on the reference tap positions — removing linear clock
    drift across the whole take.

    Args:
        signal: Source stream to be corrected, shape ``(n,)`` or ``(n, 3)``.
        src_taps: Tap indices within ``signal``.
        dst_taps: Tap indices on the reference timeline.
        dst_length: Number of samples on the reference timeline.

    Returns:
        The drift-corrected signal on the reference grid, shape ``(dst_length,)``
        or ``(dst_length, 3)``.
    """
    x = np.asarray(signal, dtype=np.float64)
    if src_taps.span == 0 or dst_taps.span == 0:
        raise ValueError("tap spans must be non-zero to build the alignment map")

    scale = src_taps.span / dst_taps.span
    dst_index = np.arange(dst_length, dtype=np.float64)
    # For each reference index, the corresponding fractional source index.
    src_pos = src_taps.start_idx + (dst_index - dst_taps.start_idx) * scale

    if x.ndim == 1:
        src_grid = np.arange(x.size, dtype=np.float64)
        return np.interp(src_pos, src_grid, x)
    src_grid = np.arange(x.shape[0], dtype=np.float64)
    cols = [np.interp(src_pos, src_grid, x[:, c]) for c in range(x.shape[1])]
    return np.column_stack(cols)
