"""Proof for ticket c8ccb2a192e6 — a red-first wait-cycle parks no peer.

Measured 2026-12-16: 83eb0e01ec78 and bf5bc0caa322 both write cairn/tools/base, and each carried a
red-first proof there sealed red. Clearance (ticket 6e39b0ae47eb) answered 83eb "queued behind
bf5bc0caa322" and bf5b "queued behind 83eb0e01ec78", and both parks stood. Neither could reach PROVED
while the other was parked, so the queue deadlocked. A red-first proof whose ticket sits on the same
wait-cycle as the asking ticket now does not count as in its way.

  1. in a fixture replaying 83eb and bf5b (X and Y at TICKETME both write comp, and comp holds a
     red-first proof for each, sealed red), clearance asked to cross X into BUILDME crosses it, not
     queued, its reply names cycle_peers [Y], and no park file stands;
  2. in the same world with X already parked behind [Y] (the park the deadlock left), Y's BUILDME
     crosses, and in that settle X's park is released: X crosses into BUILDME, X's asker gets the
     crossing reply to its own envelope, and the park file is gone;
  3. a one-way block still parks: X asked into BUILDME behind Y's red-first, with no red-first of X
     where Y writes, is answered queued:true behind [Y] with no cycle_peers;
  4. a three-ticket cycle (X's way blocked by Y, Y's by Z, Z's by X) crosses X into BUILDME with
     cycle_peers [Y], and the walk ends.

Every tooth runs in a scratch world from the scratch door, over that world's own instance root, never
the live parked/ directory. ``clearance.clear`` is patched on its module to return each boat's next
workflow, so what is measured is the gate's queueing, not the door's judgement.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_a_red_first_cycle_parks_no_peer.py
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "c8ccb2a192e6": {
        "1": "test_a_two_ticket_cycle_crosses_the_first_asker",
        "2": "test_a_park_the_deadlock_left_is_released_when_its_peer_crosses",
        "3": "test_a_one_way_block_still_parks",
        "4": "test_a_three_ticket_cycle_crosses_and_the_walk_ends",
    },
}

_DOTTED = "cairn.devices.codemother.machines.clearance"
_CHARTER = "intention" + "+why.json"
_X, _Y, _Z = "0c8ccb2a1921", "0c8ccb2a1922", "0c8ccb2a1923"
_PATH = ("THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED")
_STORE_CHARTER = _REPO.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _STORE_CHARTER.is_file():
    _STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"


def _wf(at: str) -> str:
    steps = [f"[{s}:waiting]" if s == at else s for s in _PATH]
    if at == "PROVED":
        steps[-1] = "[PROVED]"
    return "code-seam@v2: " + " -> ".join(steps)


def _next(at: str) -> str:
    return _wf(_PATH[_PATH.index(at) + 1])


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, newline="\n")
    return path


def _plan(commons: Path, tid: str, owner: str, at: str, writes: list[str]) -> Path:
    return _write(commons / "tickets" / f"{tid}-the-fixture.json", json.dumps({
        "id": tid, "owning_intention": f"{owner}/{_CHARTER}", "workflow_and_state": _wf(at),
        "bounds": {"in": writes, "out": ["every other component"]}}, indent=2) + "\n")


def _cursor(commons: Path, tid: str) -> str:
    from cairn.tools.base import ticket_file
    doc = ticket_file.read_ticket(commons / "tickets" / f"{tid}-the-fixture.json")
    return doc["workflow_and_state"]


class _Heard:
    def __init__(self) -> None:
        self.posts: list[dict] = []

    def request(self, **kw):
        return {"body": {"accepted": True}}

    def post(self, **kw):
        self.posts.append(kw)


def _red(repo: Path, comp: str, proves: str) -> None:
    """A red-first proof in ``comp`` whose PROVES names ``proves``, its validation's last verdict red."""
    name = f"test_red_first_{proves}"
    _write(repo / comp / "proofs" / f"{name}.py", 'PROVES = {"%s": {"1": "test_one"}}\n' % proves)
    _write(repo / comp / "validations" / f"{name}.json", json.dumps(
        [{"verdict": "green", "date": "2026-12-15T00:00:00"},
         {"verdict": "red", "date": "2026-12-16T00:00:00"}], indent=2) + "\n")


