"""Phase 1 signal processing and ML-target extraction.

* :mod:`amh5.dsp.calibration` — stillness gravity / DC-offset removal.
* :mod:`amh5.dsp.sync` — sync-tap detection and linear clock-drift correction.
* :mod:`amh5.dsp.features` — Hilbert/RMS envelope, spectral centroid / sharpness,
  and transient onset extraction.
"""

from __future__ import annotations

from .calibration import (
    StillnessResult,
    calibrate_stillness,
    estimate_gravity_vector,
    remove_gravity,
)
from .features import (
    HapticTargets,
    centroid_to_sharpness,
    detect_onsets,
    extract_targets,
    hilbert_envelope,
    instantaneous_frequency,
    rms_envelope,
    spectral_centroid,
)
from .sync import (
    SyncTapPair,
    align_to_reference,
    detect_sync_taps,
    estimate_drift_ppm,
    resample_linear,
)

__all__ = [
    # calibration
    "StillnessResult",
    "calibrate_stillness",
    "estimate_gravity_vector",
    "remove_gravity",
    # sync
    "SyncTapPair",
    "align_to_reference",
    "detect_sync_taps",
    "estimate_drift_ppm",
    "resample_linear",
    # features
    "HapticTargets",
    "centroid_to_sharpness",
    "detect_onsets",
    "extract_targets",
    "hilbert_envelope",
    "instantaneous_frequency",
    "rms_envelope",
    "spectral_centroid",
]
