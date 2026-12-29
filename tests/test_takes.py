"""Take metadata round trips, schema migration, and dataset admission."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from amh5.capture import CaptureSession, MemsReaderConfig, SessionConfig
from amh5.capture.mems_reader import StubMemsReader
from amh5.config import MEMS_PRESETS, MountingMode, SensorModel
from amh5.dataset import build_manifest, validate_take
from amh5.dataset.manifest import TakeValidationError
from amh5.schema import SAST, SCHEMA_VERSION, SchemaVersionError, SyncTaps, TakeMetadata

TAPS = SyncTaps(100, 5000, 3500, 178000)
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def good_take(**fields) -> TakeMetadata:
    return TakeMetadata(**{"take_id": "t1", "sync_taps": TAPS, **fields})


def test_round_trip_keeps_every_field(tmp_path: Path) -> None:
    take = good_take(
        mounting_mode=MountingMode.PRINTED_CRADLE,
        firmware_version="0.2.0",
        sensor_placement="A",
        sensor_to_phone_rotation=IDENTITY,
    )
    take.write(tmp_path)
    assert TakeMetadata.load(tmp_path) == take


def test_old_take_is_migrated_with_unknowns_not_defaults() -> None:
    old = good_take().to_dict()
    new_fields = ("full_scale_g", "sensitivity_mg_per_lsb", "sensor_mode", "bandwidth_hz")
    new_fields += ("firmware_version", "path_b_buffered", "sensor_placement")
    for name in (*new_fields, "sensor_to_phone_rotation"):
        del old[name]
    old["schema_version"] = "1.0.0"
    old["mounting_mode"] = "face_up_split_cradle"
    take = TakeMetadata.from_dict(old)
    assert take.schema_version == SCHEMA_VERSION
    assert take.mounting_mode is MountingMode.FACE_UP_SPLIT_CRADLE
    assert all(getattr(take, name) is None for name in new_fields)


def test_newer_schema_is_refused() -> None:
    with pytest.raises(SchemaVersionError, match="9.0.0"):
        TakeMetadata.from_dict({**good_take().to_dict(), "schema_version": "9.0.0"})


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"speaker_isolated": False}, "isolated"),
        ({"stillness_baseline_s": 0.0}, "stillness"),
        ({"sync_taps": SyncTaps(5000, 100, 3500, 178000)}, "MEMS End tap"),
        ({"sync_taps": SyncTaps(100, 5000, 3500, 3500)}, "audio End tap"),
        ({"sync_taps": SyncTaps(-1, 5000, 3500, 178000)}, "negative"),
        ({"sync_taps": SyncTaps(100, 5000, 3500, None)}, "required"),
    ],
)
def test_takes_that_break_the_integrity_rules_are_refused(fields: dict, reason: str) -> None:
    validate_take(good_take())
    with pytest.raises(TakeValidationError, match=reason):
        validate_take(good_take(**fields))


def test_one_bad_take_never_stops_the_manifest(tmp_path: Path) -> None:
    good = good_take().to_dict()
    bundles = {
        "a_good": good,
        "b_enum": {**good, "mounting_mode": "hovering"},
        "c_field": {**good, "surprise": 1},
        "d_list": [1, 2],
        "e_rule": {**good, "speaker_isolated": False},
        "f_taps": {**good, "sync_taps": {"mems_start_idx": "x", "mems_end_idx": 3}},
    }
    for name, data in bundles.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "meta.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "g_json").mkdir()
    (tmp_path / "g_json" / "meta.json").write_text("{not json", encoding="utf-8")

    manifest = build_manifest(tmp_path)
    assert [r.take_id for r in manifest.records] == ["t1"]
    assert [Path(s.directory).name[0] for s in manifest.skipped] == list("bcdefg")
    assert all(s.reason for s in manifest.skipped)
    assert len(manifest.to_dict()["skipped"]) == 6


def test_session_records_the_sensor_actually_in_use() -> None:
    adxl = MEMS_PRESETS[SensorModel.ADXL345]
    session = CaptureSession(
        SessionConfig(take_id="t2"),
        StubMemsReader(MemsReaderConfig(sensor=adxl)),
        audio_reader=None,  # type: ignore[arg-type]  # not used offline
    )
    meta = session.build_metadata()
    assert (meta.sensor_model, meta.odr_hz) == (SensorModel.ADXL345, 3200.0)
    assert (meta.sensitivity_mg_per_lsb, meta.bandwidth_hz) == (3.9, 1600.0)


def test_sast_is_two_hours_ahead_of_utc() -> None:
    noon = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    assert noon.astimezone(SAST).strftime("%d/%m/%Y %H:%M") == "29/12/2026 14:00"
