"""The discovered shim leaves the heartbeat (ticket 2438292fae7c) — teeth a hollow build could not pass.

Outline 5.6.3: ground_loop must never grow back a shim. DiscoveredShim (and the _FeedbackDevice
mailbox it starts) lived at cairn/devices/cairn/machines/ground_loop/discovered.py, importing
only cairn.tools.base, and two tools reached into the cairn device for it (RULE 1). It is a base
tool now, and every importer reaches it there.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "cb5990ef620d": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "2438292fae7c": {
        "1": "test_the_shim_stands_in_base_and_not_in_the_heartbeat",
        "2": "test_nothing_names_the_old_address",
        "3": "test_the_live_sieve_reads_no_reach_to_the_old_address",
        "4": "test_the_charters_publish_it_from_base",
    },
    # ticket bd4d02ba4292: both clauses ride the find_spec tooth.
    "bd4d02ba4292": {"1": "test_nothing_names_the_old_address",
                     "2": "test_nothing_names_the_old_address"},
}

# Teeth 1 and 4 read these as text; declared, so the seal stales when their bytes move.
SCANS = ["cairn/tools/base/discovered.py",
         "cairn/tools/base/intention+why.json"]

_OLD = "cairn.devices.cairn.machines." + "ground_loop.discovered"
_NEW_FILE = _REPO_ROOT / "cairn" / "tools" / "base" / "discovered.py"
_OLD_FILE = _REPO_ROOT / "cairn" / "devices" / "cairn" / "machines" / "ground_loop" / "discovered.py"
_BASE_CHARTER = _REPO_ROOT / "cairn" / "tools" / "base" / "intention+why.json"


def test_the_shim_stands_in_base_and_not_in_the_heartbeat():
    assert _NEW_FILE.is_file(), f"{_NEW_FILE.relative_to(_REPO_ROOT)} does not exist"
    tree = ast.parse(_NEW_FILE.read_text(encoding="utf-8"))
    classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    assert {"DiscoveredShim", "_FeedbackDevice"} <= classes, f"classes defined: {sorted(classes)}"
    assert not _OLD_FILE.exists(), f"{_OLD_FILE.relative_to(_REPO_ROOT)} still stands"


def test_nothing_names_the_old_address():
    """The old address names nothing: the import system cannot resolve it, and its file is gone.
    Ticket bd4d02ba4292 moved this off a grep of every .py in the repo; the live reach to the old
    module is tooth 3's (encapsulation_breaches), and the old file's absence is tooth 1's too."""
    import importlib.util
    spec = importlib.util.find_spec(_OLD)
    assert spec is None, f"{_OLD} still resolves to a module at {spec.origin}"
    assert not _OLD_FILE.exists(), f"{_OLD_FILE.relative_to(_REPO_ROOT)} still stands"


def test_the_live_sieve_reads_no_reach_to_the_old_address():
    from cairn.tools.inspect_wire.inspect_wire import ask
    encapsulation_breaches = (lambda *a, **k: ask('encapsulation_breaches', *a, **k))

    rows = [r for r in encapsulation_breaches(str(_REPO_ROOT)) if r.get("module") == _OLD]
    assert not rows, f"reaches into the heartbeat for the shim: {rows}"


def test_the_charters_publish_it_from_base():
    """Base's own charter publishes the shim. Its other half, that ground_loop's charter no longer
    lists it, left with ticket cb5990ef620d: it read another component's file (Q#223, RULE 1), and
    stands as ground_loop's own proof,
    cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop_publishes_no_shim.py."""
    base = json.loads(_BASE_CHARTER.read_text(encoding="utf-8")).get("public_interface", [])
    assert "cairn.tools.base.discovered" in base, "base's public_interface does not list discovered"


def test_it_declares_every_file_it_reads_as_text():
    """Ticket cb5990ef620d clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal (76a5e369f7b6). Read through the one shared
    reader, cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket cb5990ef620d clause 2: every file this proof declares it reads lies in its own component,
    cairn/tools/base/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/tools/base/")]
    assert outside == [], f"declared reads outside cairn/tools/base/: {outside}"


if __name__ == "__main__":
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
