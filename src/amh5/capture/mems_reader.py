"""USB-CDC binary frame reader for the ESP32-S3 MEMS stream (Path A).

The firmware (see ``firmware/esp32s3-mems-streamer``) emits fixed-size binary
frames over the native USB-CDC port. This module defines the typed frame layout
and an abstract reader interface. The concrete serial implementation requires the
optional ``[capture]`` extra (``pyserial``); the base class imports cleanly
without it so the rest of the pipeline can be developed and tested offline.

Binary frame layout (little-endian), matching ``amh5_pins.h``::

    magic   : uint16   0xA3D5  (frame sync word)
    seq     : uint32   frame counter; a gap means samples were lost
    micros  : uint32   ESP32 microsecond time at which the sample was taken
    ax,ay,az: int16 x3 right-justified acceleration counts

The LIS3DH left-justifies its samples in the 16-bit registers. The **firmware** shifts
them down (see ``left_shift_bits`` in the sensor preset), so one count here is always
``sensitivity_mg_per_lsb``. The host never shifts.

Button presses travel in the same stream as frames of the same size, with their own
sync word::

    magic   : uint16   0xA3D6
    seq     : uint32   press counter
    micros  : uint32   time at which the sync pulse rose
    kind    : uint16   1 = Sync, 2 = Mark
    pulse_us: uint16   length of the pulse sent to the audio recording
    spare   : uint16   0
"""

from __future__ import annotations

import struct
from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from ..config import DEFAULT_MEMS, ESP32_PINS, MemsSensorSpec
from ..schema import ButtonKind

#: Frame sync word; must match ``AMH5_FRAME_MAGIC`` in ``amh5_pins.h``.
FRAME_MAGIC = 0xA3D5

#: ``struct`` format for one binary frame: magic, seq, micros, ax, ay, az.
FRAME_FORMAT = "<HIIhhh"
FRAME_SIZE = struct.calcsize(FRAME_FORMAT)

#: Sync word and layout of a button event; must match ``AMH5Event``.
EVENT_MAGIC = 0xA3D6
EVENT_FORMAT = "<HIIHHH"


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


@dataclass(frozen=True)
class ButtonEvent:
    """One press of a button on the cradle."""

    seq: int
    micros: int
    kind: ButtonKind
    pulse_us: int


def decode_event(buffer: bytes) -> ButtonEvent:
    """Decode one button event.

    Raises:
        ValueError: If the size, sync word or button is wrong.
    """
    if len(buffer) != FRAME_SIZE:
        raise ValueError(f"expected {FRAME_SIZE} bytes, got {len(buffer)}")
    magic, seq, micros, kind, pulse_us, _ = struct.unpack(EVENT_FORMAT, buffer)
    if magic != EVENT_MAGIC:
        raise ValueError(f"bad event magic 0x{magic:04X}")
    return ButtonEvent(seq=seq, micros=micros, kind=_KIND_CODES[kind], pulse_us=pulse_us)


_KIND_CODES = {1: ButtonKind.SYNC, 2: ButtonKind.MARK}
_WORDS = {struct.pack("<H", FRAME_MAGIC), struct.pack("<H", EVENT_MAGIC)}


def split_stream(data: bytes) -> tuple[list[MemsFrame], list[ButtonEvent], bytes]:
    """Separate raw bytes into samples, button events and an unfinished tail.

    Text and damaged bytes are skipped. After a break, a sync word only counts when the
    next frame also starts with one (or the data ends there), because sample values can
    look like a sync word. Pass the tail back in front of the next block.
    """
    frames: list[MemsFrame] = []
    events: list[ButtonEvent] = []
    at, locked = 0, False
    while at + FRAME_SIZE <= len(data):
        block = data[at : at + FRAME_SIZE]
        follows = data[at + FRAME_SIZE : at + FRAME_SIZE + 2]
        if block[:2] in _WORDS and (locked or len(follows) < 2 or follows in _WORDS):
            try:
                if block[:2] == struct.pack("<H", FRAME_MAGIC):
                    frames.append(MemsReader.decode_frame(block))
                else:
                    events.append(decode_event(block))
                at, locked = at + FRAME_SIZE, True
                continue
            except KeyError:  # not a button this version knows: damaged bytes
                pass
        at, locked = at + 1, False
    return frames, events, data[at:]


def event_index(event: ButtonEvent, frames: Sequence[MemsFrame]) -> int:
    """Index of the sample taken nearest to a button press.

    Raises:
        ValueError: If the press lies outside the frames.
    """
    if not frames:
        raise ValueError("no frames to place the event in")
    wrap = 1 << 32
    stamps = np.array([f.micros for f in frames], dtype=np.int64)
    offset = (stamps - event.micros + wrap // 2) % wrap - wrap // 2  # the counter may wrap
    nearest = int(np.argmin(np.abs(offset)))
    if abs(int(offset[nearest])) > 10_000:
        raise ValueError("the press lies outside these frames")
    return nearest


@dataclass(frozen=True)
class StreamTiming:
    """What a run of frames says about its own timing."""

    rate_hz: float  # true sample rate, on the ESP32's clock
    gaps: int  # places where samples were lost


def measure_timing(frames: Sequence[MemsFrame]) -> StreamTiming:
    """Derive the true sample rate from the ``micros`` stamps, and count gaps.

    The sensor's clock is only near its nominal rate, so conversions must use this
    figure and not ``odr_hz``. The rate is a straight-line fit over the longest run
    without a gap, so jitter in single stamps averages out. Both counters may wrap.

    Raises:
        ValueError: If there are too few frames, or the board restarted part-way.
    """
    if len(frames) < 3:
        raise ValueError("need at least 3 frames to measure the sample rate")
    wrap = 1 << 32
    seq = np.diff(np.array([f.seq for f in frames], dtype=np.int64)) % wrap
    if np.any((seq == 0) | (seq > wrap // 2)):
        raise ValueError("frame counter went backwards: the board restarted")
    breaks = np.flatnonzero(seq != 1)
    edges = np.concatenate(([0], breaks + 1, [len(frames)]))
    longest = int(np.argmax(np.diff(edges)))
    start, stop = int(edges[longest]), int(edges[longest + 1])
    if stop - start < 3:
        raise ValueError("too many gaps to measure the sample rate")
    stamps = np.array([f.micros for f in frames[start:stop]], dtype=np.int64)
    # Signed steps, because a late stamp can overtake the one after it.
    steps = (np.diff(stamps) + wrap // 2) % wrap - wrap // 2
    elapsed = np.concatenate(([0], np.cumsum(steps)))
    period_us = np.polyfit(np.arange(len(elapsed)), elapsed, 1)[0]
    if period_us <= 0:
        raise ValueError("time stamps do not advance")
    return StreamTiming(rate_hz=1e6 / float(period_us), gaps=len(breaks))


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
