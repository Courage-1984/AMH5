"""Training pipeline entrypoint skeleton (PyTorch, CUDA-ready).

Defines the training configuration and a :func:`train` entrypoint. The heavy
lifting imports ``torch`` lazily so the module loads without the ``[ml]`` extra.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import PATHS
from .model import ModelConfig


@dataclass
class TrainerConfig:
    """Training hyper-parameters and run bookkeeping."""

    model: ModelConfig
    manifest_path: Path
    output_dir: Path = PATHS.models
    epochs: int = 100
    batch_size: int = 32
    learning_rate: float = 3e-4
    weight_decay: float = 1e-4
    seed: int = 1984
    device: str = "cuda"


def train(config: TrainerConfig) -> Path:  # pragma: no cover - requires torch + data
    """Run the training loop and return the path to the best checkpoint.

    This is a skeleton: it validates configuration and lays out the run directory,
    then raises until the data pipeline and loop are implemented. The intended
    flow is: load manifest → build dataset/loaders → build model
    (:func:`amh5.training.model.build_torch_model`) → optimise → checkpoint best.
    """
    config.output_dir.mkdir(parents=True, exist_ok=True)
    if not config.manifest_path.exists():
        raise FileNotFoundError(f"manifest not found: {config.manifest_path}")
    raise NotImplementedError(
        "Training loop not yet implemented. Install the '[ml]' extra, then wire "
        "the dataset loader to build_torch_model() and an optimiser here."
    )
