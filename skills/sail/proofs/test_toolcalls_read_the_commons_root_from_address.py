#!/usr/bin/env python3
"""Proof that sail's tool-call scorer reads the commons root from the address door, never from a
spelled home path (ticket 975f08682c96).

Measured 2026-12-04 at 405cfeb60: build_inspector's no_source_spells_the_home_commons (ef43e8dd0657)
reds skills/sail/toolcalls.py:103-104, where ``_roots`` spells ~/dev/src/CairnCommons; the door is
``cairn.tools.base.address.ROOTS["commons"]``.

  (1) with address.ROOTS["commons"] pointed at a fixture root, a path under it reads back in the
      ticket's spelling, CairnCommons/<rest>; a scorer that spells the home path reads None.

The fixture root is a string only: nothing on disk is created or read.

    PYTHONPATH=. python3 skills/sail/proofs/test_toolcalls_read_the_commons_root_from_address.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"975f08682c96": {"1": "test_a_path_under_the_door_commons_reads_in_the_ticket_spelling"}}

FIXTURE = "/fixture-commons-975f08682c96"


def test_a_path_under_the_door_commons_reads_in_the_ticket_spelling() -> None:
    from cairn.tools.base import address
    from skills.sail import toolcalls

    was = address.ROOTS["commons"]
    address.ROOTS["commons"] = Path(FIXTURE)
    try:
        got = toolcalls.relative(FIXTURE + "/tickets/x.json")
    finally:
        address.ROOTS["commons"] = was
    assert got == "CairnCommons/tickets/x.json", (
        f"a path under the door's commons root read {got!r}, not 'CairnCommons/tickets/x.json': "
        "the scorer does not read the commons root from address.ROOTS")


def main() -> int:
    failed = 0
    for name in PROVES["975f08682c96"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as e:  # noqa: BLE001 - every failure is printed per tooth
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{len(PROVES['975f08682c96']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