@contextmanager
def _world(*, plans: dict, reds: list[tuple[str, str]]):
    """``plans``: ticket -> (owner component, [writes]), each at TICKETME. ``reds``: (component, ticket)
    pairs, one red-first proof each. Yields the world's dict."""
    from cairn.tools.base import ticket_file
    from cairn.tools.scratch import scratch
    clearance = importlib.import_module(_DOTTED + ".clearance")
    handed: list[dict] = []

    t = Path(scratch.scratch_dir("testing-c8ccb2a192e6-cycle-"))
    repo, commons, inst = t / "repo", t / "commons", t / "instance"
    for owner, writes in plans.values():
        _write(repo / owner / _CHARTER, "{}\n")
        for w in writes:
            if not (repo / w).exists():
                _write(repo / w, "X = 1\n")
    for comp, proves in reds:
        _red(repo, comp, proves)
    (commons / "tickets").mkdir(parents=True)
    shutil.copy(_STORE_CHARTER, commons / "tickets" / _STORE_CHARTER.name)
    for tid, (owner, writes) in plans.items():
        _plan(commons, tid, owner, "TICKETME", writes)

    def recording_clear(workflow, to, **kw):
        handed.append({"workflow": workflow, "to": to, **kw})
        return _next(_here(_cursor(commons, kw.get("boat_id"))))

    old_trace = os.environ.get("CAIRN_LB_TRACE_ROOT")
    os.environ["CAIRN_LB_TRACE_ROOT"] = str(t / "traces")
    real_clear, real_tickets = clearance.clear, ticket_file._TICKETS
    clearance.clear = recording_clear
    ticket_file._TICKETS = commons / "tickets"
    parked = inst / "devices" / "codemother" / "0" / "machines" / "clearance" / "parked"
    try:
        yield {"repo": repo, "commons": commons, "instance": inst, "handed": handed, "parked": parked}
    finally:
        clearance.clear, ticket_file._TICKETS = real_clear, real_tickets
        if old_trace is None:
            os.environ.pop("CAIRN_LB_TRACE_ROOT", None)
        else:
            os.environ["CAIRN_LB_TRACE_ROOT"] = old_trace


def _here(workflow: str) -> str:
    for s in _PATH:
        if f"[{s}" in workflow:
            return s
    raise ValueError(f"no cursor in {workflow!r}")


def _gate(w):
    gate_mod = importlib.import_module(_DOTTED + ".gate")
    heard = _Heard()
    gate = gate_mod.ClearanceGate(participant=heard, deferred=True, roots={
        "repo": w["repo"], "commons": w["commons"], "instance": w["instance"]})
    return gate_mod, gate, heard


def _ask(gate_mod, gate, fileref: str, eid: str, sender: str = "CC") -> None:
    got = gate.declared_verbs()["queueme"]({"id": eid, "sender": sender, "body": {"fileref": fileref}})
    assert got is None, f"a deferred gate answered in the call: {got}"
    gate_mod.settled()


def _replies(heard: _Heard, eid: str) -> list[dict]:
    return [p["body"] for p in heard.posts if p.get("reply_to") == eid]


# The 83eb/bf5b replay: both tickets write one component, and each one's red-first stands there.
_PAIR = {"plans": {_X: ("comp", ["comp/code.py"]), _Y: ("comp", ["comp/more.py"])},
         "reds": [("comp", _X), ("comp", _Y)]}


