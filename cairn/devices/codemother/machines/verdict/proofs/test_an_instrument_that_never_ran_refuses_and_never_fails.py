"""Proof for ticket 8a4914c8d4a1 — an instrument the verdict could not run refuses the verdict and
never fails the ticket (outline 9.4.11.1).

Measured 2026-12-08: cda2dec497f1 failed at PROVEME and went to FIXME on an exec refusal, "the
command was not run" (no bwrap on the host). The instrument never ran, so its exit 2 says nothing
about the claim; the verdict read it as a disagreement and the chart gate failed the ticket.

Tooth 1 reads hand-built readings through the verdict's own checks. Tooth 2 runs the chart gate's
verdict stage over the world ``chart_gate/proofs/test_the_verdict_gate_never_repoints_a_ticket_at_rest.py``
builds (a scratch tickets store, a fixture carrying THIS ticket's id so the claim check resolves,
scratch roots and packets, a spy participant, an injected runner so no instrument forks).

    bin/cairn test cairn/devices/codemother/machines/verdict/proofs/test_an_instrument_that_never_ran_refuses_and_never_fails.py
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
    "8a4914c8d4a1": {
        "1": "test_a_run_the_exec_refused_reads_not_run_never_disagreement",
        "2": "test_the_verdict_stage_refuses_a_not_run_and_never_fails_the_ticket",
    },
}

_TID = "8a4914c8d4a1"
_LIVE_STORE_CHARTER = _REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _LIVE_STORE_CHARTER.is_file():
    _LIVE_STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"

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
_AT_PROVEME = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME:waiting] -> PROVED"
_OWNING = "machines/fixture_gate/intention+why.json"
_STAGES = ["orient", "constrain", "survey", "decompose", "triage", "hypothesize", "validate"]
_PROOF = ("cairn/devices/codemother/machines/verdict/proofs/"
          "test_an_instrument_that_never_ran_refuses_and_never_fails.py")
_CRITERION = "python3 " + _PROOF
_VERDICT = "cairn/devices/codemother/machines/verdict/verdict.py"
_REFUSED = ("cairn test --exec: refused — the instance seal is not confirmed "
            "(indeterminate: bwrap is not installed); the command was not run")
_P = [{"what": "the not-run refusal", "why": "an instrument that never ran says nothing about its claim",
       "kind": "build", "fills": "a NOT RUN check",
       "uses": ["cairn/machines/ticket/ticket.py"], "writes_to": [_VERDICT],
       "why_now": "cda2dec497f1 went to FIXME on an exec refusal",
       "expect": "a not-run verdict refuses and the ticket stays put",
       "falsifier": "the ticket moves to FIXME on a not-run", "instrument": "true"}]


def _drafts() -> dict:
    prov = lambda ref, *ks: {ref: "floor", **{k: "claude" for k in ks}}  # noqa: E731
    p = _P[0]
    return {
        "orient": {"request": f"{_TID}: an instrument the verdict could not run refuses the verdict",
                   "intent": "a not-run instrument never fails the ticket", "scope": "one machine under codemother",
                   "confidence": 0.85, "provenance": {"intent": "claude", "scope": "claude"}},
        "constrain": {"constraints": [{"text": "the refusal stays loud",
                                       "source": "cairn/devices/cairn/requirements/03-ticket.md",
                                       "kind": "law"}],
                      "bounds": {"in": ["cairn/devices/codemother/machines/verdict/"],
                                 "out": ["the tester"]},
                      "unknowns": [], "confidence": 0.85,
                      "provenance": {"intent_ref": "floor", "bounds": "claude"}},
        "survey": {"sought": ["the verdict checks"],
                   "holdings": [{"what": "Ticket", "address": "cairn/machines/ticket/ticket.py"}],
                   "absences": [{"what": "a NOT RUN check",
                                 "measure": "verdict.py reads exit 2 as a disagreement"}],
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
        "validate": {"criteria": [{"claim": "a not-run instrument never fails the ticket",
                                   "instrument": _CRITERION, "covers": [p["what"]]}],
                     "unknowns": [], "confidence": 0.85,
                     "provenance": prov("hypothesize_ref", "criteria", "unknowns")},
        "verdict": {"verdicts": [{"claim": "a not-run instrument never fails the ticket",
                                  "instrument": _CRITERION, "outcome": "pass",
                                  "evidence": "the fixture's teeth",
                                  "discriminating_observation": "a not-run reads as a disagreement"}],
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
    tmp = scratch_dir("t8a49-notrun-")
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
        st = json.loads(tf.state_path(plan).read_text(encoding="utf-8"))
        st["workflow_and_state"] = _AT_PROVEME
        tf.state_path(plan).write_text(json.dumps(st, indent=2) + "\n")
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


def _verdicts(w) -> list[Path]:
    return sorted(w["packets"].glob("verdict-*.json")) if w["packets"].is_dir() else []


def _run(exit_code, *, refused=None, tail="") -> dict:
    run = {"command": _CRITERION, "exit": exit_code, "timed_out": False, "timeout_s": 600,
           "seconds": 0.0, "tail": tail, "fail_lines": []}
    if refused:
        run["seal_refused"] = refused
    return run


def _runner(record):
    def run(command, *, timeout_s=600, cwd=None):
        return dict(record, command=command, timeout_s=timeout_s)
    return run


def _reading(run) -> dict:
    return {"claim": "a not-run instrument never fails the ticket", "instrument": _CRITERION,
            "runnable": True, "outcome": "pass", "expect_exit": 0, "run": run}


def _failing(entries) -> list[str]:
    from cairn.tools.gate import gate
    return [e["identity"] for e in entries if not gate.passed(e)]


def test_a_run_the_exec_refused_reads_not_run_never_disagreement():
    from cairn.devices.codemother.machines.verdict import verdict as V
    from cairn.tools.chain.grammar import lacks_of
    was = V._on_windows
    try:
        for windows in (False, True):
            V._on_windows = lambda: windows  # noqa: E731
            got = V._observed_entries([_reading(_run(2, refused=_REFUSED, tail=_REFUSED))])
            assert _failing(got) == ["every_instrument_ran"], _failing(got)
            assert "every_reported_outcome_survives_its_re_run" not in [e["identity"] for e in got], got
            lack = lacks_of(got)[0]
            assert "NOT RUN" in lack and "the command was not run" in lack, lack
            assert ("wsl --install -d Ubuntu-26.04" in lack) is windows, (windows, lack)
        V._on_windows = lambda: False  # noqa: E731
        # an exit 2 that is not the exec's refusal stays a disagreement: only NOT RUN changes
        red = V._observed_entries([_reading(_run(2, tail="FAIL a tooth\n2 FAILED"))])
        assert _failing(red) == ["every_reported_outcome_survives_its_re_run"], _failing(red)
    finally:
        V._on_windows = was
    print("ok test_a_run_the_exec_refused_reads_not_run_never_disagreement")


def test_the_verdict_stage_refuses_a_not_run_and_never_fails_the_ticket():
    with _world() as w:
        before = _state_path(w).read_bytes()
        got = _ask(w, "verdict", runner=_runner(_run(2, refused=_REFUSED, tail=_REFUSED)))
        assert got.get("accepted") is True and got.get("passed") is False, got
        assert got.get("not_run") is True, got
        assert "NOT RUN" in str(got.get("reason") or ""), got
        assert _state_path(w).read_bytes() == before, _state(w)
        assert _state(w)["workflow_and_state"] == _AT_PROVEME, _state(w)
        assert _verdicts(w) == [], _verdicts(w)
        assert [p for p in w["spy"].posts if p["verb"] == "deposit"] == [], w["spy"].posts
    with _world() as w:
        # a real red still fails the ticket: the gate's failure path is untouched
        got = _ask(w, "verdict", runner=_runner(_run(1, tail="FAIL a tooth\n1 FAILED")))
        assert got.get("passed") is False and not got.get("not_run"), got
        assert "FIXME" in _state(w)["workflow_and_state"], _state(w)
    print("ok test_the_verdict_stage_refuses_a_not_run_and_never_fails_the_ticket")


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
