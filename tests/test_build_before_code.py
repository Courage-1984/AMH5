"""Keeps the rule "Build before code" from CLAUDE.md.

Until the owner confirms the finished rig and approves coding, the package holds only what
draws the page and the circuits. Do not extend ALLOWED without that approval.
"""

from __future__ import annotations

from amh5.config import PROJECT_ROOT

#: ``drawings.py``, ``export_shapes.py`` and ``export_ar.py`` only draw, and ``shopping.py`` only lists. The owner approved each by
#: name on 31/12/2026.
ALLOWED = {
    "__init__.py",
    "config.py",
    "drawings.py",
    "geometry.py",
    "isolation.py",
    "schematics.py",
    "shopping.py",
}
SCRIPTS = ["export_ar.py", "export_shapes.py", "export_site_data.py"]


def test_no_capture_firmware_or_model_code_yet() -> None:
    package = PROJECT_ROOT / "src" / "amh5"
    assert {p.relative_to(package).as_posix() for p in package.rglob("*.py")} == ALLOWED
    assert sorted(p.name for p in (PROJECT_ROOT / "scripts").glob("*.py")) == SCRIPTS
    assert not (PROJECT_ROOT / "firmware").exists()
