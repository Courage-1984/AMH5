"""Take orchestrator: stillness → Start tap → capture → End tap → save bundle.

Co-ordinates the two readers and enforces the data-integrity rules for one take:

1. Confirm speaker isolation is configured (metadata flag).
2. Record a 2-second static stillness baseline (rule 4).
3. Prompt for the Start sync tap (rule 2).
4. Capture both streams through the stimulus.
5. Prompt for the End sync tap (rule 2).
6. Persist the bundle (``meta.json`` + signal files) under ``data/raw``.

This module provides the orchestration skeleton and bundle layout; the actual
blocking I/O calls are delegated to the (injected) readers so the flow can be
unit-tested with fakes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..config import PATHS, MountingMode
from ..schema import TakeMetadata
from .audio_reader import AudioReader
from .mems_reader import MemsReader


@dataclass
class SessionConfig:
    """Configuration for a capture session."""

    take_id: str
    mounting_mode: MountingMode = MountingMode.FACE_DOWN_FOAM
    stimulus: str = "apple_music_haptics"
    stillness_baseline_s: float = 2.0
    output_root: Path = field(default_factory=lambda: PATHS.data_raw)


class CaptureSession:
    """Orchestrates a single synchronised dual-stream take.

    Args:
        config: Session parameters.
        mems_reader: An (opened or openable) MEMS reader for Path A.
        audio_reader: An (opened or openable) audio reader for Path B.
    """

    def __init__(
        self,
        config: SessionConfig,
        mems_reader: MemsReader,
        audio_reader: AudioReader,
    ) -> None:
        self.config = config
        self.mems_reader = mems_reader
        self.audio_reader = audio_reader

    @property
    def bundle_dir(self) -> Path:
        """Directory where this take's files are written."""
        return self.config.output_root / self.config.take_id

    def build_metadata(self) -> TakeMetadata:
        """Create the metadata record from the session config and the MEMS sensor in use."""
        return TakeMetadata.for_sensor(
            self.config.take_id,
            self.mems_reader.config.sensor,
            mounting_mode=self.config.mounting_mode,
            stimulus=self.config.stimulus,
            stillness_baseline_s=self.config.stillness_baseline_s,
        )

    def prepare_bundle(self) -> Path:
        """Create the output directory and write the initial ``meta.json``.

        Returns:
            The bundle directory path.
        """
        self.bundle_dir.mkdir(parents=True, exist_ok=True)
        self.build_metadata().write(self.bundle_dir)
        return self.bundle_dir

    def run(self) -> Path:  # pragma: no cover - requires hardware readers
        """Execute the full capture flow and return the saved bundle directory.

        This is the live-capture entrypoint. It is intentionally not exercised in
        unit tests (it blocks on hardware); the orchestration order it encodes is
        the contract the readers must satisfy.
        """
        raise NotImplementedError(
            "Live capture requires concrete MEMS and audio readers and the "
            "'[capture]' extra. Use prepare_bundle()/build_metadata() for the "
            "offline parts, and wire real readers in to run a take."
        )
