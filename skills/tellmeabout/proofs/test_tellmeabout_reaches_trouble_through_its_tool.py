"""tellmeabout reaches trouble through its store tool (ticket def08e6af7cb) — teeth a hollow build could not pass.

RULE 1 (outline 17.13.1): a device is reached through the bus or a tool it publishes. tellmeabout
imported cairn.devices.trouble.trouble for store_root; trouble publishes that read as
cairn.devices.trouble.tools.store.store (its charter declares published_by_device).
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# What this proof reads as text, declared so its seal stales when those bytes move
# (ticket 62aa183d602c; the reader is cairn/tools/proof_reads).
SCANS = ["skills/tellmeabout/__init__.py",
         "skills/tellmeabout/proofs/test_tellmeabout.py",
         "skills/tellmeabout/tellmeabout.py"]

PROVES = {
    "62aa183d602c": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "def08e6af7cb": {
        "1": "test_no_file_reaches_trouble_but_its_tool",
        "2": "test_the_live_sieve_reads_no_row_under_tellmeabout",
        "3": "test_the_store_named_is_the_tools_store",
    },
}

_SKILL = _REPO_ROOT / "skills" / "tellmeabout"
_TOOL = "cairn.devices.trouble.tools.store.store"
_PUBLISHED = {_TOOL}


def test_no_file_reaches_trouble_but_its_tool():
    reach = []
    for p in sorted(_SKILL.rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            names = ([node.module] if isinstance(node, ast.ImportFrom) and node.module
                     else [a.name for a in node.names] if isinstance(node, ast.Import) else [])
            reach += [f"{p.relative_to(_REPO_ROOT)}:{node.lineno} {n}" for n in names
                      if n.startswith("cairn.devices") and n not in _PUBLISHED]
    assert not reach, f"tellmeabout reaches device code: {reach}"


def test_the_live_sieve_reads_no_row_under_tellmeabout():
    from cairn.tools.inspect_wire.inspect_wire import ask
    encapsulation_breaches = (lambda *a, **k: ask('encapsulation_breaches', *a, **k))
    rows = [r for r in encapsulation_breaches(str(_REPO_ROOT))
            if str(r.get("file", "")).startswith("skills/tellmeabout/")]
    assert not rows, f"the RULE 1 sieve reads {rows}"


def test_the_store_named_is_the_tools_store():
    from cairn.devices.trouble.tools.store.store import store_root
    spec = importlib.util.spec_from_file_location("tellmeabout_under_proof", _SKILL / "tellmeabout.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._trouble_store() == store_root(), (mod._trouble_store(), store_root())


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 62aa183d602c clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket 62aa183d602c clause 2: every file this proof declares it reads lies in its own component,
    skills/tellmeabout/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("skills/tellmeabout/")]
    assert outside == [], f"declared reads outside skills/tellmeabout/: {outside}"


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
