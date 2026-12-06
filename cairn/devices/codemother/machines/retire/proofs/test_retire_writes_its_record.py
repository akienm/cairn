"""Proof for ticket 7d2c7178ee9f, clauses 1, 2 and 6: `cairn codemother retire` keeps what it
measured as a record (outline 9.4.2.3.2.3; 1.3.7.1.1.1).

A deletion-only build has no reversion tooth to earn, so the hollow judges it on what retire
measured in the act, and that needs the report kept. Each tooth drives ``main`` over a scratch git
repo with the runner and the commons writer injected (a fixture proof is a python file run with
python3 in the repo or worktree; exit 0 is green). The writer records ``(path, verb, content)``
exactly as ``commons_client.write_all`` would receive them, and the default writer IS that door.

  1. `retire <path> --ticket <id>` writes ONE record, ``measurements/retire/<id>-<stamp>.json``,
     verb measurement, carrying ticket, targets, needles, anchor, head, each proof's verdict
     before and after, and callers; without --ticket nothing is written.
  2. `retire --restored <anchor> --ticket <id> <path> [--needle <word>]` judges a deletion
     already committed: a whole-file deletion whose namer stays green records no caller, and a
     within-file deletion whose --needle proof was green with the anchor's bytes and red at HEAD
     records that proof as a caller. The repo itself is never touched and no worktree is left.
  3. `retire --tooth <proof>::<tooth> --to <neighbour> --ticket <id>` writes the record with one
     repoint per citing (ticket, clause), and in the same write one measured row on each citing
     ticket naming the record and the neighbour's validation; a citing clause left with no
     neighbour is refused with nothing written, and the tooth's proof is never deleted.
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
    "7d2c7178ee9f": {
        "1": "test_a_ticketed_retire_writes_its_record_through_the_commons_door",
        "2": "test_restored_judges_a_deletion_already_made",
        "6": "test_tooth_repoints_every_citing_clause_in_one_write",
    },
    "6f63e10ee261": {
        "1": "test_the_citing_ticket_and_the_record_land_in_the_canonical_form",
    },
}

GREEN = "import sys\nsys.exit(0)\n"
TID = "aaaaaaaaaaaa"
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


def _world(td: str) -> tuple[Path, Path]:
    root, commons = Path(td) / "cairn", Path(td) / "CairnCommons"
    root.mkdir()
    (commons / "tickets").mkdir(parents=True)
    _git(root, "init", "-q")
    return root, commons


class _Writes(list):
    def __call__(self, writes, why):
        self.extend((str(p), v, c) for p, v, c in writes)


def _records(writes, commons: Path) -> list[tuple[str, dict]]:
    d = str(commons / "measurements" / "retire") + os.sep
    return [(p, json.loads(c)) for p, v, c in writes if p.startswith(d) and v == "measurement"]


def test_a_ticketed_retire_writes_its_record_through_the_commons_door():
    from cairn.devices.codemother.tools.commons_client import client
    assert R._default_writer() is client.write_all, "the record must ride commons_client"
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        tgt = "cairn/tools/a/a.py"
        _put(root, tgt, "X = 1\n")
        _put(root, "cairn/tools/b/proofs/test_b.py", f"# once cited {tgt}\n" + GREEN)
        head = _commit(root, "fixture")
        w = _Writes()
        rc = R.main([tgt, "--ticket", TID], repo=root, commons=commons, runner=_runner, writer=w)
        assert rc == 0 and not (root / tgt).exists(), rc
        recs = _records(w, commons)
        assert len(recs) == 1 and len(w) == 1, w
        path, body = recs[0]
        assert Path(path).name.startswith(f"{TID}-") and path.endswith(".json"), path
        for key in ("ticket", "targets", "needles", "anchor", "head", "before", "after", "callers"):
            assert key in body, (key, sorted(body))
        assert body["ticket"] == TID and body["targets"] == [tgt], body
        assert body["head"] == head and body["anchor"] == head, body
        assert body["before"] == {"cairn/tools/b/proofs/test_b.py": "green"}, body["before"]
        assert body["after"] == {"cairn/tools/b/proofs/test_b.py": "green"}, body["after"]
        assert body["callers"] == [] and "cairn.tools.a.a" in body["needles"], body
    with tempfile.TemporaryDirectory() as td:          # no --ticket: nothing written, as today
        root, commons = _world(td)
        tgt = "cairn/tools/a/a.py"
        _put(root, tgt, "X = 1\n")
        _commit(root, "fixture")
        w = _Writes()
        rc = R.main([tgt], repo=root, commons=commons, runner=_runner, writer=w)
        assert rc == 0 and w == [], (rc, w)


def test_restored_judges_a_deletion_already_made():
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        gone = "cairn/tools/g/gone.py"
        sieve = "cairn/tools/s/sieve.py"
        _put(root, gone, "G = 1\n")
        _put(root, sieve, "def check(kind):\n    if kind == 'device_isolation':\n"
                          "        return 1\n    return 0\n")
        _put(root, "cairn/tools/n/proofs/test_names_gone.py", f"# cites {gone}\n" + GREEN)
        _put(root, "cairn/tools/k/proofs/test_kind.py",
             f"import sys\nsys.exit(0 if 'device_isolation' in open('{sieve}').read() else 1)\n")
        anchor = _commit(root, "before")
        (root / gone).unlink()
        _put(root, sieve, "def check(kind):\n    return 0\n")
        head = _commit(root, "the build: deletions only")
        status = _git(root, "status", "--porcelain")
        wts = _git(root, "worktree", "list")
        # a whole-file deletion its namer does not depend on: no caller
        w = _Writes()
        rc = R.main(["--restored", anchor, "--ticket", TID, gone], repo=root, commons=commons,
                    runner=_runner, writer=w)
        recs = _records(w, commons)
        assert rc == 0 and len(recs) == 1, (rc, w)
        body = recs[0][1]
        assert body["mode"] == "restored" and body["anchor"] == anchor and body["head"] == head, body
        assert body["targets"] == [gone] and body["callers"] == [], body
        assert body["before"] == {"cairn/tools/n/proofs/test_names_gone.py": "green"}, body
        assert body["after"] == {"cairn/tools/n/proofs/test_names_gone.py": "green"}, body
        # a within-file deletion a --needle proof needed: green restored, red at HEAD -> caller
        w = _Writes()
        rc = R.main(["--restored", anchor, "--ticket", TID, sieve, "--needle", "device_isolation"],
                    repo=root, commons=commons, runner=_runner, writer=w)
        body = _records(w, commons)[0][1]
        assert rc == 1, (rc, body)
        assert body["callers"] == ["cairn/tools/k/proofs/test_kind.py"], body
        assert body["before"]["cairn/tools/k/proofs/test_kind.py"] == "green", body
        assert body["after"]["cairn/tools/k/proofs/test_kind.py"] == "red", body
        assert "device_isolation" in body["needles"], body
        assert _git(root, "status", "--porcelain") == status, "the repo was touched"
        assert _git(root, "worktree", "list") == wts, "a scratch worktree was left registered"
        assert not (root / gone).exists() and "device_isolation" not in (root / sieve).read_text()


def test_tooth_repoints_every_citing_clause_in_one_write():
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        old, near = "cairn/tools/o/proofs/test_old.py", "cairn/tools/o/proofs/test_near.py"
        _put(root, old, 'PROVES = {"bbbbbbbbbbbb": {"1": "test_x"}, '
                        '"cccccccccccc": {"2": "test_x", "3": "test_y"}}\n')
        _put(root, near, GREEN)
        _commit(root, "fixture")
        for t in ("bbbbbbbbbbbb", "cccccccccccc"):
            _put(commons, f"tickets/{t}-x.json", json.dumps({"id": t, "measured": []}))
        # a citing clause no --to covers: refused, nothing written
        w = _Writes()
        rc = R.main(["--tooth", f"{old}::test_x", "--to", f"bbbbbbbbbbbb={near}",
                     "--ticket", TID], repo=root, commons=commons, writer=w)
        assert rc == 1 and w == [], (rc, w)
        # every citing clause handed to the neighbour: one write carries the record and the rows
        w = _Writes()
        rc = R.main(["--tooth", f"{old}::test_x", "--to", near, "--ticket", TID],
                    repo=root, commons=commons, writer=w)
        assert rc == 0, (rc, w)
        recs = _records(w, commons)
        assert len(recs) == 1, w
        rel = Path(recs[0][0]).relative_to(commons).as_posix()
        reps = sorted((r["ticket"], r["clause"], r["tooth"], tuple(r["neighbours"]))
                      for r in recs[0][1]["repoints"])
        assert reps == [("bbbbbbbbbbbb", "1", f"{old}::test_x", (near,)),
                        ("cccccccccccc", "2", f"{old}::test_x", (near,))], reps
        casts = {Path(p).name: json.loads(c) for p, v, c in w if v == "cast"}
        assert sorted(casts) == ["bbbbbbbbbbbb-x.json", "cccccccccccc-x.json"], sorted(casts)
        for doc in casts.values():
            assert len(doc["measured"]) == 1, doc
            row = doc["measured"][0]
            assert rel in row["how"] and "validations/test_near.json" in row["how"], row
        assert (root / old).exists(), "retire --tooth deletes nothing; the build does"


def test_the_citing_ticket_and_the_record_land_in_the_canonical_form():
    """Ticket 6f63e10ee261: every body retire --tooth hands the commons door is the canonical JSON form
    the artifact door admits (f9ba6c89844d): json.dumps(doc, indent=2) plus a newline. Measured
    2026-12-06: an indent=1 citing ticket was refused by codemother's commons machine, so the
    retire bfbac037938b needed could not land."""
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        old, near = "cairn/tools/o/proofs/test_old.py", "cairn/tools/o/proofs/test_near.py"
        _put(root, old, 'PROVES = {"bbbbbbbbbbbb": {"1": "test_x"}}\n')
        _put(root, near, GREEN)
        _commit(root, "fixture")
        _put(commons, "tickets/bbbbbbbbbbbb-x.json", json.dumps({"id": "bbbbbbbbbbbb", "measured": []}))
        w = _Writes()
        rc = R.main(["--tooth", f"{old}::test_x", "--to", near, "--ticket", TID],
                    repo=root, commons=commons, writer=w)
        assert rc == 0, (rc, w)
        assert sorted(v for _, v, _ in w) == ["cast", "measurement"], w
        for p, v, c in w:
            canon = json.dumps(json.loads(c), indent=2, ensure_ascii=False) + "\n"
            assert c == canon, f"{v} {Path(p).name} is not canonical: {c[:60]!r}"


def main() -> int:
    teeth = [fn for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    assert len(teeth) == 4, len(teeth)
    failed = []
    for tooth in teeth:
        try:
            tooth()
        except Exception as e:                       # noqa: BLE001 — the reason is the record
            failed.append(tooth.__name__)
            print(f"  FAIL  {tooth.__name__}: {type(e).__name__}: {str(e)[:300]}")
            continue
        print(f"  PASS  {tooth.__name__}")
    if failed:
        print(f"red — {len(failed)} of {len(teeth)} teeth: {', '.join(failed)}")
        return 1
    print("green — 4 teeth: a ticketed retire writes its record through the commons door, "
          "--restored judges a deletion already made, --tooth re-points every citing clause "
          "in one write, and every body it writes is canonical")
    return 0


if __name__ == "__main__":
    sys.exit(main())
