"""The restart skill's proof reaches no device (ticket e9c29538b7fb) — a tooth a hollow build could not pass.

RULE 1: nothing outside a device reaches into its code, skills included. This proof holds that no
skills/restart file imports a device (an ``import_module`` string included).

Its two teeth on the probe's armed measure (e9c29538b7fb clauses 2 and 3) left with ticket
bfbac037938b: they read cc's probe berth, another component's file (Q#223). That measure is cc's own
proof, cairn/devices/cc/proofs/test_the_restart_probe_is_armed.py (d43799d274d0), and the two clauses
stand on its seal through the retire door's re-point (CairnCommons retire record for bfbac037938b).
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[1]
_ROOT = _SKILL.parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

PROVES = {
    "bfbac037938b": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "e9c29538b7fb": {
        "1": "test_no_restart_file_reaches_a_device",
    },
}

# What this proof reads as text, declared so its seal stales when those bytes move (d6b28bb73a08).
# It parses skills/restart's own *.py, found by walking (this proof excepted), and no other file.
SCANS = ["skills/restart/proofs/test_restart_selector.py", "skills/restart/selector.py"]


def _reaches() -> list[str]:
    out = []
    for path in sorted(_SKILL.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.Call):
                fn = node.func
                fname = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
                first = node.args[0] if node.args else None
                if fname == "import_module" and isinstance(first, ast.Constant) and isinstance(first.value, str):
                    names = [first.value]
                else:
                    continue
            else:
                continue
            for name in names:
                if name.startswith("cairn.devices."):
                    out.append(f"{path.relative_to(_ROOT)}:{node.lineno} reaches {name}")
    return out


def test_no_restart_file_reaches_a_device():
    reaches = _reaches()
    assert not reaches, "skills/restart reaches into a device: " + "; ".join(reaches)


def test_it_declares_every_file_it_reads_as_text():
    """Ticket bfbac037938b clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal (76a5e369f7b6). Read through the one shared
    reader, cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket bfbac037938b clause 2: every file this proof declares it reads lies in its own component,
    skills/restart/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("skills/restart/")]
    assert outside == [], f"declared reads outside skills/restart/: {outside}"


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {exc}")
    sys.exit(1 if failed else 0)
