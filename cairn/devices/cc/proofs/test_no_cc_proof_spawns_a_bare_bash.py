"""Proof for ticket f2a3b90c2931 — no cc proof spawns the bare word bash.

Measured 2026-11-12 on akiendell: a bare ``["bash", ...]`` argv resolves through CreateProcess to the WSL
launcher (C:\\Windows\\System32\\bash.exe). Each cc proof names the host's bash (shutil.which on nt).

    python3 cairn/devices/cc/proofs/test_no_cc_proof_spawns_a_bare_bash.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

PROVES = {"f2a3b90c2931": {
    "1": "test_no_cc_proof_builds_a_bare_bash_argv",
    "2": "test_the_edited_proofs_name_the_hosts_bash",
}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cc/proofs/test_*.py"]

EDITED = ('test_tmux_mode.py',)


def _trees():
    for p in sorted(HERE.glob("test_*.py")):
        if p.name == Path(__file__).name:
            continue
        yield p, ast.parse(p.read_text(encoding="utf-8"))


def test_no_cc_proof_builds_a_bare_bash_argv():
    bad = [f"{p.name}:{n.lineno}" for p, t in _trees() for n in ast.walk(t)
           if isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.List) and n.args[0].elts
           and isinstance(n.args[0].elts[0], ast.Constant) and n.args[0].elts[0].value == "bash"]
    assert bad == [], f"bare 'bash' argv list(s): {bad}"
    print("no cc proof builds a bare bash argv")


def _spawns_a_bash(tree) -> bool:
    """An argv list whose head is the word bash or a name holding it (``_BASH``)."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.List) and n.args[0].elts:
            h = n.args[0].elts[0]
            if (isinstance(h, ast.Constant) and h.value == "bash") or (isinstance(h, ast.Name) and "BASH" in h.id):
                return True
    return False


def test_the_edited_proofs_name_the_hosts_bash():
    """An edited proof that still spawns a bash names the host's bash. One that spawns none
    passes: test_tmux_mode.py runs superclaude.py under sys.executable since ticket
    e179281f6eff retired the bash launcher, so it has no bash to name."""
    missing = []
    for n in EDITED:
        text = (HERE / n).read_text(encoding="utf-8")
        if _spawns_a_bash(ast.parse(text)) and "_BASH" not in text:
            missing.append(n)
    assert missing == [], f"proofs that spawn a bash without a _BASH head: {missing}"
    print("the edited proofs name the host's bash")


def main() -> int:
    bad = 0
    for t in (test_no_cc_proof_builds_a_bare_bash_argv, test_the_edited_proofs_name_the_hosts_bash):
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {t.__name__}\n        {type(exc).__name__}: {str(exc)[:300]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
