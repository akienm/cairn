"""A hand crossing of a house ticket lands its ticket writes through codemother's commons machine.

WHAT IS BEING PROVED (ticket a624b1c9c844). Measured 2026-12-07: ``sail cross`` (cross.py
``cross`` -> ``ticket_file.rewrite_ticket``) wrote 4dab538ae85f's SUPERSEDED cursor into the
house commons through the artifact door and committed nothing, so the house stood dirty until a
builder committed it by hand (CairnCommons 0fd63fff4). ``transitions._write_fixme``, the fixme
list a hand ``emit(..., "FIXME", missing=...)`` writes, has the same shape. Outline 9.4.15: the
commons machine is the one writer of the house commons.

The world is 73b68bf50b28's: a scratch git commons with a bare origin and the live ticket
charter, the artifact door, the ticket store, the client's house and ``bus_client.reach`` pointed
at it, restored in ``finally``; codemother's published answerer runs her real commons machine
over it. The crossed component lives in a second scratch repo, and the node class is a COPY of the
live code-seam.json with a repair summons set, as 5a2a8f45177a's proof does.

    bin/cairn test cairn/tools/base/proofs/test_a_hand_crossing_lands_through_the_commons_machine.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"a624b1c9c844": {
    "1": "test_a_hand_crossing_is_committed_by_the_commons_machine",
    "2": "test_a_hand_kick_back_lands_its_fixme_list_committed",
    "3": "test_a_scratch_commons_crossing_writes_locally_and_asks_nothing",
}}

_TID = "c0a5f1x7e000"
_SLUG = "a-fixture-hand-crossed-ticket"
_TRAILER = "Commons-Writer: codemother"
_CH = "intention+" + "why.json"


def _wf(cursor: str) -> str:
    steps = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]
    return "code-seam@v2: " + " -> ".join(f"[{s}]" if s == cursor else s for s in steps)


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _init(repo: Path) -> None:
    _git(repo.parent, "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                 ("commit.gpgsign", "false")):
        _git(repo, "config", k, v)


class _Bus:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def request(self, **kw):
        self.requests.append(kw)
        raise AssertionError(f"asked the commons machine: {kw.get('body')}")


class _World:
    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.base import ticket_file as tf, transitions
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-handcross-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _init(self.commons)
        self.tickets.mkdir()
        charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
            Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
        (self.tickets / "_charter+why.json").write_bytes(charter.read_bytes())
        self.plan = self.tickets / f"{_TID}-{_SLUG}.json"
        self.plan.write_text(json.dumps({"id": _TID, "title": "a fixture hand-crossed ticket",
                                         "owning_intention": f"comp/{_CH}"}, indent=2) + "\n",
                             encoding="utf-8")
        self.state = tf.state_path(self.plan)
        self.state.write_text(json.dumps({"workflow_and_state": _wf("PROVEME"),
                                          "node_class": "code-seam"}, indent=2) + "\n",
                              encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")

        self.repo = self.base / "repo"
        _init(self.repo)
        (self.repo / "comp").mkdir()
        (self.repo / "comp" / _CH).write_text("{}\n", encoding="utf-8")
        (self.repo / "comp" / "history.json").write_text("[]\n", encoding="utf-8")
        (self.repo / "comp" / "state.json").write_text("{}\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "baseline")

        classes = (transitions._NODE_CLASSES if transitions._NODE_CLASSES.is_dir()
                   else Path.home() / "dev" / "src" / "CairnCommons" / "node_classes")
        d = json.loads((classes / "code-seam.json").read_text(encoding="utf-8"))
        d["workflow_versions"]["v2"]["repair_summons"] = {"FIXME": "BUILDME"}
        self.ncr = self.base / "node_classes"
        self.ncr.mkdir()
        (self.ncr / "code-seam.json").write_text(json.dumps(d, indent=2), encoding="utf-8")

        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO,
                                       "trail": self.base / "trail"})
        self._tf, self._was_tickets = tf, tf._TICKETS
        tf._TICKETS = self.tickets
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus()
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        from cairn.devices.codemother.tools.commons_client import house
        self._client.HOUSE = self.commons
        self.bus = house.answerer(self.commons)

    def cross(self, target: str, **kw) -> str:
        from cairn.tools.base.cross import cross
        return cross(_TID, target, actor="proof-actor", why="fixture hand cross",
                     tickets_dir=self.tickets, repo_root=self.repo, commons_root=self.commons,
                     node_class_root=self.ncr, **kw)

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def dirty_tickets(self) -> list[str]:
        return [ln[3:].strip() for ln in _git(self.commons, "status", "--porcelain").splitlines()
                if ln[3:].strip().startswith("tickets/")]

    def committed_state(self) -> dict:
        rel = self.state.relative_to(self.commons).as_posix()
        return json.loads(_git(self.commons, "show", f"HEAD:{rel}"))

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._tf._TICKETS = self._was_tickets
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _landed(w: _World, before: int, what: str) -> None:
    assert w.dirty_tickets() == [], f"{what}: uncommitted ticket files {w.dirty_tickets()}"
    assert w.head_count() > before, f"{what}: no commons commit"
    body = _git(w.commons, "log", f"-{w.head_count() - before}", "--format=%B")
    assert body.count(_TRAILER) == w.head_count() - before, \
        f"{what}: a commons commit is not the machine's: {body!r}"
    assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
        f"{what}: the commit did not land on main"


def test_a_hand_crossing_is_committed_by_the_commons_machine():
    w = _World("back-edge")
    try:
        w.house()
        before = w.head_count()
        new = w.cross("BUILDME")
        assert "[BUILDME" in new, new
        _landed(w, before, "cross to BUILDME")
        assert w.committed_state()["workflow_and_state"] == new, w.committed_state()
    finally:
        w.close()


def test_a_hand_kick_back_lands_its_fixme_list_committed():
    w = _World("fixme")
    try:
        w.house()
        before = w.head_count()
        new = w.cross("FIXME", missing=["a", "b"])
        assert "[FIXME" in new, new
        _landed(w, before, "cross to FIXME")
        st = w.committed_state()
        assert st["workflow_and_state"] == new, st
        assert st.get("fixme") == [{"n": 1, "kind": "hand_kickback", "missing": "a"},
                                   {"n": 2, "kind": "hand_kickback", "missing": "b"}], st.get("fixme")
    finally:
        w.close()


def test_a_scratch_commons_crossing_writes_locally_and_asks_nothing():
    w = _World("scratch")
    try:
        # the house stays the real one, so this scratch commons is written locally
        new = w.cross("FIXME", missing=["a"])
        st = json.loads(w.state.read_text(encoding="utf-8"))
        assert st["workflow_and_state"] == new and st.get("fixme"), st
        assert w.bus.requests == [], f"a scratch crossing asked: {w.bus.requests}"
    finally:
        w.close()


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
