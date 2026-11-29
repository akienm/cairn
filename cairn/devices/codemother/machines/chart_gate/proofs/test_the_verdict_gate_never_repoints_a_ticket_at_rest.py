"""Proof for ticket 781a1a3b80ce — the verdict gate never repoints a ticket that has come to rest.

Measured 2026-11-29: 3f544e08a783 crossed PROVED at 04:02:53 resting on verdict 98becbc9a7f6; at
04:38:29 the verdict gate berthed 18d3b73ab670 for it, and ``_run``'s ``ticket.berthed`` repointed
``chart_claim.verdict_berth`` to it. A ticket at rest takes no verdict: one already at a terminal is
refused before any instrument runs, and one that comes to rest during the run keeps the verdict it
rests on.

The world is the one ``test_the_stage_gates_chart_a_ticket.py`` builds (a scratch tickets store
with the live store charter, a fixture whose id is THIS ticket's own so the stage doors' claim check
resolves, scratch roots and packets, a spy participant, an injected runner so no instrument forks).

    python3 cairn/devices/codemother/machines/chart_gate/proofs/test_the_verdict_gate_never_repoints_a_ticket_at_rest.py
"""

from __future__ import annotations

import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "781a1a3b80ce": {
        "1": "test_a_verdict_for_a_ticket_at_rest_runs_nothing_and_writes_nothing",
        "2": "test_a_ticket_that_comes_to_rest_during_its_verdict_keeps_its_berth",
        "3": "test_a_verdict_for_a_ticket_not_at_rest_berths_and_repoints_as_before",
    },
}

_TID = "781a1a3b80ce"
_LIVE_STORE_CHARTER = _REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _LIVE_STORE_CHARTER.is_file():
    _LIVE_STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"

# hollow runs this proof in a worktree with no CairnCommons beside it: the class table and the
# chart doors' claim check then read the home checkout, for this process only (as the model does).
if not (_REPO_ROOT.parent / "CairnCommons").is_dir():
    from cairn.tools.base import transitions as _transitions
    _transitions._NODE_CLASSES = _LIVE_STORE_CHARTER.parents[1] / "node_classes"
    for _fn in (_transitions.emit, _transitions.load_class_def):
        for _k in ("node_class_root", "root"):
            if _k in (_fn.__kwdefaults__ or {}):
                _fn.__kwdefaults__[_k] = _LIVE_STORE_CHARTER.parents[1] / "node_classes"
    from cairn.tools.chain import grammar as _grammar
    _grammar.ticket_path.__defaults__ = (_grammar.CAIRN_ROOT, str(_LIVE_STORE_CHARTER.parent))

_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_AT_REST = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]"
_OWNING = "machines/fixture_gate/intention+why.json"
_STAGES = ["orient", "constrain", "survey", "decompose", "triage", "hypothesize", "validate"]
_PROOF = "cairn/devices/codemother/machines/chart_gate/proofs/test_the_verdict_gate_never_repoints_a_ticket_at_rest.py"
_CRITERION = "python3 " + _PROOF
_GATE = "cairn/devices/codemother/machines/chart_gate/gate.py"
_OLD = "/nowhere/verdict-the-one-it-rests-on.json"
_P = [{"what": "the at-rest refusal", "why": "a ticket at rest takes no verdict", "kind": "build",
       "fills": "a verdict gate that reads the cursor", "uses": ["cairn/machines/ticket/ticket.py"],
       "writes_to": [_GATE], "why_now": "a stray verdict repointed a PROVED ticket",
       "expect": "no verdict is taken at rest", "falsifier": "verdict_berth moves after PROVED",
       "instrument": "true"}]


