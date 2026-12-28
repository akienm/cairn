"""Proof for ticket 1baf6ab62b2c — a crossing's reply carries the STALE lines its records commit
relayed.

Ticket b8a2d32421ee made ``commit_crossing_records`` relay its reseal's STALE lines to stderr as
``crossing records: STALE ...``. At ``cairn codemother cross`` that commit runs inside the bus
process, whose stderr is ~/.cairn/logs/bus.log, which no surface reads (measured 2026-12-27). So
the clearance gate tees sys.stderr while ``ticket.passed`` runs, keeps the relayed lines its own
thread wrote, forwards every write, and answers them in ``reply['stale']``.

Every tooth runs in a scratch world (a repo with one charter, a commons with one plan at
TICKETME, a proof declaring it) and patches ``clearance.clear`` on its module with a stand-in
that writes what a records commit would relay, so what is measured is the gate's tee and answer.

    python3 cairn/devices/codemother/machines/clearance/proofs/test_a_crossings_reply_carries_its_stale_lines.py
"""

from __future__ import annotations

import importlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "1baf6ab62b2c": {
        "1": "test_a_relayed_stale_line_is_answered_without_its_prefix",
        "2": "test_the_relayed_line_still_reaches_the_stderr_before_and_stderr_is_restored",
        "3": "test_a_crossing_that_relays_nothing_answers_an_empty_stale",
        "4": "test_another_threads_stale_line_is_forwarded_not_kept",
    },
}

_DOTTED = "cairn.devices.codemother.machines.clearance"
_CHARTER = "intention" + "+why.json"
_TID = "01baf6ab62b2"
_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_NEXT = "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED"
_LINE = "STALE cairn/tools/x/proofs/test_x.py (its closure changed)"
_STORE_CHARTER = _REPO.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _STORE_CHARTER.is_file():
    _STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"


class _Heard:
    def request(self, **kw):
        return {"body": {"accepted": True}}

    def post(self, **kw):
        pass


@contextmanager
def _crossed(during):
    """Queue a scratch boat at clearance with ``during()`` run inside the crossing (where a records
    commit would relay); yield (the gate's answer, the stream that was sys.stderr before)."""
    from cairn.tools.base import ticket_file
    clearance = importlib.import_module(_DOTTED + ".clearance")
    gate_mod = importlib.import_module(_DOTTED + ".gate")

    def relaying_clear(workflow, to, **kw):
        during()
        return _NEXT

    before = io.StringIO()
    with tempfile.TemporaryDirectory(prefix="clearance-stale-") as tmp:
        t = Path(tmp)
        repo, commons = t / "repo", t / "commons"
        (repo / "comp" / "proofs").mkdir(parents=True)
        (commons / "tickets").mkdir(parents=True)
        shutil.copy(_STORE_CHARTER, commons / "tickets" / _STORE_CHARTER.name)
        (repo / "comp" / _CHARTER).write_text(json.dumps({"gated_by": ["codemother"]}))
        (repo / "comp" / "proofs" / "test_the_fixture.py").write_text(
            'PROVES = {"%s": {"1": "test_one"}}\n' % _TID)
        plan = commons / "tickets" / f"{_TID}-the-fixture.json"
        plan.write_text(json.dumps({"id": _TID, "owning_intention": "comp/" + _CHARTER,
                                    "workflow_and_state": _WF}, indent=2) + "\n")
        old_trace = os.environ.get("CAIRN_LB_TRACE_ROOT")
        os.environ["CAIRN_LB_TRACE_ROOT"] = str(t / "traces")
        real_clear, real_tickets, real_err = clearance.clear, ticket_file._TICKETS, sys.stderr
        clearance.clear = relaying_clear
        ticket_file._TICKETS = commons / "tickets"
        sys.stderr = before
        try:
            gate = gate_mod.ClearanceGate(participant=_Heard(), roots={
                "repo": repo, "commons": commons, "instance": t / "instance"})
            answer = gate.declared_verbs()["queueme"]({"sender": "codemother",
                                                       "body": {"fileref": str(plan)}})
            restored = sys.stderr is before
            yield answer, before, restored
        finally:
            clearance.clear, ticket_file._TICKETS, sys.stderr = real_clear, real_tickets, real_err
            if old_trace is None:
                os.environ.pop("CAIRN_LB_TRACE_ROOT", None)
            else:
                os.environ["CAIRN_LB_TRACE_ROOT"] = old_trace


def _relay():
    print(f"crossing records: {_LINE}", file=sys.stderr)


def test_a_relayed_stale_line_is_answered_without_its_prefix():
    with _crossed(_relay) as (answer, _before, _restored):
        assert answer.get("accepted") is True and answer.get("workflow") == _NEXT, answer
        assert answer.get("stale") == [_LINE], f"stale {answer.get('stale')!r}, not [{_LINE!r}]"


def test_the_relayed_line_still_reaches_the_stderr_before_and_stderr_is_restored():
    with _crossed(_relay) as (answer, before, restored):
        assert answer.get("stale") == [_LINE], f"the tee kept {answer.get('stale')!r}"
        assert f"crossing records: {_LINE}" in before.getvalue(), (
            f"the stderr before the crossing saw {before.getvalue()!r}")
        assert restored, "sys.stderr was not the stream before the crossing once it answered"

    def relay_then_raise():
        _relay()
        raise RuntimeError("the crossing broke after relaying")
    with _crossed(relay_then_raise) as (answer, before, restored):
        assert restored, f"sys.stderr was not restored after a raise: {answer}"
        assert f"crossing records: {_LINE}" in before.getvalue(), before.getvalue()


def test_a_crossing_that_relays_nothing_answers_an_empty_stale():
    with _crossed(lambda: None) as (answer, _before, _restored):
        assert answer.get("stale") == [], f"stale {answer.get('stale')!r}, not []"
        assert answer.get("accepted") is True and answer.get("workflow") == _NEXT \
            and answer.get("ticket") == _TID and not answer.get("after_crossing"), answer


def test_another_threads_stale_line_is_forwarded_not_kept():
    other = "STALE cairn/tools/y/proofs/test_y.py (another ask's crossing)"

    def from_another_thread():
        th = threading.Thread(target=lambda: print(f"crossing records: {other}", file=sys.stderr))
        th.start()
        th.join()
    with _crossed(from_another_thread) as (answer, before, _restored):
        assert answer.get("stale") == [], f"another thread's line entered this reply: {answer.get('stale')!r}"
        assert f"crossing records: {other}" in before.getvalue(), (
            f"another thread's line was lost: {before.getvalue()!r}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
