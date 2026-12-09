"""Proof for ticket 8bf70373f63d: retire runs the proofs that name its target, and a data file is
named by its stem (outline 1.3.7.1.1.1: "It runs the proofs of the files that name the target").

Measured 2026-12-08: 7ce7e5fa8c47's retire --restored of a build_inspector sieve seed counted no
namers, though inspector.py and the seed's own proof name it by stem, and then reran all 63 of the
component's proofs before and after. Each tooth below builds a scratch git repo whose proofs are
python files run in the scratch worktree (exit 0 is green), and judges a within-file deletion: the
target survives at HEAD, which is where the component-wide sweep used to fire.

  1. needles() of a data file with a stem of 8+ characters holds that stem; a code target's
     needles are its path and dotted module, as before.
  2. a seed named by stem in one code file and one proof runs that proof and none of the
     component's other proofs.
  3. when that proof reads what the deletion took, it is green before and red after, and the
     deletion is refused (exit 1, the proof its caller).
  4. a code namer whose component holds no proof naming the target still runs every proof of its
     component.
  5. a data file with a stem under 8 characters adds no stem needle: a proof holding only that
     short stem is not run.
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
    "8bf70373f63d": {
        "1": "test_a_data_file_is_named_by_its_stem",
        "2": "test_only_the_proofs_that_name_the_target_run",
        "3": "test_a_proof_that_reads_what_went_is_a_caller",
        "4": "test_a_code_namer_with_no_naming_proof_runs_its_component",
        "5": "test_a_short_stem_pulls_in_no_proof",
    },
}

GREEN = "import sys\nsys.exit(0)\n"
SEED = "cairn/tools/c/seeds/a_long_seed_name.json"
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
    _put(root, "cairn/tools/c/intention+why.json", "{}\n")
    _put(root, "cairn/tools/c/c.py",
         "import glob, json, os\n"
         "def seeds():\n    return {os.path.basename(f)[:-5]: json.load(open(f))\n"
         "            for f in glob.glob('cairn/tools/c/seeds/*.json')}\n"
         "SEED = seeds().get('a_long_seed_name') if False else None\n")
    _put(root, "cairn/tools/c/proofs/test_other.py", GREEN)
    _put(root, "cairn/tools/c/proofs/test_another.py", GREEN)
    return root, commons


def _within_file_deletion(root: Path, rel: str, before: dict, after: dict) -> str:
    """Commit ``rel`` with ``before``, then with ``after`` (it survives at HEAD); returns the anchor."""
    _put(root, rel, json.dumps(before))
    anchor = _commit(root, "before")
    _put(root, rel, json.dumps(after))
    _commit(root, "the build: a within-file deletion")
    return anchor


def test_a_data_file_is_named_by_its_stem():
    n = R.needles(SEED)
    assert "a_long_seed_name" in n and SEED in n, n
    code = "cairn/tools/c/c.py"
    assert R.needles(code) == [code, "cairn.tools.c.c"], R.needles(code)


def test_only_the_proofs_that_name_the_target_run():
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        _put(root, "cairn/tools/c/proofs/test_reads_seed.py", "# reads a_long_seed_name\n" + GREEN)
        anchor = _within_file_deletion(root, SEED, {"k": 1, "gone": 1}, {"k": 1})
        rep = R.retire_restored(root, anchor, [SEED], runner=_runner, commons=commons)
        assert "cairn/tools/c/proofs/test_reads_seed.py" in rep["namers"], rep["namers"]
        assert rep["before"] == {"cairn/tools/c/proofs/test_reads_seed.py": "green"}, rep["before"]
        assert rep["exit"] == 0 and rep["callers"] == [], rep


def test_a_proof_that_reads_what_went_is_a_caller():
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        p = "cairn/tools/c/proofs/test_reads_seed.py"
        _put(root, p, "import json, sys\n"
                      f"sys.exit(0 if 'gone' in json.load(open('{SEED}')) else 1)  # a_long_seed_name\n")
        anchor = _within_file_deletion(root, SEED, {"k": 1, "gone": 1}, {"k": 1})
        rep = R.retire_restored(root, anchor, [SEED], runner=_runner, commons=commons)
        assert rep["before"] == {p: "green"} and rep["after"] == {p: "red"}, rep
        assert rep["exit"] == 1 and rep["callers"] == [p], rep


def test_a_code_namer_with_no_naming_proof_runs_its_component():
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        _put(root, "cairn/tools/d/intention+why.json", "{}\n")
        _put(root, "cairn/tools/d/d.py", "NAME = 'a_long_seed_name'\n")
        _put(root, "cairn/tools/d/proofs/test_d.py", GREEN)
        _put(root, "cairn/tools/d/proofs/test_d2.py", GREEN)
        anchor = _within_file_deletion(root, SEED, {"k": 1, "gone": 1}, {"k": 1})
        rep = R.retire_restored(root, anchor, [SEED], runner=_runner, commons=commons)
        assert "cairn/tools/d/d.py" in rep["namers"], rep["namers"]
        assert {"cairn/tools/d/proofs/test_d.py",
                "cairn/tools/d/proofs/test_d2.py"} <= set(rep["before"]), rep["before"]
        assert rep["exit"] == 0, rep


def test_a_short_stem_pulls_in_no_proof():
    short = "cairn/tools/c/seeds/cfg.json"
    assert "cfg" not in R.needles(short), R.needles(short)
    with tempfile.TemporaryDirectory() as td:
        root, commons = _world(td)
        _put(root, "cairn/tools/c/proofs/test_cfg_word.py", "# a cfg is mentioned here\n" + GREEN)
        anchor = _within_file_deletion(root, short, {"k": 1, "gone": 1}, {"k": 1})
        rep = R.retire_restored(root, anchor, [short], runner=_runner, commons=commons)
        assert rep["namers"] == [], rep["namers"]
        assert rep["before"] == {}, rep["before"]


def main() -> int:
    teeth = [fn for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    assert len(teeth) == 5, len(teeth)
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
    print("green — 5 teeth: a data file is named by its stem, only the proofs naming the target "
          "run, a proof reading what went is a caller, a code namer with no naming proof runs its "
          "component, and a short stem pulls in no proof")
    return 0


if __name__ == "__main__":
    sys.exit(main())
