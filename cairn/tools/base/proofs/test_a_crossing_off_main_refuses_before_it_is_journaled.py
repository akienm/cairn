"""Teeth for ticket 7ba0135fc1ac — a crossing off main refuses before it is journaled.

Every journaled crossing (history_path and state_path given) asks CodeMother's build_inspector
``crossing_lands_on_main`` whether the repo holding the crossed component stands on main. Off
main — a side branch or a detached HEAD, in a repo with an origin — emit raises ``OffMainRed``
naming the branch and main BEFORE anything is written, whatever the crossing's direction
(forward, back-edge, disposition): measured 2026-11-29, akiendell stranded all three kinds on
side branches (CairnCommons tickets/7ba0135fc1ac-stranded-crossings.measured.jsonl). On main
the record carries a ``crossing_lands_on_main`` lane; a repo with no origin remote (a scratch
world, nothing to strand against) and a dir in no repo journal with no such lane.

Hermetic: each tooth builds <tmp>/origin.git (bare) and clones it to <tmp>/cairn, commits comp/
on main and pushes, so origin/HEAD resolves as it does in the house. Crossings are ticketless
(bug@v1, BUILDME -> PROVEME, the clean-tree proof's crossing), so no live journal, chart or sail
record is read. ``OffMainRed`` is looked up at CALL time, so a reverted transitions.py reds
the teeth instead of breaking the runner at import.

Run:
    PYTHONPATH=. python3 cairn/tools/base/proofs/test_a_crossing_off_main_refuses_before_it_is_journaled.py   # exit 0 = green
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 120

from cairn.tools.base import transitions  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "7ba0135fc1ac": {
        "1": "test_a_side_branch_refuses_naming_it_and_writes_nothing",
        "2": "test_a_detached_head_refuses_and_writes_nothing",
        "3": "test_a_disposition_off_main_refuses_before_it_is_written",
        "4": "test_on_main_the_crossing_journals_with_its_lane",
        "5": "test_no_origin_and_no_repo_journal_with_no_lane",
    },
}

_AT_BUILDME = "bug@v1: THINKME -> TICKETME -> [BUILDME] -> PROVEME -> PROVED"
_AT_TICKETME = "bug@v1: THINKME -> [TICKETME] -> BUILDME -> PROVEME -> PROVED"
_LANE = "crossing_lands_on_main"

# The node-class table is borrowed from the live commons by COPY (the clean-tree proof's F18):
# the hollow runs these teeth in a worktree with no CairnCommons beside it.
_LIVE_NODE_CLASSES = next((c / "node_classes" for c in (_REPO_ROOT.parent / "CairnCommons",
                                                        Path.home() / "dev" / "src" / "CairnCommons")
                           if (c / "node_classes" / "bug.json").is_file()), None)


def _node_classes() -> Path:
    assert _LIVE_NODE_CLASSES is not None, "no CairnCommons/node_classes beside the repo or under $HOME"
    root = scratch_dir("off-main-node-classes-") / "node_classes"
    root.mkdir()
    (root / "bug.json").write_bytes((_LIVE_NODE_CLASSES / "bug.json").read_bytes())
    return root


# A proof run under a commit hook inherits GIT_DIR/GIT_INDEX_FILE; every scratch git call drops
# them, or it would land in the committing repo (memory: worktree proofs measure the house).
_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _run(*cmd: str) -> str:
    return subprocess.run(list(cmd), check=True, capture_output=True, text=True, env=_ENV).stdout


def _git(repo: Path, *args: str) -> str:
    return _run("git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo), *args)


def _comp(root: Path) -> Path:
    comp = root / "comp"
    comp.mkdir(parents=True)
    (comp / "intention+why.json").write_text(json.dumps({"component": "comp"}) + "\n")
    (comp / "history.json").write_text("[]\n")
    (comp / "state.json").write_text("{}\n")
    return comp


def _world() -> tuple[Path, Path]:
    """<tmp>/cairn, a clone of <tmp>/origin.git, holding comp/ committed on main and pushed."""
    tmp = scratch_dir("off-main-proof-")
    origin, cairn = tmp / "origin.git", tmp / "cairn"
    _run("git", "init", "-q", "--bare", "-b", "main", str(origin))
    _run("git", "clone", "-q", str(origin), str(cairn))
    _git(cairn, "checkout", "-q", "-B", "main")
    comp = _comp(cairn)
    _git(cairn, "add", ".")
    _git(cairn, "commit", "-q", "-m", "init")
    _git(cairn, "push", "-q", "origin", "main")
    _git(cairn, "remote", "set-head", "origin", "main")
    assert _git(cairn, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip() == "origin/main"
    return cairn, comp


def _cross(comp: Path, wf: str = _AT_BUILDME, target: str = "PROVEME") -> str:
    return transitions.emit(wf, target, history_path=str(comp / "history.json"),
                            state_path=str(comp / "state.json"), actor="proof",
                            note="off-main proof", node_class_root=_node_classes())


def _refused(comp: Path, branch: str, **kw) -> None:
    red = getattr(transitions, "OffMainRed", None)
    assert red is not None, "transitions.py carries no OffMainRed — the seat is not built"
    assert issubclass(red, transitions.IllegalTransition) and red is not transitions.IllegalTransition
    before = {n: (comp / n).read_bytes() for n in ("history.json", "state.json")}
    try:
        _cross(comp, **kw)
    except red as e:
        assert branch in str(e) and "main" in str(e), f"the refusal must name {branch!r} and main: {e}"
        assert e.findings and e.findings[0].get("method") == _LANE, e.findings
    else:
        raise AssertionError(f"a crossing with HEAD on {branch!r} journaled ungated")
    after = {n: (comp / n).read_bytes() for n in ("history.json", "state.json")}
    assert after == before, "a REFUSED crossing must leave history.json and state.json byte-unchanged"


def test_a_side_branch_refuses_naming_it_and_writes_nothing():
    cairn, comp = _world()
    _git(cairn, "checkout", "-q", "-b", "w7ba0-side")
    _refused(comp, "w7ba0-side")


def test_a_detached_head_refuses_and_writes_nothing():
    cairn, comp = _world()
    _git(cairn, "checkout", "-q", "--detach")
    _refused(comp, "detached HEAD")


def test_a_disposition_off_main_refuses_before_it_is_written():
    cairn, comp = _world()
    _git(cairn, "checkout", "-q", "-b", "w7ba0-drop")
    _refused(comp, "w7ba0-drop", wf=_AT_TICKETME, target="DROPPED")


def test_on_main_the_crossing_journals_with_its_lane():
    _cairn, comp = _world()
    new = _cross(comp)
    assert transitions.parse_workflow(new).here == "PROVEME", new
    rec = json.loads((comp / "history.json").read_text())[-1]
    assert rec["to"] == "PROVEME", rec
    lanes = [f for f in rec["proved"] if f.get("identity") == _LANE]
    assert len(lanes) == 1, f"exactly one {_LANE} lane on the record: {rec['proved']}"
    assert lanes[0]["expected"] == lanes[0]["actual"], lanes[0]


def test_no_origin_and_no_repo_journal_with_no_lane():
    bare = scratch_dir("off-main-no-origin-") / "cairn"
    comp = _comp(bare)
    _git(bare, "init", "-q")
    _git(bare, "checkout", "-q", "-b", "not-main")
    _git(bare, "add", ".")
    _git(bare, "commit", "-q", "-m", "init")
    loose = _comp(scratch_dir("off-main-no-repo-"))
    assert not any((d / ".git").exists() for d in (loose, *loose.parents)), loose
    for c in (comp, loose):
        new = _cross(c)
        assert transitions.parse_workflow(new).here == "PROVEME", (c, new)
        rec = json.loads((c / "history.json").read_text())[-1]
        assert not [f for f in rec["proved"] if f.get("identity") == _LANE], \
            f"nothing to strand against at {c}, so no {_LANE} lane may stand: {rec['proved']}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
