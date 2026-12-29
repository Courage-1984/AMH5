"""Regenerate ``docs/data/*.json`` from ``src/amh5/config.py``.

Run after changing any constant the visualiser shows; a test fails if you forget::

    uv run python scripts/export_site_data.py
"""

from __future__ import annotations

from amh5.geometry import write_site_data

if __name__ == "__main__":
    for path in write_site_data():
        print(f"wrote {path}")
