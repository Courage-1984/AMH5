"""Apple Core Haptics (``.ahap``) exporter.

Builds a valid AHAP (Apple Haptic and Audio Pattern) document from the AMH5 ML
targets: an intensity (0–1) envelope, a sharpness (0–1) series, and transient
onset events. The output follows Apple's Core Haptics AHAP schema — a top-level
``Version`` / ``Metadata`` / ``Pattern`` object where ``Pattern`` is a list of
``Event`` and ``ParameterCurve`` entries.

Reference event types used:
    * ``HapticTransient``  — a short tap at an onset, carrying intensity + sharpness.
    * ``HapticContinuous`` — a sustained vibration shaped by parameter curves.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "AHAP_VERSION",
    "transient_event",
    "continuous_event",
    "intensity_curve",
    "sharpness_curve",
    "build_ahap",
    "targets_to_ahap",
    "write_ahap",
]

AHAP_VERSION = 1


def _clamp01(value: float) -> float:
    """Clamp a value to the inclusive 0–1 range."""
    return float(min(1.0, max(0.0, value)))


def transient_event(time: float, intensity: float, sharpness: float) -> dict:
    """Build a ``HapticTransient`` event (a single sharp tap).

    Args:
        time: Event time in seconds (>= 0).
        intensity: Haptic intensity, 0–1.
        sharpness: Haptic sharpness, 0–1.
    """
    return {
        "Event": {
            "Time": max(0.0, float(time)),
            "EventType": "HapticTransient",
            "EventParameters": [
                {"ParameterID": "HapticIntensity", "ParameterValue": _clamp01(intensity)},
                {"ParameterID": "HapticSharpness", "ParameterValue": _clamp01(sharpness)},
            ],
        }
    }


def continuous_event(
    time: float,
    duration: float,
    intensity: float,
    sharpness: float,
) -> dict:
    """Build a ``HapticContinuous`` event (a sustained vibration).

    Args:
        time: Start time in seconds (>= 0).
        duration: Duration in seconds (> 0).
        intensity: Base haptic intensity, 0–1 (curves may modulate it).
        sharpness: Base haptic sharpness, 0–1.
    """
    if duration <= 0:
        raise ValueError("continuous event duration must be positive")
    return {
        "Event": {
            "Time": max(0.0, float(time)),
            "EventType": "HapticContinuous",
            "EventDuration": float(duration),
            "EventParameters": [
                {"ParameterID": "HapticIntensity", "ParameterValue": _clamp01(intensity)},
                {"ParameterID": "HapticSharpness", "ParameterValue": _clamp01(sharpness)},
            ],
        }
    }


def _parameter_curve(
    parameter_id: str,
    times: Sequence[float],
    values: Sequence[float],
    *,
    relative_time: float = 0.0,
) -> dict:
    """Build a ``ParameterCurve`` entry from aligned time/value points."""
    points = [
        {"Time": max(0.0, float(t)), "ParameterValue": _clamp01(v)}
        for t, v in zip(times, values, strict=True)
    ]
    return {
        "ParameterCurve": {
            "ParameterID": parameter_id,
            "Time": max(0.0, float(relative_time)),
            "ParameterCurveControlPoints": points,
        }
    }


def intensity_curve(times: Sequence[float], values: Sequence[float]) -> dict:
    """Build a ``HapticIntensityControl`` parameter curve."""
    return _parameter_curve("HapticIntensityControl", times, values)


def sharpness_curve(times: Sequence[float], values: Sequence[float]) -> dict:
    """Build a ``HapticSharpnessControl`` parameter curve."""
    return _parameter_curve("HapticSharpnessControl", times, values)


def build_ahap(
    pattern: list[dict],
    *,
    project: str = "AMH5",
    created: str | None = None,
    description: str = "",
) -> dict:
    """Assemble a complete AHAP document around a prepared ``Pattern`` list.

    Args:
        pattern: The list of ``Event`` / ``ParameterCurve`` entries.
        project: Metadata project name.
        created: Optional ISO-8601 creation timestamp.
        description: Optional human-readable description.

    Returns:
        A JSON-serialisable AHAP dictionary.
    """
    metadata: dict[str, str] = {"Project": project}
    if created is not None:
        metadata["Created"] = created
    if description:
        metadata["Description"] = description
    return {
        "Version": AHAP_VERSION,
        "Metadata": metadata,
        "Pattern": list(pattern),
    }


def targets_to_ahap(
    intensity: NDArray[np.floating],
    fs: float,
    *,
    sharpness_times: NDArray[np.floating] | None = None,
    sharpness: NDArray[np.floating] | None = None,
    onset_indices: NDArray[np.integer] | None = None,
    base_sharpness: float = 0.5,
    project: str = "AMH5",
) -> dict:
    """Convert AMH5 ML targets into a playable AHAP document.

    The intensity envelope becomes a single :func:`continuous_event` spanning the
    take, shaped by an intensity :func:`parameter curve <intensity_curve>` (and a
    sharpness curve if a sharpness series is supplied). Each onset is additionally
    emitted as a :func:`transient_event` so sharp contacts are rendered crisply.

    Args:
        intensity: Sample-rate-aligned intensity envelope, 0–1.
        fs: Sample rate of ``intensity`` in hertz.
        sharpness_times: Frame-centre times (s) for ``sharpness``.
        sharpness: Sharpness series, 0–1.
        onset_indices: Sample indices (into ``intensity``) of transient onsets.
        base_sharpness: Fallback sharpness for events when no series is given.
        project: Metadata project name.

    Returns:
        A JSON-serialisable AHAP dictionary.
    """
    env = np.asarray(intensity, dtype=np.float64)
    if env.ndim != 1 or env.size == 0:
        raise ValueError("intensity must be a non-empty 1-D array")
    if fs <= 0:
        raise ValueError("fs must be positive")

    duration = env.size / fs
    pattern: list[dict] = []

    # Base continuous vibration covering the whole take.
    pattern.append(
        continuous_event(
            time=0.0,
            duration=duration,
            intensity=1.0,
            sharpness=base_sharpness,
        )
    )

    # Intensity envelope as a control curve (decimated to keep the file compact).
    max_points = 256
    step = max(1, env.size // max_points)
    idx = np.arange(0, env.size, step)
    pattern.append(intensity_curve(idx / fs, env[idx]))

    # Optional sharpness control curve.
    if sharpness is not None and sharpness_times is not None:
        st = np.asarray(sharpness_times, dtype=np.float64)
        sv = np.asarray(sharpness, dtype=np.float64)
        if st.size and sv.size:
            pattern.append(sharpness_curve(st, sv))

    # Transient events at onsets.
    if onset_indices is not None:
        for i in np.asarray(onset_indices, dtype=np.int64):
            if 0 <= i < env.size:
                t = i / fs
                sharp = base_sharpness
                if sharpness is not None and sharpness_times is not None and len(sharpness):
                    sharp = float(
                        np.interp(
                            t, sharpness_times, sharpness, left=sharpness[0], right=sharpness[-1]
                        )
                    )
                pattern.append(transient_event(t, float(env[i]), sharp))

    return build_ahap(pattern, project=project)


def write_ahap(document: dict, path: str | Path, *, indent: int = 2) -> Path:
    """Write an AHAP document to *path* (ensuring an ``.ahap`` suffix)."""
    p = Path(path)
    if p.suffix.lower() != ".ahap":
        p = p.with_suffix(".ahap")
    p.write_text(json.dumps(document, indent=indent, ensure_ascii=False), encoding="utf-8")
    return p
