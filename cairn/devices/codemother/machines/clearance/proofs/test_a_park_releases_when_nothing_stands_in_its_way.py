"""Proof for ticket bf56adba7e32 — a park releases when nothing stands in its way any more.

Measured 2026-12-26: clearance parked 04545be8e035's BUILDME behind 22ed27bf2fa8 at 14:27, because
22ed's red-first proof stood sealed red in codemother. 22ed's land resealed that proof green at
14:30:26, after which transitions.red_first_in_the_way('04545be8e035') read [] — yet the park
stood, because ClearanceGate._release_parks waits only for each blocker to reach PROVED, and 22ed
could not reach PROVED while 0454's own fix was parked: a deadlock nothing in the gate could see.
The same day 617d9557e702's park (behind e294add8df87 since 2026-12-17) read [] with e294 at
FIXME. Hypothesis, not measured: a park behind a blocker later DROPPED never releases either —
the gap ea4f2ecc350b closed inside red_first_in_the_way itself.

So a park releases on the gate's own predicate, red_first_in_the_way(parked), not on a proxy for it:

  1. a park behind Y releases on the next settle once Y's red-first proof seals green, with Y
     still short of PROVED: X crosses into BUILDME, its asker hears the crossing, the park is gone;
  2. a park behind Y releases on the next settle once Y is DROPPED;
  3. while Y's red-first still stands red and Y is neither PROVED nor DROPPED, the park stays and
     X's cursor does not move.

The scratch world is the one 6e39b0ae47eb's proof builds (copied here, RULE-1-local): a repo whose
component ``comp`` is X's owner and holds Y's red-first proof, and a commons holding X and Y.
``clearance.clear`` is patched to return each boat's next workflow, so what is measured is the
gate's release, not the door's judgement.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_a_park_releases_when_nothing_stands_in_its_way.py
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
    "bf56adba7e32": {
        "1": "test_a_park_releases_when_the_blockers_red_first_seals_green",
        "2": "test_a_park_releases_when_the_blocker_is_dropped",
        "3": "test_a_park_holds_while_the_red_first_still_stands",
    },
}

_DOTTED = "cairn.devices.codemother.machines.clearance"
_CHARTER = "intention" + "+why.json"
_X, _Y = "0e39b0ae47e1", "0e39b0ae47e2"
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


@contextmanager
def _world(*, y_at: str = "BUILDME", proves: str = _Y, red_in: str = "comp"):
    """X at TICKETME owned by (and writing) comp; Y at ``y_at`` owned by other; a proof in
    ``red_in`` whose PROVES names ``proves``, sealed red. Yields the world's dict."""
    from cairn.tools.base import ticket_file
    from cairn.tools.scratch import scratch
    clearance = importlib.import_module(_DOTTED + ".clearance")
    handed: list[dict] = []
    nexts = {}

    def recording_clear(workflow, to, **kw):
        handed.append({"workflow": workflow, "to": to, **kw})
        return nexts[kw.get("boat_id")]()

    t = Path(scratch.scratch_dir("testing-bf56adba7e32-release-"))
    repo, commons, inst = t / "repo", t / "commons", t / "instance"
    for comp in ("comp", "other"):
        _write(repo / comp / _CHARTER, "{}\n")
    _write(repo / "comp" / "code.py", "X = 1\n")
    _write(repo / "comp" / "proofs" / "test_x.py", 'PROVES = {"%s": {"1": "test_one"}}\n' % _X)
    _write(repo / red_in / "proofs" / "test_red_first.py", 'PROVES = {"%s": {"1": "test_one"}}\n' % proves)
    _write(repo / red_in / "validations" / "test_red_first.json", json.dumps(
        [{"verdict": "green", "date": "2026-12-15T00:00:00"},
         {"verdict": "red", "date": "2026-12-16T00:00:00"}], indent=2) + "\n")
    (commons / "tickets").mkdir(parents=True)
    shutil.copy(_STORE_CHARTER, commons / "tickets" / _STORE_CHARTER.name)
    _plan(commons, _X, "comp", "TICKETME", ["comp/code.py"])
    _plan(commons, _Y, "other", y_at, ["other/" + _CHARTER])
    nexts[_X] = lambda: _next(_here(_cursor(commons, _X)))
    nexts[_Y] = lambda: _next(_here(_cursor(commons, _Y)))
    old_trace = os.environ.get("CAIRN_LB_TRACE_ROOT")
    os.environ["CAIRN_LB_TRACE_ROOT"] = str(t / "traces")
    real_clear, real_tickets = clearance.clear, ticket_file._TICKETS
    clearance.clear = recording_clear
    ticket_file._TICKETS = commons / "tickets"
    try:
        yield {"repo": repo, "commons": commons, "instance": inst, "handed": handed,
               "park": inst / "devices" / "codemother" / "0" / "machines" / "clearance" / "parked" / f"{_X}.json"}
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


def _seal(w, verdict: str) -> None:
    v = w["repo"] / "comp" / "validations" / "test_red_first.json"
    seals = json.loads(v.read_text())
    seals.append({"verdict": verdict, "date": "2026-12-26T14:30:26"})
    _write(v, json.dumps(seals, indent=2) + "\n")


def _parked_then_settled(w, change) -> tuple:
    gate_mod, gate, heard = _gate(w)
    _ask(gate_mod, gate, _X, "env-x")
    assert w["park"].is_file(), f"X was not parked behind Y's red-first: {heard.posts}"
    change(w)
    _ask(gate_mod, gate, "000000000000", "env-z")
    return heard


def test_a_park_releases_when_the_blockers_red_first_seals_green():
    with _world() as w:
        heard = _parked_then_settled(w, lambda w: _seal(w, "green"))
        assert _here(_cursor(w["commons"], _Y)) == "BUILDME", "Y moved; the tooth means Y short of PROVED"
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", (
            f"Y's red-first sealed green and nothing stands in X's way, yet X stayed parked: "
            f"{_cursor(w['commons'], _X)}")
        assert [r for r in _replies(heard, "env-x") if r.get("workflow") == _next("TICKETME")], (
            f"X's asker did not hear the crossing: {heard.posts}")
        assert not w["park"].exists(), "the park file outlived its crossing"


def test_a_park_releases_when_the_blocker_is_dropped():
    def drop(w):
        p = w["commons"] / "tickets" / f"{_Y}-the-fixture.json"
        doc = json.loads(p.read_text())
        doc["workflow_and_state"] = "code-seam@v2: " + " -> ".join(_PATH) + " -> [DROPPED]"
        _write(p, json.dumps(doc, indent=2) + "\n")
    with _world() as w:
        _parked_then_settled(w, drop)
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", (
            f"Y is DROPPED and nothing stands in X's way, yet X stayed parked: {_cursor(w['commons'], _X)}")
        assert not w["park"].exists(), "the park file outlived its crossing"


def test_a_park_holds_while_the_red_first_still_stands():
    with _world() as w:
        _parked_then_settled(w, lambda w: _seal(w, "red"))
        assert w["park"].is_file(), "the park was released while Y's red-first still stands"
        assert _here(_cursor(w["commons"], _X)) == "TICKETME", "X crossed while Y's red-first stood"


_TEETH = (test_a_park_releases_when_the_blockers_red_first_seals_green,
          test_a_park_releases_when_the_blocker_is_dropped,
          test_a_park_holds_while_the_red_first_still_stands)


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
