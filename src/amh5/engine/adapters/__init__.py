"""Per-modality input adapters for the generative haptic engine.

Each adapter normalises one input modality (audio, video, interactive typing, iOS
UI events) into the common ``(T, input_dim)`` feature sequence the model consumes.
Concrete adapters are added here; the audio adapter below is a dependency-light
reference implementation built on the Phase 1 DSP feature extractors.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from ...dsp.features import hilbert_envelope, rms_envelope, spectral_centroid


class AudioFeatureAdapter:
    """Turn a raw audio waveform into a compact feature sequence.

    Produces a ``(T, 3)`` sequence of ``[rms, hilbert_envelope, spectral_centroid]``
    sampled on the RMS frame grid — a minimal but working adapter the engine can
    drive end-to-end before richer feature sets are added.
    """

    def __init__(self, frame_s: float = 0.02, hop_s: float = 0.01) -> None:
        self.frame_s = frame_s
        self.hop_s = hop_s

    def to_features(self, data: object, fs: float) -> NDArray[np.float64]:
        """Return a ``(T, 3)`` feature sequence for the audio in *data*."""
        x = np.asarray(data, dtype=np.float64).reshape(-1)
        times, rms = rms_envelope(x, fs, frame_s=self.frame_s, hop_s=self.hop_s)
        _, centroid = spectral_centroid(x, fs, frame_s=self.frame_s, hop_s=self.hop_s)
        env = hilbert_envelope(x, normalise=True)
        # Sample the dense Hilbert envelope at the RMS frame centres.
        idx = np.clip((times * fs).astype(int), 0, max(0, env.size - 1))
        env_frames = env[idx] if env.size else np.zeros_like(rms)
        n = min(rms.size, centroid.size, env_frames.size)
        return np.column_stack([rms[:n], env_frames[:n], centroid[:n]])


__all__ = ["AudioFeatureAdapter"]
