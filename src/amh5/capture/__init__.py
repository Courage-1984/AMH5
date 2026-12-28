"""Phase 1 dual-stream synchronised capture.

* :mod:`amh5.capture.mems_reader` — USB-CDC binary frame reader (Path A).
* :mod:`amh5.capture.audio_reader` — 48 kHz piezo / reference audio reader (Path B).
* :mod:`amh5.capture.session` — take orchestrator (stillness → Start tap → capture
  → End tap → save bundle).

The hardware-touching readers are interfaces with stub implementations so the
package imports cleanly without the optional ``[capture]`` dependencies; wire in
real I/O behind these interfaces.
"""

from __future__ import annotations

from .audio_reader import AudioFrame, AudioReader, AudioReaderConfig
from .mems_reader import MemsFrame, MemsReader, MemsReaderConfig
from .session import CaptureSession, SessionConfig

__all__ = [
    "AudioFrame",
    "AudioReader",
    "AudioReaderConfig",
    "MemsFrame",
    "MemsReader",
    "MemsReaderConfig",
    "CaptureSession",
    "SessionConfig",
]
