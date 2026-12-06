"""the harbor's clearance proof reaches trouble through its store tool (ticket 53a2027c00f9) — teeth a hollow build could not pass.

RULE 1 (outline 17.13.1): a device is reached through the bus or a tool it publishes. These lines
imported the trouble device's own module; trouble publishes what they need as cairn.devices.trouble.tools.store.store
(its charter cairn/devices/trouble/tools/store/intention+why.json declares published_by_device).
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket 87a85fb20440; the reader is cairn/tools/proof_reads).
SCANS = ["cairn/devices/codemother/machines/clearance/proofs/test_clearance.py"]

PROVES = {
    "87a85fb20440": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "53a2027c00f9": {
        "1": "test_the_named_lines_reach_only_the_tool",
        "2": "test_the_live_sieve_reads_no_row_at_the_named_lines",
    },
    "b90b7aba3ad8": {
        "1": "test_the_named_lines_reach_only_the_tool",
    },
}

_DEVICE = "cairn.devices.trouble"
_TOOL = "cairn.devices.trouble.tools.store.store"
# The sites are READ from the file, never pinned (ticket b90b7aba3ad8): a line-number list was
# repointed by hand three times (2088 -> 2106 -> 2114 -> 2059/2080) and reddened a fourth time by
# an edit that moved the imports to 2082/2103 without touching them. The claim is the same — the
# lines of test_clearance.py that import the trouble device reach only its published tool — and
# the sites are every import of the device found there, at least one.
_FILE = "cairn/devices/codemother/machines/clearance/proofs/test_clearance.py"


def _sites() -> list[tuple[str, int, str]]:
    """Every (file, line, module) in _FILE that imports from the trouble device."""
    p = _REPO_ROOT / _FILE
    tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mods = [node.module]
        elif isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        else:
            continue
        out += [(_FILE, node.lineno, m) for m in mods if m == _DEVICE or m.startswith(_DEVICE + ".")]
    return out


def test_the_named_lines_reach_only_the_tool():
    sites = _sites()
    assert sites, f"no import of {_DEVICE} found in {_FILE} — vacuous"
    bad = [f"{rel}:{line} {m}" for rel, line, m in sites if m != _TOOL]
    assert not bad, f"device code reached: {bad}"


def test_the_live_sieve_reads_no_row_at_the_named_lines():
    from cairn.devices.codemother.machines.build_inspector.inspector import encapsulation_breaches
    want = {(rel, line) for rel, line, _m in _sites()}
    assert want, "no site to read — vacuous"
    rows = [r for r in encapsulation_breaches(str(_REPO_ROOT)) if (r.get("file"), r.get("line")) in want]
    assert not rows, f"the RULE 1 sieve reads {rows}"


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 87a85fb20440 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket 87a85fb20440 clause 2: every file this proof declares it reads lies in its own component,
    cairn/devices/codemother/machines/clearance/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/devices/codemother/machines/clearance/")]
    assert outside == [], f"declared reads outside cairn/devices/codemother/machines/clearance/: {outside}"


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
