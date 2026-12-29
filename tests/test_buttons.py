"""The Sync and Mark buttons: from the raw stream and the audio pulse to the stored take."""

from __future__ import annotations

import struct

import numpy as np
import pytest

from amh5.capture.mems_reader import (
    EVENT_FORMAT,
    EVENT_MAGIC,
    FRAME_FORMAT,
    FRAME_MAGIC,
    ButtonEvent,
    MemsFrame,
    event_index,
    split_stream,
)
from amh5.dsp.sync import SyncTapPair, align_to_reference, detect_sync_pulses
from amh5.schema import ButtonKind, ButtonPress, TakeMetadata


def _sample(seq: int, micros: int, x: int = 0) -> bytes:
    return struct.pack(FRAME_FORMAT, FRAME_MAGIC, seq, micros, x, 0, 256)


def _press(seq: int, micros: int, kind: int) -> bytes:
    return struct.pack(EVENT_FORMAT, EVENT_MAGIC, seq, micros, kind, 10_000, 0)


def test_samples_and_presses_are_told_apart() -> None:
    data = _sample(0, 0) + _press(0, 100, 1) + _sample(1, 312) + _press(1, 400, 2) + b"\xd5"
    frames, events, tail = split_stream(data)
    assert [f.seq for f in frames] == [0, 1]
    assert [e.kind for e in events] == [ButtonKind.SYNC, ButtonKind.MARK]
    assert tail == b"\xd5"


def test_stream_can_be_cut_anywhere() -> None:
    data = b"".join(_sample(i, i * 312) for i in range(5)) + _press(0, 9, 1)
    for cut in range(len(data)):
        first, early, tail = split_stream(data[:cut])
        second, late, rest = split_stream(tail + data[cut:])
        assert [f.seq for f in first + second] == list(range(5)), cut
        assert len(early + late) == 1 and rest == b""


def test_reader_recovers_after_text_and_lookalike_bytes() -> None:
    # An X value equal to the sync word, straight after a lost piece of the stream.
    lookalike = _sample(7, 0, x=FRAME_MAGIC - 0x10000)
    data = b"AMH5: no ADXL345 found.\r\n" + lookalike[5:] + _sample(8, 312) + _sample(9, 624)
    frames, events, _ = split_stream(data)
    assert [f.seq for f in frames] == [8, 9]
    assert events == []


def test_unknown_button_is_skipped() -> None:
    frames, events, _ = split_stream(_sample(0, 0) + _press(0, 5, 9) + _sample(1, 312))
    assert [f.seq for f in frames] == [0, 1]
    assert events == []


def test_press_is_placed_at_the_nearest_sample_even_when_the_clock_wraps() -> None:
    start = (1 << 32) - 1000
    frames = [MemsFrame(i, (start + i * 312) % (1 << 32), 0, 0, 0) for i in range(10)]
    event = ButtonEvent(0, (start + 5 * 312 + 100) % (1 << 32), ButtonKind.MARK, 2000)
    assert event_index(event, frames) == 5
    with pytest.raises(ValueError, match="outside"):
        event_index(ButtonEvent(0, 5_000_000, ButtonKind.MARK, 2000), frames)


FS = 48_000


def _channel(presses: list[tuple[float, float]], seconds: float = 3.0) -> np.ndarray:
    """A recorded sync channel: pulses through an input that blocks DC, plus noise."""
    x = np.zeros(int(seconds * FS))
    for at, ms in presses:
        x[int(at * FS) : int(at * FS) + int(ms * FS / 1000)] = 0.3
    out, slow = np.empty_like(x), 0.0
    k = 1 - np.exp(-2 * np.pi * 5 / FS)  # 5 Hz high-pass
    for i, v in enumerate(x):
        slow += k * (v - slow)
        out[i] = v - slow
    return out + np.random.default_rng(1).normal(0, 0.002, x.size)


@pytest.mark.parametrize("sign", [1, -1])
def test_pulses_are_found_to_the_sample(sign: int) -> None:
    channel = sign * _channel([(0.5, 10), (1.25, 2), (2.5, 10)])
    channel[int(2.0 * FS)] = sign * 0.3  # a single-sample tick is not a press
    pulses = detect_sync_pulses(channel, FS)
    assert [p.length_ms for p in pulses] == [10, 2, 10]
    assert [p.index for p in pulses] == pytest.approx([24_000, 60_000, 120_000], abs=1)


def test_silent_channel_has_no_pulses() -> None:
    assert detect_sync_pulses(np.zeros(1000), FS) == []
    assert detect_sync_pulses(np.array([]), FS) == []


def test_two_sync_presses_line_up_two_clocks() -> None:
    """Pulses replace the tap *positions*; the existing alignment does the rest."""
    pulses = detect_sync_pulses(_channel([(0.5, 10), (2.5, 10)]), FS)
    audio = SyncTapPair(pulses[0].index, pulses[-1].index)
    rate = 3200 * (1 + 80e-6)  # this ESP32 runs 80 ppm fast
    mems = SyncTapPair(round(0.5 * rate), round(2.5 * rate))
    ramp = np.arange(int(3 * rate), dtype=float) / rate  # the true time of each sample
    aligned = align_to_reference(ramp, mems, audio, 3 * FS)
    middle = slice(audio.start_idx, audio.end_idx)
    error = aligned[middle] - np.arange(3 * FS)[middle] / FS
    assert np.abs(error).max() < 1 / 3200


def test_presses_are_stored_with_the_take(tmp_path) -> None:
    presses = (ButtonPress(ButtonKind.SYNC, 1600, 24_000), ButtonPress(ButtonKind.MARK, 4000))
    TakeMetadata(take_id="t", button_presses=presses).write(tmp_path)
    assert TakeMetadata.load(tmp_path).button_presses == presses
