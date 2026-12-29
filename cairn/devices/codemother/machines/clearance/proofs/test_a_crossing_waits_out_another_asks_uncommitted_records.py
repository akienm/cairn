"""Proof for ticket 135aee4f457e — a clearance ask that meets another ask's uncommitted crossing
records waits for them to commit.

Measured 2026-12-28: 267cdaed07d4's PROVED close at 12:29 was refused by working_tree_clean over
cairn/devices/codemother/machines/clearance/history.json, state.json and .artifact-journal.jsonl,
1baf6ab62b2c's crossing records, which its caller committed at 12:30:14 (2016f4724). A gate queues
and never refuses busy (Akien's standing rule).

The world: a scratch git repo with a component (history.json, state.json, a code file) and a
root .artifact-journal.jsonl, committed. Another ask's crossing records are those three record
files left dirty. ``clear`` is the real door; its ``_decide`` is wrapped so the proof reads the
tree the moment the decision begins (the gate's working_tree_clean runs inside it), then raises a
sentinel so nothing else of the gate runs. The judge that names the dirt is the build_inspector's
own ``working_tree_clean``, over the same repo.

1. test_records_committed_within_the_wait_cross_clean: a thread commits the records 1 s after the
   ask; the decision begins over a clean tree and working_tree_clean reads [];
2. test_records_left_past_the_wait_still_refuse: nobody commits them; the decision begins only
   after the (shrunk) wait has run out, over the same dirt, and working_tree_clean names all three;
3. test_other_dirt_refuses_at_once: the records plus a dirty code file; the decision begins
   without waiting, and working_tree_clean names the code file.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_a_crossing_waits_out_another_asks_uncommitted_records.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"135aee4f457e": {
    "1": "test_records_committed_within_the_wait_cross_clean",
    "2": "test_records_left_past_the_wait_still_refuse",
    "3": "test_other_dirt_refuses_at_once",
}}

_WF = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME] -> PROVED"
_RECORDS = ["comp/history.json", "comp/state.json", ".artifact-journal.jsonl"]


class _Decided(Exception):
    """Raised by the wrapped _decide once it has read the tree; nothing else of the gate runs."""


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _dirty(repo: Path) -> list[str]:
    return sorted(line[3:] for line in _git(repo, "status", "--porcelain").splitlines() if line)


@contextmanager
def _world(wait_s: float):
    """The scratch repo, RECORDS_WAIT_S shrunk to ``wait_s``, and clear's _decide wrapped to
    record (when, dirty paths) at the moment the decision begins; all restored on exit."""
    from cairn.devices.codemother.machines.clearance import clearance as C
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = scratch_dir("t135a-clearance-")
    repo = tmp / "repo"
    comp = repo / "comp"
    comp.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@example.invalid")
    _git(repo, "config", "user.name", "proof")
    (comp / "intention+why.json").write_text('{"intention": "a fixture boat"}\n')
    (comp / "history.json").write_text("[]\n")
    (comp / "state.json").write_text("{}\n")
    (comp / "code.py").write_text("X = 1\n")
    (repo / ".artifact-journal.jsonl").write_text("")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "baseline")
    seen: dict = {}
    # getattr: before the build the constant does not exist, and the teeth must red on what
    # clear does (it never waits), not on the missing name.
    saved_decide, saved_wait = C._decide, getattr(C, "RECORDS_WAIT_S", None)

    def decide(*args, **kwargs):
        seen["at"] = time.monotonic()
        seen["dirty"] = _dirty(repo)
        raise _Decided()

    C._decide = decide
    C.RECORDS_WAIT_S = wait_s
    try:
        yield {"repo": repo, "comp": comp, "seen": seen, "C": C}
    finally:
        C._decide = saved_decide
        if saved_wait is None:
            del C.RECORDS_WAIT_S
        else:
            C.RECORDS_WAIT_S = saved_wait
        shutil.rmtree(tmp, ignore_errors=True)


def _leave_records(w) -> None:
    """Another ask's crossing records, written and not yet committed."""
    (w["comp"] / "history.json").write_text('[{"crossed": "PROVEME"}]\n')
    (w["comp"] / "state.json").write_text('{"phase": "PROVEME"}\n')
    (w["repo"] / ".artifact-journal.jsonl").write_text('{"verb": "cast"}\n')


def _ask(w) -> float:
    """One clearance ask through the real door; returns when it began."""
    t0 = time.monotonic()
    try:
        w["C"].clear(_WF, "PROVED", actor="proof", boat_id="135a00000001", proven_by="proof",
                     history_path=str(w["comp"] / "history.json"),
                     state_path=str(w["comp"] / "state.json"))
    except _Decided:
        pass
    return t0


def _judge(w) -> list[str]:
    """The build_inspector's working_tree_clean over the scratch repo: the dirty paths it names."""
    from cairn.devices.codemother.machines.build_inspector.inspector import working_tree_clean
    findings = working_tree_clean({"component": "comp"}, w["comp"], repos=[w["repo"]])
    return sorted(p for f in findings for v in ((f.get("values") or {}).get("dirty") or {}).values()
                  for p in v)


def test_records_committed_within_the_wait_cross_clean():
    with _world(wait_s=20.0) as w:
        _leave_records(w)

        def commit_later():
            time.sleep(1.0)
            _git(w["repo"], "add", "--", *_RECORDS)
            _git(w["repo"], "commit", "-q", "-m", "crossing records: another ask")
        th = threading.Thread(target=commit_later, daemon=True)
        th.start()
        t0 = _ask(w)
        th.join(30)
        seen = w["seen"]
        assert "at" in seen, "the decision never began"
        assert seen["dirty"] == [], f"the decision began over dirt: {seen['dirty']}"
        assert seen["at"] - t0 >= 0.9, f"it began {seen['at'] - t0:.2f}s in: it did not wait"
        assert _judge(w) == [], f"working_tree_clean still names {_judge(w)}"


def test_records_left_past_the_wait_still_refuse():
    with _world(wait_s=1.5) as w:
        _leave_records(w)
        t0 = _ask(w)
        seen = w["seen"]
        assert "at" in seen, "the decision never began"
        assert seen["at"] - t0 >= 1.4, f"it began {seen['at'] - t0:.2f}s in, before the wait ran out"
        assert seen["dirty"] == sorted(_RECORDS), f"the decision began over {seen['dirty']}"
        named = _judge(w)
        assert named == sorted(_RECORDS), f"working_tree_clean names {named}"


def test_other_dirt_refuses_at_once():
    with _world(wait_s=20.0) as w:
        _leave_records(w)
        (w["comp"] / "code.py").write_text("X = 2\n")
        t0 = _ask(w)
        seen = w["seen"]
        assert "at" in seen, "the decision never began"
        assert seen["at"] - t0 < 5.0, f"it waited {seen['at'] - t0:.2f}s over dirt that is not records"
        assert "comp/code.py" in seen["dirty"], f"the decision began over {seen['dirty']}"
        assert "comp/code.py" in _judge(w), f"working_tree_clean names {_judge(w)}"


def main() -> int:
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    return print_teeth_main(__file__)


if __name__ == "__main__":
    raise SystemExit(main())
