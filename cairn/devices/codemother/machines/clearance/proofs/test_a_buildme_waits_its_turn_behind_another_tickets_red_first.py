"""Proof for ticket 6e39b0ae47eb — a BUILDME waits its turn behind another ticket's red-first proof.

Measured 2026-12-16: b346504188e2 built, sealed and hollow-sealed, then its PROVED crossing was
refused, because 1ca434d1d73e's deliberate red-first proof stood sealed red in a component b346
writes. The block surfaced only after the second ticket had spent its whole build. Outline 19.8
(Akien, open-a7512c680eee): a busy gate queues, it does not refuse. So clearance, asked to cross a
ticket into BUILDME while such a proof stands, parks the ask durably and crosses it in turn.

  1. in a fixture repo and commons, transitions.red_first_in_the_way(X) names component C, the
     red proof and ticket Y when C (written by X) holds a proof sealed red whose PROVES names Y
     at BUILDME; it names nothing when Y is PROVED, when the proof's PROVES names X, or when the
     red stands in a component X does not write;
  2. clearance asked to cross X into BUILDME while Y's red-first stands replies queued:true with
     behind:[Y], X's cursor is unmoved, nothing is refused, and the park file stands;
  3. when Y's PROVED crossing settles at clearance, X's parked BUILDME crosses in turn, X's asker
     gets the crossing's reply (reply_to X's own envelope), and the park file is gone;
  5. a park written by one gate instance survives it: a fresh gate over the same instance root
     leaves the park while Y is not PROVED, and once Y is PROVED crosses X on its first settle
     and deletes the park file.

(Outcome 4, sail.py reading the queued reply, is proven in cc's own proofs:
cairn/devices/cc/proofs/test_a_queued_clearance_is_not_a_refusal.py — RULE 1.)

Every tooth runs in a scratch world from the scratch door: a repo whose component ``comp`` is X's
owner and holds Y's red-first proof sealed red, a component ``other`` X does not write, and a
commons holding X and Y. The gates run over that world's instance root, never the live parked/
directory, and ``clearance.clear`` is patched on its module to return each boat's next workflow,
so what is measured is the gate's queueing, not the door's judgement.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_a_buildme_waits_its_turn_behind_another_tickets_red_first.py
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
    "6e39b0ae47eb": {
        "1": "test_the_red_first_in_the_way_is_named_only_where_it_blocks",
        "2": "test_a_blocked_buildme_is_queued_not_refused",
        "3": "test_the_parked_buildme_crosses_when_the_blocker_is_proved",
        "5": "test_a_park_survives_its_gate",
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

    t = Path(scratch.scratch_dir("testing-6e39b0ae47eb-red-first-"))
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


def test_the_red_first_in_the_way_is_named_only_where_it_blocks():
    from cairn.tools.base import transitions
    with _world() as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["commons"] / "tickets")
        assert len(got) == 1, f"one red-first stands in comp, named {len(got)}: {got}"
        one = got[0]
        assert one["ticket"] == _Y and Path(one["component"]).name == "comp" \
            and Path(one["proof"]).name == "test_red_first.py", f"the wrong entry: {one}"
    with _world(y_at="PROVED") as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["commons"] / "tickets")
        assert got == [], f"Y is PROVED, yet its red is named: {got}"
    with _world(proves=_X) as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["commons"] / "tickets")
        assert got == [], f"X's own red proof was named as another ticket's: {got}"
    with _world(red_in="other") as w:
        got = transitions.red_first_in_the_way(_X, repo=w["repo"], tickets_dir=w["commons"] / "tickets")
        assert got == [], f"a red in a component X does not write was named: {got}"


def test_a_blocked_buildme_is_queued_not_refused():
    with _world() as w:
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _X, "env-x")
        said = _replies(heard, "env-x")
        assert len(said) == 1, f"X's asker heard {len(said)} replies: {heard.posts}"
        r = said[0]
        assert r.get("accepted") is True and r.get("queued") is True and r.get("behind") == [_Y], (
            f"the blocked BUILDME was not answered queued behind {_Y}: {r}")
        assert "refusal" not in r, f"the queued answer carries a refusal: {r}"
        assert _here(_cursor(w["commons"], _X)) == "TICKETME", f"X's cursor moved: {_cursor(w['commons'], _X)}"
        assert not [h for h in w["handed"] if h.get("boat_id") == _X], "clearance.clear was asked for X"
        assert w["park"].is_file(), f"no park file at {w['park']}"
        park = json.loads(w["park"].read_text())
        assert park.get("ticket") == _X and park.get("behind") == [_Y] and park.get("sender") == "CC" \
            and park.get("envelope_id") == "env-x", f"the park does not carry the ask: {park}"


def test_the_parked_buildme_crosses_when_the_blocker_is_proved():
    with _world(y_at="PROVEME") as w:
        gate_mod, gate, heard = _gate(w)
        _ask(gate_mod, gate, _X, "env-x")
        assert w["park"].is_file(), "X was not parked behind Y's red-first"
        _ask(gate_mod, gate, _Y, "env-y")
        assert _here(_cursor(w["commons"], _Y)) == "PROVED", f"Y did not cross: {_replies(heard, 'env-y')}"
        said = _replies(heard, "env-x")
        assert len(said) == 2, f"X's asker heard {len(said)} replies, not queued then crossed: {said}"
        r = said[1]
        assert r.get("accepted") is True and not r.get("queued") and r.get("workflow") == _next("TICKETME"), (
            f"X's parked BUILDME did not cross in turn: {r}")
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", f"X's cursor: {_cursor(w['commons'], _X)}"
        assert not w["park"].exists(), "the park file outlived its crossing"


def test_a_park_survives_its_gate():
    with _world() as w:
        gate_mod, first, heard = _gate(w)
        _ask(gate_mod, first, _X, "env-x")
        assert w["park"].is_file(), "X was not parked"
        del first
        _, fresh, heard2 = _gate(w)
        _ask(gate_mod, fresh, "000000000000", "env-z1")
        assert w["park"].is_file(), "the park was dropped while Y is not PROVED"
        assert _here(_cursor(w["commons"], _X)) == "TICKETME", "X crossed while Y's red-first stood"
        _plan(w["commons"], _Y, "other", "PROVED", ["other/" + _CHARTER])
        _ask(gate_mod, fresh, "000000000000", "env-z2")
        assert _here(_cursor(w["commons"], _X)) == "BUILDME", (
            f"the fresh gate did not cross the park on its first settle after Y reached PROVED: "
            f"{heard2.posts}")
        assert [r for r in _replies(heard2, "env-x") if r.get("workflow") == _next("TICKETME")], (
            f"X's asker did not get the crossing's reply: {heard2.posts}")
        assert not w["park"].exists(), "the park file outlived its crossing"


_TEETH = (test_the_red_first_in_the_way_is_named_only_where_it_blocks,
          test_a_blocked_buildme_is_queued_not_refused,
          test_the_parked_buildme_crosses_when_the_blocker_is_proved,
          test_a_park_survives_its_gate)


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
