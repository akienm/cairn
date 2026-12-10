"""Proof for ticket 3ce80846870f — a verdict whose instrument produced no reading refuses and never
fails the ticket, and a command that does not parse is refused at the chart.

Measured 2026-12-09: a3ac9282bdfa went from PROVEME to FIXME on 'TIMEOUT, not disagreement' (a 611 s
run against a 600 s bound); 386108baad6e went to FIXME when its instrument '... --seal (fold in place)
after the hollow run ...' exited 2 on a bash syntax error and the verdict read that as a disagreement.

Tooth 1 runs the chart gate's verdict stage over the scratch world the never-ran proof builds (a
scratch tickets store, scratch roots and packets, a spy participant, an injected runner so no
instrument forks): a run past its bound and an instrument with no command that parses each refuse,
named by its own check, and leave the ticket at PROVEME; a disagreement still fails it into FIXME.
Tooth 2 asks extract_command and the chart's validate stage about a command bash cannot parse.

    bin/cairn test cairn/devices/codemother/machines/verdict/proofs/test_an_instrument_with_no_reading_refuses_and_never_fails.py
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
    "3ce80846870f": {
        "1": "test_an_instrument_with_no_reading_refuses_and_never_fails_the_ticket",
        "2": "test_a_command_that_does_not_parse_is_refused_at_the_chart",
    },
}

_TID = "3ce80846870f"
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
          "test_an_instrument_with_no_reading_refuses_and_never_fails.py")
_CRITERION = "python3 " + _PROOF
_VERDICT = "cairn/devices/codemother/machines/verdict/verdict.py"
# 386108baad6e's instrument as it was admitted at validate (measured 2026-12-09), over this proof
_UNPARSED = ("bin/cairn test " + _PROOF + " --seal (fold in place) after the hollow run "
             "over the reverted artifact.py")
_UNPARSED_PY = "python3 " + _PROOF + " --seal (fold in place) after the hollow run"
_TIMED_OUT = "every_instrument_finished_inside_its_bound"
_UNRUNNABLE = "every_instrument_carries_a_runnable_command"
_P = [{"what": "the not-run refusal", "why": "an instrument that never ran says nothing about its claim",
       "kind": "build", "fills": "a NOT RUN check",
       "uses": ["cairn/machines/ticket/ticket.py"], "writes_to": [_VERDICT],
       "why_now": "cda2dec497f1 went to FIXME on an exec refusal",
       "expect": "a not-run verdict refuses and the ticket stays put",
       "falsifier": "the ticket moves to FIXME on a not-run", "instrument": "true"}]


def _drafts(criterion: str = _CRITERION) -> dict:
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
                                   "instrument": criterion, "covers": [p["what"]]}],
                     "unknowns": [], "confidence": 0.85,
                     "provenance": prov("hypothesize_ref", "criteria", "unknowns")},
        "verdict": {"verdicts": [{"claim": "a not-run instrument never fails the ticket",
                                  "instrument": criterion, "outcome": "pass",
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
def _world(criterion: str = _CRITERION, stages=tuple(_STAGES)):
    import cairn.tools.base.ticket_file as tf
    tmp = scratch_dir("t3ce8-noreading-")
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
                                "chart": _drafts(criterion)}, indent=2) + "\n")
    tf.state_path(plan).write_text(json.dumps({"workflow_and_state": _WF, "node_class": "code-seam"},
                                              indent=2) + "\n")
    was = tf._TICKETS
    tf._TICKETS = store
    try:
        w = {"tmp": tmp, "plan": plan, "roots": roots, "packets": tmp / "packets", "spy": _Spy()}
        for stage in stages:  # chart it to validate, as a real voyage does
            got = _ask(w, stage)
            assert got.get("passed") is True, (stage, got)
        if tuple(stages) != tuple(_STAGES):
            yield w
            return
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
    return {"claim": "a not-run instrument never fails the ticket", "instrument": criterion,
            "runnable": True, "outcome": "pass", "expect_exit": 0, "run": run}


def _failing(entries) -> list[str]:
    from cairn.tools.gate import gate
    return [e["identity"] for e in entries if not gate.passed(e)]


def _refuses_in_place(w, got, check):
    assert got.get("accepted") is True and got.get("passed") is False, got
    assert got.get("not_run") is True, got
    assert got.get("check") == check, (check, got)
    assert [l.get("check") for l in got.get("lacks") or []] == [check], got
    st = _state(w)
    assert st["workflow_and_state"] == _AT_PROVEME, st
    assert not st.get("fixme"), st
    assert _verdicts(w) == [], _verdicts(w)
    assert [p for p in w["spy"].posts if p["verb"] == "deposit"] == [], w["spy"].posts


def test_an_instrument_with_no_reading_refuses_and_never_fails_the_ticket():
    from cairn.devices.codemother.machines.verdict import verdict as V
    checks = [k.check for k in (V.InstrumentNotRun, V.InstrumentTimedOut, V.InstrumentUnrunnable)]
    assert checks == ["every_instrument_ran", _TIMED_OUT, _UNRUNNABLE], checks
    with _world() as w:  # a run past its bound: TIMEOUT, not disagreement
        before = _state_path(w).read_bytes()
        late = dict(_run(None, tail="still running"), timed_out=True, seconds=1.5)
        got = _ask(w, "verdict", runner=_runner(late))
        _refuses_in_place(w, got, _TIMED_OUT)
        assert "TIMEOUT" in str(got.get("reason") or ""), got
        assert _state_path(w).read_bytes() == before, _state(w)
    was = V.extract_command
    with _world() as w:  # an instrument with no command that parses, read at the verdict
        before = _state_path(w).read_bytes()
        ran = []
        V.extract_command = lambda instrument, root=None: None  # noqa: E731
        try:
            got = _ask(w, "verdict", runner=lambda c, **k: ran.append(c) or _run(0))
        finally:
            V.extract_command = was
        _refuses_in_place(w, got, _UNRUNNABLE)
        assert ran == [], ran
        assert _state_path(w).read_bytes() == before, _state(w)
    with _world() as w:  # a disagreement still fails the ticket into FIXME, as before
        got = _ask(w, "verdict", runner=_runner(_run(1, tail="FAIL a tooth\n1 FAILED")))
        assert got.get("passed") is False and not got.get("not_run"), got
        assert "FIXME" in _state(w)["workflow_and_state"], _state(w)
    print("ok test_an_instrument_with_no_reading_refuses_and_never_fails_the_ticket")


def test_a_command_that_does_not_parse_is_refused_at_the_chart():
    from cairn.devices.codemother.machines.verdict import verdict as V
    root = str(_REPO_ROOT)
    assert V.extract_command(_UNPARSED, root) is None, _UNPARSED
    assert V.extract_command(_UNPARSED_PY, root) is None, _UNPARSED_PY
    assert V.extract_command("run `%s` and read it" % _UNPARSED_PY, root) is None
    # a command that parses is admitted exactly as before
    assert V.extract_command(_CRITERION, root) == _CRITERION
    assert V.extract_command("run `%s` and read it" % _CRITERION, root) == _CRITERION
    # bash -n never runs the command: a parseable command that would write a file writes nothing
    probe = scratch_dir("t3ce8-parse-") / "ran"
    try:
        cmd = "python3 -c 'open(%r, \"w\").write(\"x\")'" % str(probe)
        assert V.extract_command(cmd, root) == cmd, cmd
        assert not probe.exists(), probe
    finally:
        shutil.rmtree(probe.parent, ignore_errors=True)
    stages = tuple(s for s in _STAGES if s != "validate")
    with _world(_UNPARSED_PY, stages) as w:
        got = _ask(w, "validate")
        assert got.get("passed") is False, got
        assert "every_criterion_instrument_runs_on_the_sealer" in json.dumps(got), got
    with _world() as w:  # the parseable criterion passed validate inside _world
        assert _state(w)["workflow_and_state"] == _AT_PROVEME, _state(w)
    print("ok test_a_command_that_does_not_parse_is_refused_at_the_chart")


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