def _drafts() -> dict:
    prov = lambda ref, *ks: {ref: "floor", **{k: "claude" for k in ks}}  # noqa: E731
    p = _P[0]
    return {
        "orient": {"request": f"{_TID}: the verdict gate never repoints a ticket that has come to rest",
                   "intent": "a ticket at rest takes no verdict", "scope": "one machine under codemother",
                   "confidence": 0.85, "provenance": {"intent": "claude", "scope": "claude"}},
        "constrain": {"constraints": [{"text": "the ticket sends only its fileref",
                                       "source": "cairn/devices/cairn/requirements/03-ticket.md",
                                       "kind": "law"}],
                      "bounds": {"in": ["cairn/devices/codemother/machines/chart_gate/"],
                                 "out": ["the stage doors"]},
                      "unknowns": [], "confidence": 0.85,
                      "provenance": {"intent_ref": "floor", "bounds": "claude"}},
        "survey": {"sought": ["the ticket class"],
                   "holdings": [{"what": "Ticket", "address": "cairn/machines/ticket/ticket.py"}],
                   "absences": [{"what": "a verdict gate that reads the cursor",
                                 "measure": "gate.py _run berths whatever the cursor reads"}],
                   "unknowns": [], "confidence": 0.85,
                   "provenance": prov("constrain_ref", "sought", "holdings", "absences", "unknowns")},
        "decompose": {"sub_problems": [{k: p[k] for k in ("what", "why", "kind", "fills", "uses",
                                                          "writes_to")}],
                      "unknowns": [], "confidence": 0.85,
                      "provenance": prov("survey_ref", "sub_problems", "unknowns")},
        "triage": {"order": [{"what": p["what"], "why_now": p["why_now"]}],
                   "unknowns": [], "confidence": 0.85,
                   "provenance": prov("decompose_ref", "order", "unknowns")},
        "hypothesize": {"hypotheses": [{"piece": p["what"], "expect": p["expect"],
                                        "falsifier": p["falsifier"], "instrument": p["instrument"]}],
                        "unknowns": [], "confidence": 0.85,
                        "provenance": prov("triage_ref", "hypotheses", "unknowns")},
        "validate": {"criteria": [{"claim": "a ticket at rest takes no verdict",
                                   "instrument": _CRITERION, "covers": [p["what"]]}],
                     "unknowns": [], "confidence": 0.85,
                     "provenance": prov("hypothesize_ref", "criteria", "unknowns")},
        "verdict": {"verdicts": [{"claim": "a ticket at rest takes no verdict",
                                  "instrument": _CRITERION, "outcome": "pass",
                                  "evidence": "the fixture's teeth",
                                  "discriminating_observation": "a stray verdict repoints"}],
                    "dispositions": [{"piece": p["what"], "expect": p["expect"],
                                      "disposition": "confirmed", "by": "the draft says so"}]},
    }


class _Spy:
    def __init__(self):
        self.requests: list[dict] = []
        self.posts: list[dict] = []

    def request(self, *, to, channel="personal", why, verb="", body=None, timeout=30.0):
        self.requests.append({"to": to, "verb": verb, "body": body})
        return {"body": {"accepted": True, "passed": True}}

    def post(self, *, to, channel="personal", why, verb="", body=None, reply_to=None):
        self.posts.append({"to": to, "verb": verb, "body": body})
        return {"id": f"post-{len(self.posts)}"}


@contextmanager
def _world():
    import cairn.tools.base.ticket_file as tf
    tmp = scratch_dir("t781a-rest-")
    store = tmp / "tickets"
    store.mkdir()
    shutil.copy(_LIVE_STORE_CHARTER, store / "_charter+why.json")
    roots = {k: tmp / k for k in ("repo", "commons", "instance")}
    for p in roots.values():
        p.mkdir()
    owning = roots["repo"] / _OWNING
    owning.parent.mkdir(parents=True)
    owning.write_text("{}\n")
    plan = store / f"{_TID}-a-fixture-ticket.json"
    plan.write_text(json.dumps({"id": _TID, "title": "a fixture ticket", "owning_intention": _OWNING,
                                "chart": _drafts()}, indent=2) + "\n")
    tf.state_path(plan).write_text(json.dumps({"workflow_and_state": _WF, "node_class": "code-seam"},
                                              indent=2) + "\n")
    was = tf._TICKETS
    tf._TICKETS = store
    try:
        w = {"tmp": tmp, "plan": plan, "roots": roots, "packets": tmp / "packets", "spy": _Spy()}
        for stage in _STAGES:  # chart it to validate, as a real voyage does
            got = _ask(w, stage)
            assert got.get("passed") is True, (stage, got)
        w["spy"].posts.clear()
        yield w
    finally:
        tf._TICKETS = was
        shutil.rmtree(tmp, ignore_errors=True)


