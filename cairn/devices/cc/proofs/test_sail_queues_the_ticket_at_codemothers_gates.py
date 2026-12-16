"""Proof for ticket 91a27edfdd81 — CC charts, crosses and closes a ticket through the ticket machine.

Outline 9.6 and 3.3.4.3 (Akien 2026-11-10, Q#80/Q#81): a ticket crosses a gate by sending its
fileref to codemother's ``machines/<gate>/queueme``. cairn/devices/cc/scripts/sail.py is CC's hand
on that, and it must reach CodeMother only over the bus (RULE 1).

Every tooth runs in a scratch world: a tempdir tickets store (the live store charter copied in,
one fixture plan and state, ``ticket_file._TICKETS`` pointed at it), and a recording bus behind
sail's REAL ``Asker``, so the sender the gate would see is the one sail stamps. The script is
loaded by path inside each tooth, never at import: a hollow reading takes it away.

    python3 cairn/devices/cc/proofs/test_sail_queues_the_ticket_at_codemothers_gates.py   # exit 0 = green
"""

from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import sys
from cairn.tools.scratch.scratch import scratch_dir
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "76781996de94": {"1": "test_a_chartless_verdict_drafts_nothing_and_says_proved_does_not_ask"},
    "133942e8e610": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "91a27edfdd81": {
        "1": "test_sail_imports_no_device_and_the_old_helpers_are_gone",
        "2": "test_draft_writes_each_stage_without_claim_or_refs",
        "3": "test_chart_queues_each_stage_in_order_from_cc_and_stops_at_a_fail",
        "4": "test_cross_with_no_target_queues_at_clearance",
        "5": "test_cross_by_name_is_a_back_edge_or_a_disposition_only",
        "6": "test_verdict_drafts_every_criterion_and_queues_at_the_verdict_gate",
        "7": "test_close_and_prove_cross_only_at_the_clearance_gate",
    },
    "9ffa5a154a7d": {
        "1": "test_a_refused_cross_raises_into_the_scratch_world_only",
    },
    # The fixture writes LF on every box (newline="\n"), so these two run on Windows too.
    "d86b4e5ae614": {
        "1": "test_verdict_reads_the_commons_copy_when_the_recorded_berth_is_absent",
        "2": "test_verdict_reads_the_commons_copy_when_the_recorded_berth_is_absent",
    },
    "1e99a571dd6d": {
        "1": "test_verdict_reads_the_commons_copy_of_a_berth_recorded_on_windows",
        "2": "test_verdict_reads_the_commons_copy_of_a_berth_recorded_on_windows",
    },
    "44347787f7d3": {
        "1": "test_draft_writes_each_stage_without_claim_or_refs",
        "2": "test_verdict_drafts_every_criterion_and_queues_at_the_verdict_gate",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
# ticket 133942e8e610 adds what the shared reader (cairn/tools/proof_reads) found undeclared.
SCANS = ["cairn/devices/cc/scripts/sail.py", "cairn/devices/cc/scripts/close.sh", "cairn/devices/cc/scripts/prove.sh"]

_SCRIPTS = _REPO_ROOT / "cairn" / "devices" / "cc" / "scripts"
_SAIL = _SCRIPTS / "sail.py"
_TID = "fixture91a2a"
_CHART = ["orient", "constrain", "survey", "decompose", "triage", "hypothesize", "validate"]
_LIVE_STORE_CHARTER = (_REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json")
if not _LIVE_STORE_CHARTER.is_file():
    _LIVE_STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"

# hollow runs this proof in a worktree with no CairnCommons beside it, where transitions'
# repo-relative class table points at nothing (memory: hollow-worktree-has-no-commons-beside):
# with no sibling, the class-table defaults read the home checkout, for this process only.
if not (_REPO_ROOT.parent / "CairnCommons").is_dir():
    from cairn.tools.base import transitions as _transitions
    _transitions._NODE_CLASSES = _LIVE_STORE_CHARTER.parents[1] / "node_classes"
    for _fn in (_transitions.emit, _transitions.load_class_def):
        for _k in ("node_class_root", "root"):
            if _k in (_fn.__kwdefaults__ or {}):
                _fn.__kwdefaults__[_k] = _LIVE_STORE_CHARTER.parents[1] / "node_classes"


def _sail():
    spec = importlib.util.spec_from_file_location("cc_sail_under_proof", _SAIL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Bus:
    """A recording bus: every request and post, as the wire would carry it; scripted replies."""

    def __init__(self, replies=None):
        self.requests: list[dict] = []
        self.posts: list[dict] = []
        self._replies = list(replies or [])

    def request(self, **kw):
        self.requests.append(kw)
        return self._replies.pop(0) if self._replies else {"body": {"accepted": True}}

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"post-{len(self.posts)}"}


def _wf(cursor: str) -> str:
    steps = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]
    return "code-seam@v2: " + " -> ".join(f"[{s}]" if s == cursor else s for s in steps)


@contextmanager
def _world(cursor: str = "TICKETME", plan_extra: dict | None = None):
    import cairn.tools.base.ticket_file as tf
    tmp = scratch_dir("t5-sail-")
    store = tmp / "tickets"
    store.mkdir()
    shutil.copy(_LIVE_STORE_CHARTER, store / "_charter+why.json")
    plan = store / f"{_TID}-a-fixture-ticket.json"
    plan.write_text(json.dumps({"id": _TID, "title": "a fixture ticket",
                                "owning_intention": "cairn/devices/cc/intention+why.json",
                                **(plan_extra or {})}, indent=2) + "\n", newline="\n")
    tf.state_path(plan).write_text(json.dumps({"workflow_and_state": _wf(cursor),
                                               "node_class": "code-seam"}, indent=2) + "\n", newline="\n")
    # Every Ticket sail.py builds files its trail in this world (9ffa5a154a7d): sail.py builds
    # them with no roots, so the class carries the world's for its life.
    from cairn.machines.ticket.ticket import Ticket
    roots = {k: tmp / k for k in ("repo", "commons", "instance")}
    was = tf._TICKETS
    tf._TICKETS = store
    Ticket._diagnostic_roots = roots
    try:
        yield {"tmp": tmp, "store": store, "plan": plan, "roots": roots}
    finally:
        del Ticket._diagnostic_roots
        tf._TICKETS = was
        shutil.rmtree(tmp, ignore_errors=True)


def _spec() -> dict:
    piece = {"what": "p1", "why": "w", "kind": "build", "fills": "f", "uses": ["u.py"],
             "writes_to": ["u.py"], "why_now": "now", "expect": "e", "falsifier": "x",
             "instrument": "bin/cairn test a/proofs/test_p.py"}
    return {"ticket": _TID, "request": "R", "intent": "I", "scope": "S", "unknowns": ["U"],
            "constraints": [{"text": "c", "source": "CLAUDE.md", "kind": "law"}],
            "bounds": {"in": ["u.py"], "out": ["v.py"]}, "sought": ["s"],
            "holdings": [{"what": "h", "address": "u.py"}],
            "absences": [{"what": "a", "measure": "m"}], "pieces": [piece],
            "criteria": [{"claim": "C1", "instrument": "bin/cairn test a/proofs/test_p.py",
                          "timeout_s": 60}]}


def _plan(w) -> dict:
    return json.loads(w["plan"].read_text(encoding="utf-8"))


def _files(w) -> dict:
    return {p.name: p.read_bytes() for p in w["store"].iterdir() if p.is_file()}


def _quiet():
    said: list[str] = []
    return said, said.append


def test_sail_imports_no_device_and_the_old_helpers_are_gone():
    assert _SAIL.is_file(), f"{_SAIL} is absent"
    reaches = []
    for node in ast.walk(ast.parse(_SAIL.read_text(encoding="utf-8"))):
        names = ([node.module] if isinstance(node, ast.ImportFrom) and node.module
                 else [a.name for a in node.names] if isinstance(node, ast.Import) else [])
        reaches += [n for n in names if n.split(".")[:2] == ["cairn", "devices"]]
    assert reaches == [], f"sail.py imports another device: {reaches}"
    left = [n for n in ("cross.py", "chart_ticket.py", "verdict_ticket.py")
            if (_SCRIPTS / n).exists()]
    assert left == [], f"the old helpers still stand: {left}"


def test_draft_writes_each_stage_without_claim_or_refs():
    sail = _sail()
    with _world() as w:
        said, out = _quiet()
        assert sail.draft(_TID, _spec(), tickets_dir=w["store"], out=out) == 0
        chart = _plan(w).get("chart") or {}
        assert sorted(chart) == sorted(_CHART), sorted(chart)
        for stage, packet in chart.items():
            bad = [k for k in packet if k == "ticket" or k.endswith("_ref")]
            assert bad == [], f"chart.{stage} carries {bad}: the gate fills those"
        assert chart["orient"]["request"] == "R" and chart["orient"]["unknowns"] == ["U"]
        assert chart["constrain"]["bounds"] == {"in": ["u.py"], "out": ["v.py"]}
        assert chart["survey"]["holdings"] == [{"what": "h", "address": "u.py"}]
        assert chart["decompose"]["sub_problems"][0]["writes_to"] == ["u.py"]
        assert chart["triage"]["order"] == [{"what": "p1", "why_now": "now"}]
        assert chart["hypothesize"]["hypotheses"][0]["instrument"] == "bin/cairn test a/proofs/test_p.py"
        assert chart["validate"]["criteria"][0]["covers"] == ["p1"]


def test_chart_queues_each_stage_in_order_from_cc_and_stops_at_a_fail():
    sail = _sail()
    with _world() as w:
        bus = _Bus([{"body": {"accepted": True, "passed": True, "berth": f"/b/{s}"}}
                    for s in _CHART])
        said, out = _quiet()
        assert sail.chart(_TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out) == 0, said
        assert [r["verb"] for r in bus.requests] == [f"machines/{s}/queueme" for s in _CHART]
        for r in bus.requests:
            assert (r["to"], r["sender"], r["body"]) == ("codemother", "CC",
                                                         {"fileref": _TID}), r
    with _world() as w:
        lacks = [{"kind": "survey", "why": "no constrain_berth"}]
        bus = _Bus([{"body": {"accepted": True, "passed": True, "berth": "/b/o"}},
                    {"body": {"accepted": True, "passed": True, "berth": "/b/c"}},
                    {"body": {"accepted": True, "passed": False, "lacks": lacks}}])
        said, out = _quiet()
        assert sail.chart(_TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out) == 1
        assert len(bus.requests) == 3, [r["verb"] for r in bus.requests]
        refusal = [s for s in said if s.startswith("refused at")]
        assert refusal and "survey" in refusal[0] and "no constrain_berth" in refusal[0], said


def test_cross_with_no_target_queues_at_clearance():
    sail = _sail()
    with _world("BUILDME") as w:
        wf = _wf("PROVEME")
        bus = _Bus([{"body": {"accepted": True, "workflow": wf}}])
        said, out = _quiet()
        assert sail.cross(_TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out) == 0, said
        assert [(r["to"], r["verb"], r["sender"], r["body"]) for r in bus.requests] == [
            ("codemother", "machines/clearance/queueme", "CC", {"fileref": _TID})]
        assert wf in said, said
    with _world("BUILDME") as w:
        bus = _Bus([{"body": {"accepted": False, "reason": "ExitGateRed: no verdict"}}])
        said, out = _quiet()
        assert sail.cross(_TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out) == 1
        assert len(bus.requests) == 1
        assert any("ExitGateRed: no verdict" in s for s in said), said


def _naming_fixture(trail) -> list[str]:
    """Raise records in ``trail`` whose pointer names the fixture ticket."""
    trail = Path(trail)
    if not trail.is_dir():
        return []
    return sorted(p.name for p in trail.glob("*.raise_trouble.json")
                  if _TID in json.loads(p.read_text(encoding="utf-8")).get("pointer", ""))


def test_a_refused_cross_raises_into_the_scratch_world_only():
    from cairn.tools.base.diagnostic import ModuleRaiser
    sail = _sail()
    live = ModuleRaiser("ticket").diagnostic_trail()
    before = _naming_fixture(live)
    with _world("BUILDME") as w:
        bus = _Bus([{"body": {"accepted": False, "reason": "ExitGateRed: no verdict"}}])
        said, out = _quiet()
        assert sail.cross(_TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out) == 1, said
        scratch = _naming_fixture(ModuleRaiser("ticket", roots=w["roots"]).diagnostic_trail())
        assert scratch, "the refused cross raised nothing into the scratch world's ticket trail"
    after = _naming_fixture(live)
    assert after == before, f"the refused cross raised into the live trail {live}: {sorted(set(after) - set(before))}"


def test_cross_by_name_is_a_back_edge_or_a_disposition_only():
    sail = _sail()
    with _world("TICKETME") as w:
        before = _files(w)
        bus, calls = _Bus(), []
        said, out = _quiet()
        rc = sail.cross(_TID, "BUILDME", why="w", participant=sail.Asker(bus),
                        tickets_dir=w["store"], crosser=lambda *a, **k: calls.append((a, k)),
                        out=out, err=out)
        assert rc == 1 and calls == [] and bus.requests == [] and bus.posts == [], said
        assert _files(w) == before, "a refused forward crossing changed the store"
    for cursor, target in (("BUILDME", "FIXME"), ("TICKETME", "RETIRED")):
        with _world(cursor) as w:
            bus, calls = _Bus(), []

            def crosser(tid, tgt, **kw):
                calls.append((tid, tgt, kw))
                return "new-workflow"

            said, out = _quiet()
            rc = sail.cross(_TID, target, why="the why", proven_by=["a/proofs/test_p.py"],
                            missing=["m1"], participant=sail.Asker(bus),
                            tickets_dir=w["store"], crosser=crosser, out=out, err=out)
            assert rc == 0, said
            assert len(calls) == 1, calls
            tid, tgt, kw = calls[0]
            assert (tid, tgt) == (_TID, target), calls
            assert (kw["actor"], kw["why"], kw["proven_by"], kw["missing"]) == (
                "CC", "the why", ["a/proofs/test_p.py"], ["m1"]), kw
            assert bus.requests == [] and bus.posts == [], bus.requests


def test_verdict_drafts_every_criterion_and_queues_at_the_verdict_gate():
    sail = _sail()
    criteria = [{"claim": "C1", "instrument": "bin/cairn test a/proofs/test_p.py", "timeout_s": 60},
                {"claim": "C2 verbatim", "instrument": "bin/cairn test b/proofs/test_q.py"}]
    with _world("PROVEME") as w:
        vb = w["tmp"] / "validate.json"
        vb.write_text(json.dumps({"criteria": criteria}), newline="\n")
        import cairn.tools.base.ticket_file as tf
        st = json.loads(tf.state_path(w["plan"]).read_text())
        st["chart_claim"] = {"validate_berth": str(vb)}
        tf.state_path(w["plan"]).write_text(json.dumps(st), newline="\n")
        bus = _Bus([{"body": {"accepted": True, "passed": True, "berth": "/b/verdict"}}])
        said, out = _quiet()
        rc = sail.verdict(_TID, "the hollow reds every tooth", participant=sail.Asker(bus),
                          tickets_dir=w["store"], out=out, err=out)
        assert rc == 0, said
        got = (_plan(w).get("chart") or {}).get("verdict") or {}
        vs = got.get("verdicts") or []
        assert [(v["claim"], v["instrument"], v["outcome"], v["discriminating_observation"])
                for v in vs] == [(c["claim"], c["instrument"], "pass",
                                  "the hollow reds every tooth") for c in criteria], vs
        assert "dispositions" not in got, "a disposition is the gate's to observe"
        assert [(r["verb"], r["sender"], r["body"]) for r in bus.requests] == [
            ("machines/verdict/queueme", "CC", {"fileref": _TID})], bus.requests


def test_a_chartless_verdict_drafts_nothing_and_says_proved_does_not_ask():
    """Ticket 76781996de94. Until 2026-12-16 the second half of the tooth above asserted that a
    verdict over a ticket no chart claims exits 1 ("chart it through the gates first"). Ticket
    bf742e22957d took the verdict lane off PROVED, so that rc=1 printed on every chartless PROVED
    and taught readers to ignore a red. Now it drafts nothing, queues nothing, errs nothing,
    exits 0, and says why, naming bf742e22957d."""
    sail = _sail()
    with _world("PROVEME") as w:
        bus = _Bus()
        said, out = _quiet()
        errs, err = _quiet()
        before = _files(w)
        rc = sail.verdict(_TID, "obs", participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=err)
        assert rc == 0 and errs == [], (rc, errs)
        assert bus.requests == [], bus.requests
        assert any("bf742e22957d" in s for s in said), said
        assert _files(w) == before, "a chartless verdict writes nothing to the ticket"


def test_verdict_reads_the_commons_copy_when_the_recorded_berth_is_absent():
    sail = _sail()
    criteria = [{"claim": "C1 from the copy", "instrument": "bin/cairn test a/proofs/test_p.py"}]
    # (1) the recorded instance-space path is absent here (a far box); the commons copy is read
    with _world("PROVEME") as w:
        import cairn.tools.base.ticket_file as tf
        commons = w["tmp"] / "commons"
        recorded = w["tmp"] / "instance" / "packets" / "validate-20261113T000000-far.json"
        copy = commons / "berths" / "chart" / recorded.name
        copy.parent.mkdir(parents=True)
        copy.write_text(json.dumps({"criteria": criteria}), newline="\n")
        assert not recorded.exists()
        st = json.loads(tf.state_path(w["plan"]).read_text())
        st["chart_claim"] = {"validate_berth": str(recorded)}
        tf.state_path(w["plan"]).write_text(json.dumps(st), newline="\n")
        bus = _Bus([{"body": {"accepted": True, "passed": True, "berth": "/b/verdict"}}])
        said, out = _quiet()
        rc = sail.verdict(_TID, "obs", participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out, commons=commons)
        assert rc == 0, said
        vs = ((_plan(w).get("chart") or {}).get("verdict") or {}).get("verdicts") or []
        assert [(v["claim"], v["instrument"]) for v in vs] == [
            (c["claim"], c["instrument"]) for c in criteria], vs
        assert [(r["verb"], r["body"]) for r in bus.requests] == [
            ("machines/verdict/queueme", {"fileref": _TID})], bus.requests
        # (2) neither path holds it: exit 1, both paths named, nothing queued
        copy.unlink()
        bus = _Bus()
        said, out = _quiet()
        rc = sail.verdict(_TID, "obs", participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out, commons=commons)
        assert rc == 1, said
        text = " ".join(said)
        assert str(recorded) in text and str(copy) in text, said
        assert bus.requests == [] and bus.posts == [], bus.requests


def test_verdict_reads_the_commons_copy_of_a_berth_recorded_on_windows():
    # ticket 1e99a571dd6d: a ticket charted on akiendell records C:\...\validate-<..>.json; on Linux
    # Path(ref).name of that string is the whole string, so the commons copy was never found.
    sail = _sail()
    criteria = [{"claim": "C1 from the copy", "instrument": "bin/cairn test a/proofs/test_p.py"}]
    with _world("PROVEME") as w:
        import cairn.tools.base.ticket_file as tf
        commons = w["tmp"] / "commons"
        name = "validate-20261113T005908-win.json"
        recorded = "C:\\Users\\akien\\.cairn\\devices\\chart\\0\\packets\\" + name
        copy = commons / "berths" / "chart" / name
        copy.parent.mkdir(parents=True)
        copy.write_text(json.dumps({"criteria": criteria}), newline="\n")
        # (1) the path resolver lands on the commons copy by the berth's own file name
        assert sail.validate_path(recorded, commons=commons) == copy
        # (2) the verdict reads it and queues at the verdict gate
        st = json.loads(tf.state_path(w["plan"]).read_text())
        st["chart_claim"] = {"validate_berth": recorded}
        tf.state_path(w["plan"]).write_text(json.dumps(st), newline="\n")
        bus = _Bus([{"body": {"accepted": True, "passed": True, "berth": "/b/verdict"}}])
        said, out = _quiet()
        rc = sail.verdict(_TID, "obs", participant=sail.Asker(bus), tickets_dir=w["store"],
                          out=out, err=out, commons=commons)
        assert rc == 0, said
        vs = ((_plan(w).get("chart") or {}).get("verdict") or {}).get("verdicts") or []
        assert [(v["claim"], v["instrument"]) for v in vs] == [
            (c["claim"], c["instrument"]) for c in criteria], vs
        assert [(r["verb"], r["body"]) for r in bus.requests] == [
            ("machines/verdict/queueme", {"fileref": _TID})], bus.requests


def test_close_and_prove_cross_only_at_the_clearance_gate():
    import re
    for name in ("close.sh", "prove.sh"):
        text = (_SCRIPTS / name).read_text(encoding="utf-8")
        assert "cross.py" not in text, f"{name} still names cross.py"
        assert re.search(r"^X=\S*/cc/scripts/sail\.py$", text, re.M), f"{name}: X is not sail.py"
        calls = [ln for ln in text.splitlines() if "$X" in ln and not ln.lstrip().startswith("#")]
        assert calls, f"{name} never calls sail.py"
        for ln in calls:
            args = re.search(r"python3 \$X (.*?)(?: 2>&1|\)|$)", ln)
            assert args and args.group(1).split() == ["cross", "$ID"], (
                f"{name} crosses by something other than 'sail.py cross $ID': {ln.strip()}")
    gone = _REPO_ROOT / "cairn" / "devices" / "cc" / "proofs" / "test_cross_asks_the_harbor_over_the_bus.py"
    assert not gone.exists(), f"5e11fadd63b3's proof still stands: {gone}"


def test_it_declares_every_file_it_reads_as_text():
    """Ticket 133942e8e610 clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket 133942e8e610 clause 2: every file this proof declares it reads lies in its own component,
    cairn/devices/cc/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/devices/cc/")]
    assert outside == [], f"declared reads outside cairn/devices/cc/: {outside}"


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
