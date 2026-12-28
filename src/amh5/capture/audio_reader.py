"""48 kHz piezo (and optional reference) audio reader (Path B).

Captures the passive piezo contact-mic stream from the USB sound-card dongle at
48 kHz, and optionally a reference-audio stream for alignment. The concrete
capture backend needs the optional ``[capture]`` extra (``sounddevice`` /
``soundfile``); the interface here imports without it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..config import PIEZO_AUDIO


@dataclass(frozen=True)
class AudioFrame:
    """A block of captured audio samples."""

    samples: NDArray[np.float32]
    sample_rate_hz: int


@dataclass
class AudioReaderConfig:
    """Configuration for an audio reader."""

    device: str | int | None = None  # sounddevice device index / name
    sample_rate_hz: int = PIEZO_AUDIO.sample_rate_hz
    channels: int = 1
    blocksize: int = 1024
    capture_reference: bool = False


class AudioReader(ABC):
    """Abstract 48 kHz audio reader for the piezo contact mic."""

    def __init__(self, config: AudioReaderConfig | None = None) -> None:
        self.config = config or AudioReaderConfig()

    @abstractmethod
    def open(self) -> None:
        """Open the capture device."""

    @abstractmethod
    def close(self) -> None:
        """Close the capture device."""

    @abstractmethod
    def read(self, duration_s: float) -> AudioFrame:
        """Capture *duration_s* seconds and return the samples."""

    def __enter__(self) -> AudioReader:
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class StubAudioReader(AudioReader):
    """A no-hardware reader that raises on use (keeps imports dependency-free)."""

    def open(self) -> None:  # pragma: no cover - trivial stub
        raise NotImplementedError(
            "StubAudioReader has no backend. Install the '[capture]' extra and "
            "provide a sounddevice-based AudioReader implementation."
        )

    def close(self) -> None:  # pragma: no cover - trivial stub
        return None

    def read(self, duration_s: float) -> AudioFrame:  # pragma: no cover - trivial stub
        raise NotImplementedError("StubAudioReader cannot capture audio.")