def _ask(w, stage, runner=None):
    from cairn.devices.codemother.machines.chart_gate.gate import StageGate
    gate = StageGate(stage, participant=w["spy"], roots=w["roots"], packets_dir=w["packets"],
                     runner=runner)
    return gate.queueme({"sender": "fixture", "id": "e" * 32, "body": {"fileref": str(w["plan"])}})


def _state_path(w) -> Path:
    import cairn.tools.base.ticket_file as tf
    return tf.state_path(w["plan"])


def _state(w) -> dict:
    return json.loads(_state_path(w).read_text(encoding="utf-8"))


def _set(w, **fields) -> None:
    st = _state(w)
    for k, v in fields.items():
        if k == "verdict_berth":
            st.setdefault("chart_claim", {})["verdict_berth"] = v
        else:
            st[k] = v
    _state_path(w).write_text(json.dumps(st, indent=2) + "\n")


def _verdicts(w) -> list[Path]:
    return sorted(w["packets"].glob("verdict-*.json")) if w["packets"].is_dir() else []


def _runner(ran: list[str], on_first=None):
    def run(command, *, timeout_s=600, cwd=None):
        ran.append(command)
        if on_first is not None and len(ran) == 1:
            on_first()
        return {"command": command, "exit": 0, "timed_out": False, "timeout_s": timeout_s,
                "seconds": 0.0, "tail": "fixture exit 0"}
    return run


def test_a_verdict_for_a_ticket_at_rest_runs_nothing_and_writes_nothing():
    with _world() as w:
        _set(w, workflow_and_state=_AT_REST, verdict_berth=_OLD)
        before = _state_path(w).read_bytes()
        ran: list[str] = []
        got = _ask(w, "verdict", runner=_runner(ran))
        assert ran == [], f"an instrument ran for a ticket at rest: {ran}"
        assert _verdicts(w) == [], _verdicts(w)
        assert _state_path(w).read_bytes() == before, _state(w)
        assert got.get("accepted") is True and got.get("passed") is False, got
        assert "PROVED" in str(got.get("reason") or ""), got
        assert [p for p in w["spy"].posts if p["verb"] == "deposit"] == [], w["spy"].posts
    print("ok test_a_verdict_for_a_ticket_at_rest_runs_nothing_and_writes_nothing")


def test_a_ticket_that_comes_to_rest_during_its_verdict_keeps_its_berth():
    with _world() as w:
        _set(w, verdict_berth=_OLD)
        ran: list[str] = []
        got = _ask(w, "verdict", runner=_runner(ran, on_first=lambda: _set(w, workflow_and_state=_AT_REST)))
        assert ran, "the verdict ran no instrument, so the ticket never came to rest mid-run"
        st = _state(w)
        assert st["chart_claim"].get("verdict_berth") == _OLD, st["chart_claim"]
        assert st.get("workflow_and_state") == _AT_REST and not st.get("fixme"), st
        assert got.get("accepted") is True and got.get("passed") is False and got.get("stale") is True, got
        assert "PROVED" in str(got.get("reason") or ""), got
        made = _verdicts(w)
        assert len(made) == 1 and got.get("berth") == str(made[0]), (made, got)
        assert [p for p in w["spy"].posts if p["verb"] == "deposit"] == [], w["spy"].posts
    print("ok test_a_ticket_that_comes_to_rest_during_its_verdict_keeps_its_berth")


def test_a_verdict_for_a_ticket_not_at_rest_berths_and_repoints_as_before():
    with _world() as w:
        _set(w, verdict_berth=_OLD)
        ran: list[str] = []
        got = _ask(w, "verdict", runner=_runner(ran))
        assert got.get("passed") is True and not got.get("stale"), got
        assert _state(w)["chart_claim"].get("verdict_berth") == got["berth"] != _OLD, _state(w)
        assert [p["body"] for p in w["spy"].posts if p["verb"] == "deposit"] == [{"berth": got["berth"]}]
    print("ok test_a_verdict_for_a_ticket_not_at_rest_berths_and_repoints_as_before")


def main() -> int:
    failed = 0
    for name in dict.fromkeys(t for teeth in PROVES.values() for t in teeth.values()):
        try:
            globals()[name]()
        except Exception as exc:  # noqa: BLE001 — a proof reports every tooth
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print("PASS" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
