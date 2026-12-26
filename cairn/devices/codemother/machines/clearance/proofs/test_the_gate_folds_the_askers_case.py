"""Proof for ticket a738aabc7bf7 — the clearance gate admits its asker's hand with case folded,
and crosses with the owner's own spelling of that hand.

The hand a mouth can measure is lowercase: artifact.caller() reads class 'cc' in a CC session and
'akien' in Akien's shell (measured 2026-12-26). The charters spell their hands 'CC' and 'Akien'.
f76d01d3170c's hand_of compared exactly, so a mouth asking with the measured hand was never
admitted, and every CC crossing of a CC-only boat had to hand-build Voice(sender='CC') (as
10e514a6990b's two crossings did on 2026-12-26). Now the comparison folds case and the hand
handed to clearance.clear is the one gated_by holds, verbatim: clear still decides, and the fold
never widens it.

Every tooth runs in a scratch world (a repo with one charter whose ``gated_by`` it sets, a commons
with one plan at TICKETME, a proof declaring it) and patches ``clearance.clear`` on its module to
record the kwargs it is handed, so what is measured is the hand the gate chose. The gate module is
imported inside each tooth, so a hollow build reds the tooth and not the import.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_the_gate_folds_the_askers_case.py
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "a738aabc7bf7": {
        "1": "test_a_lowercase_asker_crosses_with_the_owners_spelling",
        "2": "test_an_exact_asker_still_crosses_and_a_stranger_still_does_not",
    },
}

_DOTTED = "cairn.devices.codemother.machines.clearance"
_CHARTER = "intention" + "+why.json"
_TID = "0a738aabc7bf"
_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_NEXT = "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED"
# The ticket's write reads the store charter beside its tickets: the live one is copied in, the
# home checkout's where a hollow worktree has no CairnCommons beside it.
_STORE_CHARTER = _REPO.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _STORE_CHARTER.is_file():
    _STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"


class _Heard:
    def __init__(self) -> None:
        self.said: list = []

    def request(self, **kw):
        self.said.append(("request", kw))
        return {"body": {"accepted": True}}

    def post(self, **kw):
        self.said.append(("post", kw))


@contextmanager
def _asked(gated_by: list[str], sender: str):
    """Queue a scratch boat whose owner admits ``gated_by`` at clearance as ``sender``; yield
    (the gate's answer, the kwargs clearance.clear was handed)."""
    from cairn.tools.base import ticket_file
    clearance = importlib.import_module(_DOTTED + ".clearance")
    gate_mod = importlib.import_module(_DOTTED + ".gate")
    handed: list[dict] = []

    def recording_clear(workflow, to, **kw):
        handed.append({"workflow": workflow, "to": to, **kw})
        return _NEXT

    with tempfile.TemporaryDirectory(prefix="clearance-fold-") as tmp:
        t = Path(tmp)
        repo, commons = t / "repo", t / "commons"
        (repo / "comp" / "proofs").mkdir(parents=True)
        (commons / "tickets").mkdir(parents=True)
        shutil.copy(_STORE_CHARTER, commons / "tickets" / _STORE_CHARTER.name)
        (repo / "comp" / _CHARTER).write_text(json.dumps({"gated_by": gated_by}), newline="\n")
        (repo / "comp" / "proofs" / "test_the_fixture.py").write_text(
            'PROVES = {"%s": {"1": "test_one"}}\n' % _TID, newline="\n")
        plan = commons / "tickets" / f"{_TID}-the-fixture.json"
        plan.write_text(json.dumps({"id": _TID, "owning_intention": "comp/" + _CHARTER,
                                    "workflow_and_state": _WF}, indent=2) + "\n", newline="\n")
        old_trace = os.environ.get("CAIRN_LB_TRACE_ROOT")
        os.environ["CAIRN_LB_TRACE_ROOT"] = str(t / "traces")
        real_clear, real_tickets = clearance.clear, ticket_file._TICKETS
        clearance.clear = recording_clear
        ticket_file._TICKETS = commons / "tickets"
        try:
            gate = gate_mod.ClearanceGate(participant=_Heard(), roots={
                "repo": repo, "commons": commons, "instance": t / "instance"})
            answer = gate.declared_verbs()["queueme"]({"sender": sender,
                                                       "body": {"fileref": str(plan)}})
            yield answer, handed
        finally:
            clearance.clear, ticket_file._TICKETS = real_clear, real_tickets
            if old_trace is None:
                os.environ.pop("CAIRN_LB_TRACE_ROOT", None)
            else:
                os.environ["CAIRN_LB_TRACE_ROOT"] = old_trace


def _actor(handed: list[dict]):
    assert len(handed) == 1, f"clearance.clear was handed {len(handed)} crossing(s): {handed}"
    return handed[0].get("actor")


def test_a_lowercase_asker_crosses_with_the_owners_spelling():
    """Outcome 1: 'cc' and 'akien' (the measured classes) cross as 'CC' and 'Akien'."""
    for sender, want in (("cc", "CC"), ("akien", "Akien")):
        with _asked(["CC", "Akien"], sender) as (answer, handed):
            got = _actor(handed)
            assert got == want, (
                f"asker {sender!r} on a boat whose owner admits ['CC', 'Akien'] crossed as "
                f"{got!r}, not the owner's spelling {want!r}: {answer}")


def test_an_exact_asker_still_crosses_and_a_stranger_still_does_not():
    """Outcome 2: the fold widens nothing: an exact hand still crosses as itself, an unadmitted
    or unnamed asker leaves the gate its own hand, and a boat whose hands differ only by case
    lets the fold choose neither."""
    for sender, want in (("CC", "CC"), ("someone", "codemother"), ("", "codemother"),
                         ("cairn-codemother-cli", "codemother")):
        with _asked(["CC", "Akien"], sender) as (answer, handed):
            got = _actor(handed)
            assert got == want, f"asker {sender!r} crossed as {got!r}, not {want!r}: {answer}"
    with _asked(["CC", "cc"], "Cc") as (answer, handed):
        got = _actor(handed)
        assert got == "codemother", (
            f"asker 'Cc' on a boat admitting both 'CC' and 'cc' crossed as {got!r}: an ambiguous "
            f"fold must leave the gate its own hand: {answer}")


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
