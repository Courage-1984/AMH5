"""The files that put a build on a real desk. Needs the ``ar`` extra; without it these are skipped."""

from __future__ import annotations

import json

import pytest

from amh5.config import BUILDS, CRADLE, PROJECT_ROOT

FOLDER = PROJECT_ROOT / "docs" / "ar"


def test_every_build_has_its_files() -> None:
    index = json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))
    assert set(index) == {b.value for b in BUILDS}
    for name in index:
        for end in ("usdz", "jpg", "svg"):
            assert (FOLDER / f"{name}.{end}").stat().st_size > 1000, f"{name}.{end}"


@pytest.mark.parametrize("build", [b.value for b in BUILDS])
def test_the_file_is_sound_and_at_true_size(build: str) -> None:
    pytest.importorskip("pxr", reason="needs the 'ar' extra")
    from pxr import Usd, UsdGeom, UsdValidation

    stage = Usd.Stage.Open(str(FOLDER / f"{build}.usdz"))
    context = UsdValidation.ValidationContext(
        UsdValidation.ValidationRegistry().GetOrLoadAllValidators()
    )
    assert [e.GetMessage() for e in context.Validate(stage)] == []
    unit = UsdGeom.GetStageMetersPerUnit(stage) * 1000
    cache = UsdGeom.BBoxCache(0, [UsdGeom.Tokens.default_])
    size = lambda path: [v * unit for v in cache.ComputeWorldBound(stage.GetPrimAtPath(path)).ComputeAlignedRange().GetSize()]  # noqa: E731  # fmt: skip
    long, wide = CRADLE.button_pod_mm
    pod = size("/Rig/button_pod")
    assert (pod[0], pod[2]) == pytest.approx((wide, long), abs=0.6)  # its name stands out a little
    floor = cache.ComputeWorldBound(stage.GetDefaultPrim()).ComputeAlignedRange().GetMin()[1]
    assert floor * unit == pytest.approx(0, abs=0.1)  # it stands on the table
    count = sum(len(UsdGeom.Mesh(p).GetFaceVertexCountsAttr().Get()) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh))  # fmt: skip
    assert count <= 100_000


def test_the_codes_lead_to_the_small_page() -> None:
    segno = pytest.importorskip("segno", reason="needs the 'ar' extra")
    assert (FOLDER / "index.html").exists()
    for build in BUILDS:
        address = f"https://courage-1984.github.io/AMH5/ar/?build={build.value}"
        code = segno.make(address, error="m").svg_inline(border=2, dark="#11111b", light="#ffffff", svgclass=None, lineclass=None, omitsize=True)  # fmt: skip
        drawn = (FOLDER / f"{build.value}.svg").read_text(encoding="utf-8")
        assert code[code.index("viewBox") :].strip() == drawn[drawn.index("viewBox") :].strip()
