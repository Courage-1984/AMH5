"""Small command-line helpers for AMH5."""

from __future__ import annotations

import sys


def verify_env_entrypoint() -> int:
    """Console-script entrypoint (``amh5-verify``) delegating to the verifier."""
    # Imported lazily so the CLI module stays cheap to import.
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "verify_env.py"
    if not script.exists():
        print(f"verify_env.py not found at {script}", file=sys.stderr)
        return 1
    import runpy

    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(verify_env_entrypoint())
