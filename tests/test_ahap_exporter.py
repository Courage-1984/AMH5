"""Tests for the Apple Core Haptics (.ahap) exporter."""

from __future__ import annotations

import json

import numpy as np

from amh5.dsp.features import extract_targets
from amh5.exporters.ahap import (
    AHAP_VERSION,
    build_ahap,
    continuous_event,
    targets_to_ahap,
    transient_event,
    write_ahap,
)


def _is_param(p: dict, pid: str) -> bool:
    return p.get("ParameterID") == pid and 0.0 <= p.get("ParameterValue", -1) <= 1.0


def test_transient_event_structure_and_clamping() -> None:
    ev = transient_event(time=0.5, intensity=1.5, sharpness=-0.2)  # out of range
    assert ev["Event"]["EventType"] == "HapticTransient"
    assert ev["Event"]["Time"] == 0.5
    params = ev["Event"]["EventParameters"]
    intensity = next(p for p in params if p["ParameterID"] == "HapticIntensity")
    sharpness = next(p for p in params if p["ParameterID"] == "HapticSharpness")
    assert intensity["ParameterValue"] == 1.0  # clamped up
    assert sharpness["ParameterValue"] == 0.0  # clamped down


def test_continuous_event_has_duration() -> None:
    ev = continuous_event(time=0.0, duration=2.0, intensity=0.8, sharpness=0.5)
    assert ev["Event"]["EventType"] == "HapticContinuous"
    assert ev["Event"]["EventDuration"] == 2.0


def test_build_ahap_top_level_shape() -> None:
    doc = build_ahap([transient_event(0.0, 1.0, 0.5)], project="AMH5-test")
    assert doc["Version"] == AHAP_VERSION == 1
    assert doc["Metadata"]["Project"] == "AMH5-test"
    assert isinstance(doc["Pattern"], list)
    assert len(doc["Pattern"]) == 1


def test_targets_to_ahap_is_valid_and_serialisable() -> None:
    fs = 48_000.0
    n = int(fs * 0.5)
    t = np.arange(n) / fs
    sig = np.zeros(n)
    mask = (t >= 0.1) & (t < 0.3)
    sig[mask] = np.sin(2 * np.pi * 150.0 * t[mask])

    targets = extract_targets(sig, fs)
    doc = targets_to_ahap(
        targets.intensity,
        fs,
        sharpness_times=targets.sharpness_times,
        sharpness=targets.sharpness,
        onset_indices=targets.onset_indices,
    )

    # Round-trips through JSON cleanly.
    restored = json.loads(json.dumps(doc))
    assert restored["Version"] == 1
    assert isinstance(restored["Pattern"], list) and restored["Pattern"]

    event_types = set()
    for entry in restored["Pattern"]:
        if "Event" in entry:
            ev = entry["Event"]
            event_types.add(ev["EventType"])
            assert ev["Time"] >= 0.0
            for p in ev["EventParameters"]:
                assert _is_param(p, p["ParameterID"])
        elif "ParameterCurve" in entry:
            pc = entry["ParameterCurve"]
            assert pc["ParameterID"] in ("HapticIntensityControl", "HapticSharpnessControl")
            for cp in pc["ParameterCurveControlPoints"]:
                assert cp["Time"] >= 0.0
                assert 0.0 <= cp["ParameterValue"] <= 1.0
        else:  # pragma: no cover - defensive
            raise AssertionError(f"unexpected pattern entry: {entry.keys()}")

    # A continuous base event and at least one transient onset should be present.
    assert "HapticContinuous" in event_types
    assert "HapticTransient" in event_types


def test_write_ahap_adds_suffix(tmp_path) -> None:
    doc = build_ahap([transient_event(0.0, 1.0, 0.5)])
    out = write_ahap(doc, tmp_path / "pattern")
    assert out.suffix == ".ahap"
    assert out.exists()
    reloaded = json.loads(out.read_text(encoding="utf-8"))
    assert reloaded["Version"] == 1
