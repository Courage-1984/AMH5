"""Keeps the rule "Build before code" from CLAUDE.md.

Until the owner confirms the finished rig and approves coding, the package holds only what
draws the page and the circuits. Do not extend ALLOWED without that approval.
"""

from __future__ import annotations

from amh5.config import PROJECT_ROOT

ALLOWED = {"__init__.py", "config.py", "geometry.py", "isolation.py", "schematics.py"}


def test_no_capture_firmware_or_model_code_yet() -> None:
    package = PROJECT_ROOT / "src" / "amh5"
    assert {p.relative_to(package).as_posix() for p in package.rglob("*.py")} == ALLOWED
    assert [p.name for p in (PROJECT_ROOT / "scripts").glob("*.py")] == ["export_site_data.py"]
    assert not (PROJECT_ROOT / "firmware").exists()
