"""Project AMH5 — smartphone haptics capture and generative synthesis.

Two phases:

* **Phase 1** — ground-truth capture and dataset pipeline (``amh5.capture``,
  ``amh5.dsp``, ``amh5.dataset``).
* **Phase 2** — generative haptic synthesis (``amh5.training``, ``amh5.engine``,
  ``amh5.exporters``).

The verified hardware and physics constants live in :mod:`amh5.config`; the
per-take metadata schema in :mod:`amh5.schema`.
"""

from __future__ import annotations

__version__ = "0.1.0"

from . import config, schema  # noqa: E402  (re-export for convenience)

__all__ = ["__version__", "config", "schema"]
