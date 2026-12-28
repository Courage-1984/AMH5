"""Quick local environment & hardware-port check for AMH5.

Reports: Python version, core/optional dependency availability, CUDA status (if
``torch`` is installed), the verified pin map, and any likely ESP32-S3 USB-CDC
serial ports. Safe to run with only the core dependencies installed.

Usage::

    uv run python scripts/verify_env.py
    # or, after `uv sync`:  uv run amh5-verify
"""

from __future__ import annotations

import importlib.util
import platform
import sys


def _has(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def _check(label: str, ok: bool, detail: str = "") -> None:
    mark = "OK " if ok else "-- "
    line = f"[{mark}] {label}"
    if detail:
        line += f"  ({detail})"
    print(line)


def main() -> int:
    print("=" * 60)
    print("Project AMH5 — environment verification")
    print("=" * 60)

    print(f"\nPython : {platform.python_version()}  ({sys.executable})")
    print(f"System : {platform.system()} {platform.release()}")

    print("\nCore dependencies:")
    _check("numpy", _has("numpy"))
    _check("scipy", _has("scipy"))

    print("\nOptional extras:")
    _check("pyserial  [capture]", _has("serial"))
    _check("sounddevice [capture]", _has("sounddevice"))
    _check("soundfile  [capture]", _has("soundfile"))
    _check("torch      [ml]", _has("torch"))

    # CUDA status (the local RTX 4080) if torch is present.
    if _has("torch"):
        try:
            import torch

            cuda = torch.cuda.is_available()
            name = torch.cuda.get_device_name(0) if cuda else "n/a"
            _check("CUDA available", cuda, name)
        except Exception as exc:  # pragma: no cover - depends on local GPU/drivers
            _check("CUDA available", False, f"torch error: {exc}")

    # AMH5 package + pin map.
    print("\nAMH5 package:")
    if _has("amh5"):
        from amh5 import __version__
        from amh5.config import DEFAULT_MEMS, ESP32_PINS

        _check("amh5 importable", True, f"v{__version__}")
        print(
            f"       SPI2 pins  CS={ESP32_PINS.cs} MOSI={ESP32_PINS.mosi} "
            f"SCK={ESP32_PINS.sck} MISO={ESP32_PINS.miso} @ {ESP32_PINS.logic_voltage} V"
        )
        print(f"       Default MEMS: {DEFAULT_MEMS.model.value} @ {DEFAULT_MEMS.odr_hz:.0f} Hz")
    else:
        _check("amh5 importable", False, "run `uv sync` first")

    # Serial ports (ESP32-S3 native USB-CDC).
    print("\nSerial ports:")
    if _has("serial"):
        try:
            from serial.tools import list_ports

            ports = list(list_ports.comports())
            if not ports:
                print("       (none detected)")
            for p in ports:
                esp = any(
                    k in (p.description or "").lower() for k in ("esp32", "usb", "cdc", "jtag")
                )
                tag = "  <- likely ESP32-S3" if esp else ""
                print(f"       {p.device:10s} {p.description}{tag}")
        except Exception as exc:  # pragma: no cover
            print(f"       error listing ports: {exc}")
    else:
        print("       pyserial not installed (install the [capture] extra)")

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
