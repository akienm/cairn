"""Proof for ticket bc36d116e720: a forwarding order into a file that survives a retirement is
not a caller (outline 9.4.14.1).

retire counts a ticket's forwarding order whose ``to`` is a target as a caller, because the census
proofs read that order as a live pointer and it breaks when the target goes. A within-file
deletion (``retire --restored``) leaves the target file standing, so the pointer still resolves.
Measured 2026-12-03: 27f5ad6f62dc's ``retire --restored 668ca4704 ... cairn/tools/import_sieve/sieve.py``
read RESTORED, its only caller ``tickets/6bcfb70c6f57-... forwards cairn/import_sieve/sieve.py``, a
rename forward into the sieve.py the build only cut a rule kind out of.

One tooth, driving ``main`` over a scratch git repo with the runner and the commons writer
injected (a fixture proof is a python file run with python3; exit 0 is green):

  - a forward into a file the build cut a branch out of (still at HEAD) is no caller: RETIRED,
    exit 0, the record's callers empty;
  - a forward into a file the build deleted whole is still a caller: RESTORED, exit 1, the record
    naming the forwarding ticket.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(REPO))


class _CallTime:
    """A module under proof, bound at CALL time: the hollow reading takes it away."""

    def __init__(self, mod):
        self._mod = mod

    def __getattr__(self, name):
        import importlib
        return getattr(importlib.import_module(self._mod), name)


R = _CallTime("cairn.devices.codemother.machines.retire.retire")

PROVES = {
    "bc36d116e720": {
        "1": "test_a_forward_into_a_surviving_file_is_not_a_caller",
    },
}

GREEN = "import sys\nsys.exit(0)\n"
TID = "aaaaaaaaaaaa"
FWD = "bbbbbbbbbbbb"
_GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
            "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}


def _runner(repo, proofs):
    out = {}
    for p in proofs:
        r = subprocess.run([sys.executable, p], cwd=repo, capture_output=True, timeout=60)
        out[p] = "green" if r.returncode == 0 else "red"
    return out


def _put(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          env=_GIT_ENV, check=True).stdout.strip()


def _commit(root: Path, msg: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", msg)
    return _git(root, "rev-parse", "HEAD")


class _Writes(list):
    def __call__(self, writes, why):
        self.extend((str(p), v, c) for p, v, c in writes)


def _record(writes, commons: Path) -> dict:
    d = str(commons / "measurements" / "retire") + os.sep
    recs = [json.loads(c) for p, v, c in writes if p.startswith(d) and v == "measurement"]
    assert len(recs) == 1, writes
    return recs[0]


def _world(td: str, target: str, *, whole: bool) -> tuple[Path, Path, str]:
    """A repo whose build cuts a branch out of ``target`` (or deletes it whole), and a ticket in
    the commons whose forwarding order sends an old address TO ``target``."""
    root, commons = Path(td) / "cairn", Path(td) / "CairnCommons"
    root.mkdir()
    _git(root, "init", "-q")
    _put(root, target, "def check(kind):\n    if kind == 'device_isolation':\n"
                       "        return 1\n    return 0\n")
    _put(root, "cairn/tools/n/proofs/test_names_it.py", f"# cites {target}\n" + GREEN)
    anchor = _commit(root, "before")
    if whole:
        (root / target).unlink()
    else:
        _put(root, target, "def check(kind):\n    return 0\n")
    _commit(root, "the build: deletions only")
    _put(commons, f"tickets/{FWD}-a-rename.json", json.dumps({
        "id": FWD, "forwarding": {"cairn/old/sieve.py": {"to": target, "why": "a rename"}}}))
    return root, commons, anchor


def test_a_forward_into_a_surviving_file_is_not_a_caller():
    target = "cairn/tools/s/sieve.py"
    # within-file: the target survives at HEAD, so the forward still resolves -> no caller
    with tempfile.TemporaryDirectory() as td:
        root, commons, anchor = _world(td, target, whole=False)
        w = _Writes()
        rc = R.main(["--restored", anchor, "--ticket", TID, target, "--needle", "device_isolation"],
                    repo=root, commons=commons, runner=_runner, writer=w)
        body = _record(w, commons)
        assert body["callers"] == [], f"a forward into a surviving file was named a caller: {body['callers']}"
        assert rc == 0, (rc, body)
    # whole-file: the target is gone at HEAD, so the forward points at nothing -> a caller
    with tempfile.TemporaryDirectory() as td:
        root, commons, anchor = _world(td, target, whole=True)
        w = _Writes()
        rc = R.main(["--restored", anchor, "--ticket", TID, target],
                    repo=root, commons=commons, runner=_runner, writer=w)
        body = _record(w, commons)
        assert rc == 1, (rc, body)
        assert any(FWD in c and "cairn/old/sieve.py" in c for c in body["callers"]), body["callers"]


def main() -> int:
    name = PROVES["bc36d116e720"]["1"]
    try:
        globals()[name]()
    except Exception as e:                       # noqa: BLE001 — the reason is the record
        print(f"  FAIL  {name}: {type(e).__name__}: {str(e)[:400]}")
        return 1
    print(f"  PASS  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
