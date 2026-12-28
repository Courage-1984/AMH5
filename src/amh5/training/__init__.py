"""Phase 2 model interfaces and training harness (PyTorch, CUDA-ready).

PyTorch is an optional dependency (the ``[ml]`` extra). These modules define the
model interface and training config without importing ``torch`` at module load,
so the package imports on a machine without the ML stack installed.
"""

from __future__ import annotations

from .model import HapticSynthesizerBase, ModelConfig
from .trainer import TrainerConfig, train

__all__ = [
    "HapticSynthesizerBase",
    "ModelConfig",
    "TrainerConfig",
    "train",
]
