"""Phase 2 generative haptic engine (real-time and offline).

* :mod:`amh5.engine.synthesizer` — input-agnostic synthesis pipeline.
* :mod:`amh5.engine.adapters` — per-modality input adapters (audio, video,
  typing, UI events) that produce the common feature sequence the model consumes.
"""

from __future__ import annotations

from .synthesizer import HapticSynthEngine, SynthOutput

__all__ = ["HapticSynthEngine", "SynthOutput"]
