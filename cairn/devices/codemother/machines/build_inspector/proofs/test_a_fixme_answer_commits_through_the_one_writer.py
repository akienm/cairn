"""Proof for ticket e4b145028ce4: answering a FIXME commits through the one writer.

``answer_fixme`` wrote its answer through the bare artifact door, which writes and never
commits. Under the house commons that left the tree dirty, the same dirt class that held the
house for 5h+ on 2026-12-16 (14f4, b38c); measured 2026-12-17 answering 1ab37721c46f's FIXME 1.
The answer now rides ``commons_client.write``: under the house it is the commons machine's one
commit carrying ``Commons-Writer: codemother``, and nothing is left behind.

The world: a scratch commons on ``main`` with a bare origin, one fixture ticket standing at
FIXME, the artifact door pointed at it, and codemother's published scratch-house answerer
(``commons_client.house.answerer``) standing in for the bus, so the real machine commits.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_fixme_answer_commits_through_the_one_writer.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"e4b145028ce4": {
    "1": "test_an_answer_under_the_house_is_one_machine_commit_and_leaves_it_clean",
    "2": "test_the_gate_counts_the_committed_answer_and_a_refusal_commits_nothing",
    "3": "test_no_caller_names_the_answer_door_in_the_judge",
}}

_TRAILER = "Commons-Writer: codemother"
_NAME = "e4b1_fixme_fixture_ticket"
_AT_PROVEME = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME] -> PROVED"
_PLAN = {"title": "a shaped fixture", "outcomes": [
    {"n": 1, "claim": "the fixture does a thing", "writes_to": [], "reads": [], "after": []}]}


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _subject():
    # bound at call time, so a hollow reading that reverts ticket_log.py reds tooth by tooth.
    # The door lives in ticket_log, not the inspector: the judge may reach no bus (e4b145028ce4)
    from cairn.devices.codemother.machines.build_inspector import inspector
    from cairn.devices.codemother.tools.commons_client import house
    from cairn.tools.base import ticket_log
    return inspector, ticket_log, house


def _kicked() -> str:
    """One real kick-back of the fixture through emit into a scratch component; its history."""
    from cairn.tools.base import transitions
    from cairn.tools.scratch.scratch import scratch_dir
    classes = (transitions._NODE_CLASSES if transitions._NODE_CLASSES.is_dir()
               else Path.home() / "dev" / "src" / "CairnCommons" / "node_classes")
    d = json.loads((classes / "code-seam.json").read_text(encoding="utf-8"))
    d["workflow_versions"]["v2"]["repair_summons"] = {"FIXME": "BUILDME"}
    root = scratch_dir("e4b1_fixme_node_classes_")
    (root / "code-seam.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
    comp = scratch_dir("e4b1_fixme_component_") / "comp"
    comp.mkdir()
    hist = str(comp / "history.json")
    transitions.emit(_AT_PROVEME, "FIXME", history_path=hist, state_path=str(comp / "state.json"),
                     node_class_root=root, ticket=_NAME, missing=["the fixture lacks a thing"])
    return hist


class _House:
    """A scratch house commons holding one fixture ticket at FIXME, its state committed."""

    def __enter__(self):
        from cairn.tools.artifact import artifact
        from cairn.tools.base import ticket_file
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-e4b1-fixme-house-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        tickets = self.commons / "tickets"
        tickets.mkdir()
        # the machine reads the store's keys from its charter, so the scratch store carries the live one
        shutil.copyfile(Path(ticket_file._TICKETS) / "_charter+why.json", tickets / "_charter+why.json")
        self.plan = tickets / f"{_NAME}.json"
        self.plan.write_text(json.dumps(_PLAN, indent=2) + "\n", encoding="utf-8")
        self.state = ticket_file.state_path(self.plan)
        self.state.write_text(json.dumps({"workflow_and_state": _AT_PROVEME, "fixme": [
            {"n": 1, "kind": "hand_kickback", "missing": "thing 1"}]}, indent=2) + "\n",
            encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO_ROOT})
        self._saved = ticket_file._TICKETS
        ticket_file._TICKETS = tickets
        return self

    def head(self) -> str:
        return _git(self.commons, "rev-parse", "HEAD").strip()

    def dirt(self) -> str:
        return _git(self.commons, "status", "--porcelain").strip()

    def __exit__(self, *a):
        from cairn.tools.artifact import artifact
        from cairn.tools.base import ticket_file
        ticket_file._TICKETS = self._saved
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)
        return False


def test_an_answer_under_the_house_is_one_machine_commit_and_leaves_it_clean():
    inspector, door, house = _subject()
    with _House() as h:
        bus = house.answerer(h.commons)
        before = h.head()
        ans = door.answer_fixme(_NAME, 1, "the thing was done, and here is the reading",
                                     by="cc", house=h.commons, bus=bus)
        assert len(bus.requests) == 1, f"{len(bus.requests)} asks of the machine for one answer"
        assert h.head() != before, "the answer landed no commit"
        assert _git(h.commons, "rev-list", "--count", f"{before}..HEAD").strip() == "1", \
            "the answer is not exactly one commit"
        assert _TRAILER in _git(h.commons, "log", "-1", "--format=%B"), \
            "the answer's commit is not the commons machine's"
        rel = h.state.relative_to(h.commons).as_posix()
        names = sorted(_git(h.commons, "show", "--name-only", "--format=", "HEAD").split())
        assert names == sorted([rel, ".artifact-journal.jsonl"]), \
            f"the commit carries {names}, not the state file and its journal line"
        assert h.dirt() == "", f"the house is dirty after the answer:\n{h.dirt()}"
        committed = json.loads(_git(h.commons, "show", f"HEAD:{rel}"))
        assert committed["fixme"][0].get("answer") == ans, committed
        assert committed.get("workflow_and_state") == _AT_PROVEME, "the answer dropped the cursor"
        assert h.plan.read_text(encoding="utf-8") == json.dumps(_PLAN, indent=2) + "\n", \
            "the answer touched the plan"


def test_the_gate_counts_the_committed_answer_and_a_refusal_commits_nothing():
    inspector, door, house = _subject()
    hist = _kicked()
    with _House() as h:
        bus = house.answerer(h.commons)
        held = inspector.crossing_fixme(_NAME, history_path=hist)[0]
        assert held["values"]["unanswered"] == [1], held
        before = h.head()
        for bad in ((1, "   "), (2, "an answer to an entry that is not there")):
            try:
                door.answer_fixme(_NAME, *bad, by="cc", house=h.commons, bus=bus)
            except door.FixmeAnswerRefused:
                pass
            else:
                raise AssertionError(f"answer {bad!r} was not refused")
        assert not bus.requests, f"a refused answer asked the machine: {bus.requests}"
        assert h.head() == before and h.dirt() == "", "a refused answer left a commit or dirt"
        door.answer_fixme(_NAME, 1, "the thing was done", by="cc", house=h.commons, bus=bus)
        assert h.dirt() == "", f"the house is dirty after the answer:\n{h.dirt()}"
        rec = inspector.crossing_fixme(_NAME, history_path=hist)[0]
        assert rec["values"]["unanswered"] == [], f"the committed answer was not counted: {rec}"


_OLD_DOOR = ("inspector.py --answer-fixme", "inspector import answer_fixme",
             "inspector import FixmeAnswerRefused", "inspector.answer_fixme", "inspector.FixmeAnswerRefused")


def test_no_caller_names_the_answer_door_in_the_judge():
    """The door moved; nothing in the repo may still send a reader to the inspector's verb."""
    inspector, door, _house = _subject()
    assert not hasattr(inspector, "answer_fixme"), "the judge still carries the answer door"
    assert callable(getattr(door, "answer_fixme", None)), "ticket_log carries no answer door"
    out = subprocess.run(["git", "-C", str(_REPO_ROOT), "grep", "-n", "-F",
                          *(a for n in _OLD_DOOR for a in ("-e", n)), "--", ".",
                          ":(exclude)*/validations/*", ":(exclude)*history.json",
                          f":(exclude){Path(__file__).resolve().relative_to(_REPO_ROOT).as_posix()}"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert out.returncode in (0, 1), out.stderr
    assert out.stdout.strip() == "", f"callers still name the judge's answer door:\n{out.stdout}"


def main() -> int:
    failed = 0
    for name in PROVES["e4b145028ce4"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['e4b145028ce4']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
