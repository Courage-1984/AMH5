"""Take metadata round trips, schema migration, and dataset admission."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from amh5.capture import CaptureSession, MemsReaderConfig, SessionConfig
from amh5.capture.mems_reader import StubMemsReader
from amh5.config import MEMS_PRESETS, PLACEMENT_A, MountingMode, SensorModel
from amh5.dataset import TakeRecord, build_manifest, make_split, validate_take
from amh5.dataset.manifest import TakeValidationError
from amh5.dsp.calibration import calibrate_stillness
from amh5.schema import SAST, SCHEMA_VERSION, SchemaVersionError, SyncTaps, TakeMetadata

TAPS = SyncTaps(100, 5000, 3500, 178000)
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def good_take(**fields) -> TakeMetadata:
    checked = {"speaker_isolated": True, "stillness_baseline_s": 2.0, "baseline_still": True}
    return TakeMetadata(**{"take_id": "t1", "sync_taps": TAPS, **checked, **fields})


def test_round_trip_keeps_every_field(tmp_path: Path) -> None:
    take = good_take(
        mounting_mode=MountingMode.PRINTED_CRADLE,
        firmware_version="0.2.0",
        sensor_placement="A",
        sensor_to_phone_rotation=IDENTITY,
        session_id="s1",
        baseline_gravity_g=(0.0, 0.1, 0.9),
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


def test_unconfirmed_answers_of_old_takes_become_unknown() -> None:
    old = good_take().to_dict() | {"schema_version": "1.1.0"}
    for name in ("session_id", "baseline_still", "baseline_gravity_g"):
        del old[name]
    take = TakeMetadata.from_dict(old)
    assert (take.speaker_isolated, take.stillness_baseline_s) == (None, None)
    with pytest.raises(TakeValidationError, match="nobody confirmed"):
        validate_take(take)
    assert TakeMetadata.from_dict(old | {"speaker_isolated": False}).speaker_isolated is False


def test_newer_schema_is_refused() -> None:
    with pytest.raises(SchemaVersionError, match="9.0.0"):
        TakeMetadata.from_dict({**good_take().to_dict(), "schema_version": "9.0.0"})


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"speaker_isolated": False}, "isolated"),
        ({"speaker_isolated": None}, "nobody confirmed"),
        ({"stillness_baseline_s": 0.0}, "stillness"),
        ({"stillness_baseline_s": None}, "never measured"),
        ({"baseline_still": None}, "never measured"),
        ({"baseline_still": False}, "not still"),
        ({"mounting_mode": MountingMode.DIRECT_ON_DESK}, "comparison only"),
        ({"music_haptics_mode": "isolation_check"}, "no haptics"),
        (
            {"sensor_model": SensorModel.LIS3DH, "odr_hz": 5376.0, "resolution_bits": 8},
            "not an approved mode",
        ),
        ({"odr_hz": 1600.0}, "not an approved mode"),
        ({"sensitivity_mg_per_lsb": 31.2}, "does not match"),
        ({"sensor_model": SensorModel.PIEZO}, "not a MEMS sensor"),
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
        SessionConfig(take_id="t2", speaker_isolated=True),
        StubMemsReader(MemsReaderConfig(sensor=adxl)),
        audio_reader=None,  # type: ignore[arg-type]  # not used offline
    )
    meta = session.build_metadata()
    assert (meta.sensor_model, meta.odr_hz) == (SensorModel.ADXL345, 3200.0)
    assert (meta.sensitivity_mg_per_lsb, meta.bandwidth_hz) == (3.9, 1600.0)


def test_reference_takes_are_admitted_only_on_request(tmp_path: Path) -> None:
    for name, fields in {
        "a": {"mounting_mode": MountingMode.DIRECT_ON_DESK},
        "b": {"music_haptics_mode": "isolation_check"},
    }.items():
        (tmp_path / name).mkdir()
        good_take(take_id=name, **fields).write(tmp_path / name)
    assert build_manifest(tmp_path).records == []
    assert len(build_manifest(tmp_path, include_reference_takes=True).records) == 2


def _session(**fields) -> CaptureSession:
    config = {"take_id": "t3", "speaker_isolated": True, **fields}
    return CaptureSession(
        SessionConfig(**config),
        StubMemsReader(MemsReaderConfig(sensor=MEMS_PRESETS[SensorModel.ADXL345])),
        audio_reader=None,  # type: ignore[arg-type]  # not used offline
    )


def test_session_asks_about_the_speaker_and_records_what_it_is_told() -> None:
    with pytest.raises(TypeError, match="speaker_isolated"):
        SessionConfig(take_id="t3")  # type: ignore[call-arg]
    unknown = _session(speaker_isolated=False).build_metadata()
    assert unknown.speaker_isolated is False
    assert unknown.sensor_placement is unknown.path_b_buffered is unknown.firmware_version is None
    assert unknown.stillness_baseline_s is unknown.baseline_still is None
    meta = _session(
        session_id="s1", placement=PLACEMENT_A, firmware_version="0.2.0", path_b_buffered=True
    ).build_metadata()
    assert (meta.session_id, meta.firmware_version, meta.path_b_buffered) == ("s1", "0.2.0", True)
    assert meta.sensor_placement == "A"
    assert meta.sensor_to_phone_rotation == PLACEMENT_A.sensor_to_phone


@pytest.mark.parametrize(
    ("mode", "z", "noise", "seconds", "reason"),
    [
        (MountingMode.PRINTED_CRADLE, -1.0, 0.01, 3.0, None),
        (MountingMode.FACE_DOWN_FOAM, 1.0, 0.01, 3.0, None),
        (MountingMode.PRINTED_CRADLE, 1.0, 0.01, 3.0, "gravity is 180"),
        (MountingMode.PRINTED_CRADLE, -1.0, 0.2, 3.0, "not still"),
        (MountingMode.PRINTED_CRADLE, -1.0, 0.01, 1.0, "stillness baseline is 1.0 s"),
    ],
)
def test_measured_baseline_decides_admission(mode, z, noise, seconds, reason) -> None:
    fs = 3200.0
    accel = np.random.default_rng(1).normal(0, noise, (int(seconds * fs), 3)) + (0, 0, z)
    meta = replace(
        _session(mounting_mode=mode, placement=PLACEMENT_A).build_metadata(), sync_taps=TAPS
    )
    meta.record_baseline(calibrate_stillness(accel, fs)[1], fs)
    assert TakeMetadata.from_dict(json.loads(meta.to_json())) == meta
    if reason is None:
        validate_take(meta)
    else:
        with pytest.raises(TakeValidationError, match=reason):
            validate_take(meta)


def test_split_keeps_sessions_together_and_stable() -> None:
    def take(name: str, session: str | None, stimulus: str = "video") -> TakeRecord:
        return TakeRecord(name, "", stimulus, "printed_cradle", "ADXL345", session)

    records = [take(f"s{s}-{n}", f"s{s}") for s in range(200) for n in range(3)]
    records += [take(f"loose-{n}", None) for n in range(3)]
    split = make_split(records)
    where = {t: name for name in ("train", "val", "test") for t in getattr(split, name)}
    assert len(where) == len(records)
    assert all(len({where[f"s{s}-{n}"] for n in range(3)}) == 1 for s in range(200))
    assert len({where[f"loose-{n}"] for n in range(3)}) == 1
    assert 0.08 < len(split.test) / len(records) < 0.22
    assert 0.08 < len(split.val) / len(records) < 0.22
    fewer = make_split(reversed(records[300:]))  # neither order nor new takes matter
    assert all(
        t in getattr(split, name) for name in ("train", "val", "test") for t in getattr(fewer, name)
    )
    with pytest.raises(ValueError, match="fractions"):
        make_split(records, val_fraction=0.8, test_fraction=0.8)


def test_sast_is_two_hours_ahead_of_utc() -> None:
    noon = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    assert noon.astimezone(SAST).strftime("%d/%m/%Y %H:%M") == "29/12/2026 14:00"
