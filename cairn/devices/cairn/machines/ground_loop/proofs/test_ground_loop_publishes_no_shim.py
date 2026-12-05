"""ground_loop's charter publishes no shim module (ticket fb024a6be35f) — teeth a hollow build could
not pass.

Outline 5.6.3: ground_loop never grows back a shim. Ticket 2438292fae7c moved DiscoveredShim to
cairn/tools/base/discovered.py, and its proof's tooth 4 read THIS machine's charter to hold that
the old addresses are gone from its public_interface. RULE 1 (outline 19.6): a ticket's proofs
measure only its own component, so that read moves here, to the component whose file it reads.

  1. ground_loop's own public_interface lists neither the old shim module
     (``ground_loop.discovered``) nor ``ground_loop.loop``;
  2. the same check reds an interface that does list them — so tooth 1 passes because the charter
     is clean, not because the check passes everything.

Run: bin/cairn test cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop_publishes_no_shim.py
"""

from __future__ import annotations

import json
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]

PROVES = {
    "fb024a6be35f": {
        "1": "test_the_charter_publishes_no_shim_module",
        "2": "test_the_check_reds_an_interface_that_publishes_one",
    },
}

# Tooth 1 reads this machine's charter as text; declared, so the seal stales when its bytes move.
SCANS = ["cairn/devices/cairn/machines/ground_loop/intention+why.json"]

_PKG = "cairn.devices.cairn.machines.ground_loop"
_STALE = (_PKG + ".discovered", _PKG + ".loop")


def _stale(interface: list) -> list:
    return [m for m in interface if m in _STALE]


def test_the_charter_publishes_no_shim_module():
    charter = json.loads((_HERE / "intention+why.json").read_text(encoding="utf-8"))
    interface = charter.get("public_interface", [])
    assert isinstance(interface, list) and interface, "ground_loop's public_interface is not a list"
    stale = _stale(interface)
    assert not stale, f"ground_loop's public_interface still lists {stale}"


def test_the_check_reds_an_interface_that_publishes_one():
    for name in _STALE:
        assert _stale([_PKG + ".heartbeat", name]) == [name], f"the check passed an interface listing {name}"


if __name__ == "__main__":
    import sys

    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except BaseException as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {str(exc)[:300]}")
    sys.exit(1 if failed else 0)
