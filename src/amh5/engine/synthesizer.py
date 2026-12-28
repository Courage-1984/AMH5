"""Input-agnostic generative haptic synthesis pipeline.

The engine turns a novel input (audio, video, typing or UI events) into haptic
output. Each modality is normalised to a common feature sequence by an *adapter*
(:mod:`amh5.engine.adapters`); the model maps features to the three target
channels; an exporter (:mod:`amh5.exporters`) renders a playable artefact such as
a Core Haptics ``.ahap`` or an LRA drive envelope.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from ..exporters.ahap import targets_to_ahap


class InputAdapter(Protocol):
    """Normalises a modality-specific input into a feature sequence.

    Implementations return a ``(T, input_dim)`` float array aligned to ``fs``.
    """

    def to_features(self, data: object, fs: float) -> NDArray[np.float64]: ...


class SynthModel(Protocol):
    """Minimal model protocol the engine depends on (keeps it torch-free)."""

    def forward(self, features: NDArray[np.float64]) -> NDArray[np.float64]: ...


@dataclass
class SynthOutput:
    """Result of a synthesis run.

    Attributes:
        fs: Sample/frame rate of the target sequences.
        intensity: Intensity (0–1) sequence.
        sharpness: Sharpness (0–1) sequence.
        onset: Onset-strength (0–1) sequence.
    """

    fs: float
    intensity: NDArray[np.float64]
    sharpness: NDArray[np.float64]
    onset: NDArray[np.float64]

    def onset_indices(self, threshold: float = 0.5) -> NDArray[np.intp]:
        """Return sample indices where onset strength crosses *threshold*."""
        above = self.onset >= threshold
        rising = np.flatnonzero(above & ~np.r_[False, above[:-1]])
        return rising.astype(np.intp)

    def to_ahap(self, *, project: str = "AMH5") -> dict:
        """Render this output as a Core Haptics AHAP document."""
        return targets_to_ahap(
            self.intensity,
            self.fs,
            sharpness_times=np.arange(self.sharpness.size) / self.fs,
            sharpness=self.sharpness,
            onset_indices=self.onset_indices(),
            project=project,
        )


class HapticSynthEngine:
    """Modular synthesis engine wiring adapters → model → targets.

    Args:
        model: A trained model implementing :class:`SynthModel`.
        adapters: Mapping of modality name to :class:`InputAdapter`.
    """

    def __init__(self, model: SynthModel, adapters: dict[str, InputAdapter] | None = None) -> None:
        self.model = model
        self.adapters = adapters or {}

    def register_adapter(self, modality: str, adapter: InputAdapter) -> None:
        """Register an input adapter for *modality*."""
        self.adapters[modality] = adapter

    def synthesize(self, modality: str, data: object, fs: float) -> SynthOutput:
        """Synthesise haptic targets from *data* of the given *modality*.

        Raises:
            KeyError: If no adapter is registered for *modality*.
        """
        if modality not in self.adapters:
            raise KeyError(f"no adapter registered for modality {modality!r}")
        features = self.adapters[modality].to_features(data, fs)
        targets = np.asarray(self.model.forward(features), dtype=np.float64)
        if targets.ndim != 2 or targets.shape[1] < 3:
            raise ValueError("model must return a (T, >=3) target array")
        return SynthOutput(
            fs=float(fs),
            intensity=np.clip(targets[:, 0], 0.0, 1.0),
            sharpness=np.clip(targets[:, 1], 0.0, 1.0),
            onset=np.clip(targets[:, 2], 0.0, 1.0),
        )
