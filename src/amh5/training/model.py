"""Phase 2 generative haptic model interface.

Defines :class:`HapticSynthesizerBase`, the contract every AMH5 synthesis model
implements, and a starter architecture spec for a temporal convolutional /
transformer sequence model that maps an input feature sequence (from audio,
video, typing or UI events) to the three haptic target channels
(intensity, sharpness, onset).

``torch`` is imported lazily inside the concrete builder so this module (and the
package) import without the ``[ml]`` extra present.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from numpy.typing import NDArray


@dataclass
class ModelConfig:
    """Hyper-parameters for the starter haptic synthesiser.

    Attributes:
        input_dim: Number of input features per timestep (adapter-dependent).
        hidden_dim: Hidden width of the temporal backbone.
        num_layers: Number of temporal/transformer blocks.
        kernel_size: Temporal convolution kernel (TCN variant).
        num_heads: Attention heads (transformer variant).
        output_dim: Target channels — intensity, sharpness, onset (default 3).
        architecture: ``"tcn"`` or ``"transformer"``.
        device: Torch device string; ``"cuda"`` targets the local RTX 4080.
    """

    input_dim: int = 64
    hidden_dim: int = 256
    num_layers: int = 6
    kernel_size: int = 5
    num_heads: int = 8
    output_dim: int = 3
    architecture: str = "tcn"
    device: str = "cuda"


class HapticSynthesizerBase(ABC):
    """Abstract base for generative haptic synthesis models.

    Implementations consume a ``(T, input_dim)`` feature sequence and produce a
    ``(T, output_dim)`` target sequence whose channels are
    ``[intensity, sharpness, onset]``.
    """

    def __init__(self, config: ModelConfig) -> None:
        self.config = config

    @abstractmethod
    def build(self) -> Any:
        """Construct and return the underlying model object (e.g. ``nn.Module``)."""

    @abstractmethod
    def forward(self, features: NDArray[Any]) -> NDArray[Any]:
        """Map an input feature sequence to haptic targets."""

    @abstractmethod
    def load_weights(self, path: str) -> None:
        """Load trained weights from *path*."""

    @abstractmethod
    def save_weights(self, path: str) -> None:
        """Persist trained weights to *path*."""


def build_torch_model(config: ModelConfig) -> Any:  # pragma: no cover - needs torch
    """Build the starter PyTorch backbone described by *config*.

    Imports ``torch`` lazily; raises a clear error if the ``[ml]`` extra is absent.
    """
    try:
        import torch
        from torch import nn
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise ImportError(
            "PyTorch is required for model building. Install the '[ml]' extra: "
            "`uv sync --extra ml`."
        ) from exc

    class _TCNBlock(nn.Module):
        def __init__(self, channels: int, kernel: int, dilation: int) -> None:
            super().__init__()
            pad = (kernel - 1) * dilation // 2
            self.conv = nn.Conv1d(channels, channels, kernel, padding=pad, dilation=dilation)
            self.norm = nn.BatchNorm1d(channels)
            self.act = nn.GELU()

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.act(self.norm(self.conv(x))) + x

    class _HapticTCN(nn.Module):
        def __init__(self, cfg: ModelConfig) -> None:
            super().__init__()
            self.inp = nn.Conv1d(cfg.input_dim, cfg.hidden_dim, 1)
            self.blocks = nn.ModuleList(
                [_TCNBlock(cfg.hidden_dim, cfg.kernel_size, 2**i) for i in range(cfg.num_layers)]
            )
            self.out = nn.Conv1d(cfg.hidden_dim, cfg.output_dim, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            # x: (B, T, input_dim) -> (B, input_dim, T)
            h = self.inp(x.transpose(1, 2))
            for blk in self.blocks:
                h = blk(h)
            return self.out(h).transpose(1, 2)  # (B, T, output_dim)

    return _HapticTCN(config).to(config.device)