def test_a_two_ticket_cycle_crosses_the_first_asker():
    with _world(**_PAIR) as w:
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _X, "env-x")
        said = _replies(heard, "env-x")
        assert len(said) == 1, f"X's asker heard {len(said)} replies: {heard.posts}"
        r = said[0]
        assert r.get("accepted") is True and not r.get("queued") and r.get("workflow") == _next("TICKETME"), (
            f"X, on a wait-cycle with Y, was not crossed into BUILDME: {r}")
        assert r.get("cycle_peers") == [_Y], f"the crossing does not name its cycle peer {_Y}: {r}"
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", f"X's cursor: {_cursor(w['commons'], _X)}"
        left = sorted(p.name for p in w["parked"].glob("*.json")) if w["parked"].is_dir() else []
        assert left == [], f"a park stands for a cycle peer: {left}"


def test_a_park_the_deadlock_left_is_released_when_its_peer_crosses():
    with _world(**_PAIR) as w:
        park = _write(w["parked"] / f"{_X}.json", json.dumps({
            "ticket": _X, "fileref": _X, "behind": [_Y], "sender": "CC", "envelope_id": "env-x",
            "parked_at": "2026-12-16T23:30:00"}, indent=2) + "\n")
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _Y, "env-y")
        ry = _replies(heard, "env-y")
        assert ry and ry[0].get("accepted") is True and not ry[0].get("queued"), (
            f"Y, on a wait-cycle with the parked X, was not crossed: {ry}")
        assert _here(_cursor(w["commons"], _Y)) == "BUILDME", f"Y's cursor: {_cursor(w['commons'], _Y)}"
        rx = _replies(heard, "env-x")
        assert [r for r in rx if r.get("workflow") == _next("TICKETME") and not r.get("queued")], (
            f"X's parked BUILDME was not released when its cycle peer crossed: {heard.posts}")
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", f"X's cursor: {_cursor(w['commons'], _X)}"
        assert not park.exists(), "the park the deadlock left outlived its release"


def test_a_one_way_block_still_parks():
    with _world(plans={_X: ("comp", ["comp/code.py"]), _Y: ("other", ["other/code.py"])},
                reds=[("comp", _Y)]) as w:
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _X, "env-x")
        said = _replies(heard, "env-x")
        assert len(said) == 1, f"X's asker heard {len(said)} replies: {heard.posts}"
        r = said[0]
        assert r.get("accepted") is True and r.get("queued") is True and r.get("behind") == [_Y], (
            f"a one-way block was not parked behind {_Y}: {r}")
        assert not r.get("cycle_peers"), f"a one-way block named cycle peers: {r}"
        assert _here(_cursor(w["commons"], _X)) == "TICKETME", f"X's cursor moved: {_cursor(w['commons'], _X)}"
        assert (w["parked"] / f"{_X}.json").is_file(), "no park file for the one-way block"


def test_a_three_ticket_cycle_crosses_and_the_walk_ends():
    with _world(plans={_X: ("comp", ["comp/code.py"]), _Y: ("other", ["other/code.py"]),
                       _Z: ("third", ["third/code.py"])},
                reds=[("comp", _Y), ("other", _Z), ("third", _X)]) as w:
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _X, "env-x")
        said = _replies(heard, "env-x")
        assert len(said) == 1, f"X's asker heard {len(said)} replies: {heard.posts}"
        r = said[0]
        assert r.get("accepted") is True and not r.get("queued") and r.get("cycle_peers") == [_Y], (
            f"X, on a three-ticket cycle through {_Y} and {_Z}, was not crossed naming {_Y}: {r}")
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", f"X's cursor: {_cursor(w['commons'], _X)}"


_TEETH = (test_a_two_ticket_cycle_crosses_the_first_asker,
          test_a_park_the_deadlock_left_is_released_when_its_peer_crosses,
          test_a_one_way_block_still_parks,
          test_a_three_ticket_cycle_crosses_and_the_walk_ends)


if __name__ == "__main__":
    failed = 0
    for _fn in _TEETH:
        try:
            _fn()
            print(f"PASS {_fn.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_fn.__name__}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
