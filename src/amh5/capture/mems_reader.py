"""USB-CDC binary frame reader for the ESP32-S3 MEMS stream (Path A).

The firmware (see ``firmware/esp32s3-mems-streamer``) emits fixed-size binary
frames over the native USB-CDC port. This module defines the typed frame layout
and an abstract reader interface. The concrete serial implementation requires the
optional ``[capture]`` extra (``pyserial``); the base class imports cleanly
without it so the rest of the pipeline can be developed and tested offline.

Binary frame layout (little-endian), matching ``amh5_pins.h``::

    magic   : uint16   0xA3D5  (frame sync word)
    seq     : uint32   monotonic frame counter (for drop detection)
    micros  : uint32   ESP32 microsecond timestamp
    ax,ay,az: int16 x3 right-justified acceleration counts

The LIS3DH left-justifies its samples in the 16-bit registers. The **firmware** shifts
them down (see ``left_shift_bits`` in the sensor preset), so one count here is always
``sensitivity_mg_per_lsb``. The host never shifts.
"""

from __future__ import annotations

import struct
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

from ..config import DEFAULT_MEMS, ESP32_PINS, MemsSensorSpec

#: Frame sync word; must match ``AMH5_FRAME_MAGIC`` in ``amh5_pins.h``.
FRAME_MAGIC = 0xA3D5

#: ``struct`` format for one binary frame: magic, seq, micros, ax, ay, az.
FRAME_FORMAT = "<HIIhhh"
FRAME_SIZE = struct.calcsize(FRAME_FORMAT)


@dataclass(frozen=True)
class MemsFrame:
    """One decoded MEMS sample frame."""

    seq: int
    micros: int
    ax: int
    ay: int
    az: int

    def to_g(self, sensor: MemsSensorSpec = DEFAULT_MEMS) -> tuple[float, float, float]:
        """Convert raw counts to g using the sensor's mg/LSB sensitivity."""
        scale = sensor.sensitivity_mg_per_lsb / 1000.0
        return (self.ax * scale, self.ay * scale, self.az * scale)


@dataclass
class MemsReaderConfig:
    """Configuration for a MEMS reader."""

    port: str = ""  # e.g. "COM5"; empty means "auto-detect / not yet set"
    baudrate: int = 2_000_000  # native USB-CDC ignores this but kept for API parity
    sensor: MemsSensorSpec = DEFAULT_MEMS
    spi_bus: str = ESP32_PINS.bus


class MemsReader(ABC):
    """Abstract USB-CDC MEMS frame reader.

    Concrete subclasses open the serial port and yield :class:`MemsFrame` objects.
    """

    def __init__(self, config: MemsReaderConfig | None = None) -> None:
        self.config = config or MemsReaderConfig()

    @staticmethod
    def decode_frame(buffer: bytes) -> MemsFrame:
        """Decode a single ``FRAME_SIZE``-byte frame.

        Raises:
            ValueError: If the buffer is the wrong size or the magic word is bad.
        """
        if len(buffer) != FRAME_SIZE:
            raise ValueError(f"expected {FRAME_SIZE} bytes, got {len(buffer)}")
        magic, seq, micros, ax, ay, az = struct.unpack(FRAME_FORMAT, buffer)
        if magic != FRAME_MAGIC:
            raise ValueError(f"bad frame magic 0x{magic:04X}")
        return MemsFrame(seq=seq, micros=micros, ax=ax, ay=ay, az=az)

    @abstractmethod
    def open(self) -> None:
        """Open the underlying transport."""

    @abstractmethod
    def close(self) -> None:
        """Close the underlying transport."""

    @abstractmethod
    def frames(self) -> Iterator[MemsFrame]:
        """Yield decoded frames until the stream is closed."""

    def __enter__(self) -> MemsReader:
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class StubMemsReader(MemsReader):
    """A no-hardware reader that raises on use.

    Lets the package import and be unit-tested without ``pyserial`` or a board.
    Replace with a ``pyserial``-backed reader for real captures.
    """

    def open(self) -> None:  # pragma: no cover - trivial stub
        raise NotImplementedError(
            "StubMemsReader has no hardware backend. Install the '[capture]' extra "
            "and provide a pyserial-based MemsReader implementation."
        )

    def close(self) -> None:  # pragma: no cover - trivial stub
        return None

    def frames(self) -> Iterator[MemsFrame]:  # pragma: no cover - trivial stub
        raise NotImplementedError("StubMemsReader cannot stream frames.")
        yield  # unreachable; marks this as a generator
