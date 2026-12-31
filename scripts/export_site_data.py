"""Regenerate ``docs/data/*.json``, the SVG drawings, the tables and the shopping list from ``src/amh5/config.py``.

Run after changing any constant they show; a test fails if you forget::

    uv run python scripts/export_site_data.py
"""

from __future__ import annotations

from amh5.geometry import write_site_data
from amh5.schematics import write_schematics
from amh5.shopping import write_shopping

if __name__ == "__main__":
    for path in write_site_data() + write_schematics() + write_shopping():
        print(f"wrote {path}")
