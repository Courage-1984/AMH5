"""Stillness calibration: gravity-vector estimation and DC-offset removal.

Data-integrity rule 4 requires a 2-second static stillness baseline before every
take so the 1 g gravity vector and per-axis DC offset can be locked and removed.
This separates the lateral X-axis Taptic pulses from the constant gravity bias.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..config import TARGETS

__all__ = [
    "StillnessResult",
    "estimate_gravity_vector",
    "remove_gravity",
    "calibrate_stillness",
]


@dataclass(frozen=True)
class StillnessResult:
    """Outcome of a stillness calibration.

    Attributes:
        gravity: Per-axis gravity/DC offset estimated over the baseline, shape ``(3,)``.
        is_still: Whether the baseline was quiet enough to trust (std below threshold).
        baseline_std: Per-axis standard deviation over the baseline window, shape ``(3,)``.
        baseline_samples: Number of samples used for the baseline.
    """

    gravity: NDArray[np.float64]
    is_still: bool
    baseline_std: NDArray[np.float64]
    baseline_samples: int


def _as_2d(accel: NDArray[np.floating]) -> NDArray[np.float64]:
    """Coerce acceleration to a float ``(n, 3)`` array."""
    a = np.asarray(accel, dtype=np.float64)
    if a.ndim == 1:
        a = a[:, np.newaxis]
    if a.shape[1] not in (1, 3):
        raise ValueError(f"expected acceleration with 1 or 3 columns, got shape {a.shape}")
    return a


def estimate_gravity_vector(
    accel: NDArray[np.floating],
    fs: float,
    baseline_s: float = TARGETS.stillness_baseline_s,
) -> NDArray[np.float64]:
    """Estimate the per-axis gravity/DC vector from the opening stillness window.

    Args:
        accel: Acceleration samples, shape ``(n, 3)`` (or ``(n,)`` for one axis).
        fs: Sample rate in hertz.
        baseline_s: Length of the leading stillness window, in seconds.

    Returns:
        The mean of each axis over the baseline window, shape ``(3,)`` (or ``(1,)``).
    """
    a = _as_2d(accel)
    n = max(1, min(a.shape[0], int(round(baseline_s * fs))))
    return a[:n].mean(axis=0)


def remove_gravity(
    accel: NDArray[np.floating],
    gravity: NDArray[np.floating],
) -> NDArray[np.float64]:
    """Subtract the gravity/DC vector from every sample.

    Args:
        accel: Acceleration samples, shape ``(n, 3)`` (or ``(n,)``).
        gravity: Per-axis offset to remove, shape ``(3,)`` (or ``(1,)``).

    Returns:
        Gravity-removed acceleration, same shape as the (2-D) input.
    """
    a = _as_2d(accel)
    g = np.asarray(gravity, dtype=np.float64).reshape(1, -1)
    if g.shape[1] != a.shape[1]:
        raise ValueError(f"gravity has {g.shape[1]} axes but accel has {a.shape[1]}")
    return a - g


def calibrate_stillness(
    accel: NDArray[np.floating],
    fs: float,
    baseline_s: float = TARGETS.stillness_baseline_s,
    still_threshold: float = 0.05,
) -> tuple[NDArray[np.float64], StillnessResult]:
    """Full stillness calibration: estimate gravity, flag quietness, and remove it.

    Args:
        accel: Acceleration samples, shape ``(n, 3)`` (or ``(n,)``).
        fs: Sample rate in hertz.
        baseline_s: Length of the leading stillness window, in seconds.
        still_threshold: Maximum per-axis baseline std (same units as ``accel``,
            typically g) for the baseline to count as "still".

    Returns:
        A tuple of ``(calibrated_accel, result)`` where ``calibrated_accel`` has
        the gravity vector removed.
    """
    a = _as_2d(accel)
    n = max(1, min(a.shape[0], int(round(baseline_s * fs))))
    gravity = a[:n].mean(axis=0)
    baseline_std = a[:n].std(axis=0)
    is_still = bool(np.all(baseline_std <= still_threshold))
    calibrated = a - gravity.reshape(1, -1)
    result = StillnessResult(
        gravity=gravity,
        is_still=is_still,
        baseline_std=baseline_std,
        baseline_samples=n,
    )
    return calibrated, result
