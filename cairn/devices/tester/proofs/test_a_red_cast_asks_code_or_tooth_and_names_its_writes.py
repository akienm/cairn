"""Proof for ticket f0c42d0a713b: a red ticket the tester casts asks the 9.4.2.3.7.6 question and
names the proof and its validation in a top-level writes_to.

Measured 2026-11-29 on 54623b072004: the cast's how said only "find why it reds and fix it", so the
outline check opened open-3e5156c8e68c on the missing code-or-tooth question; and the ticket had no
top-level writes_to, so prove.sh's hollow_ready exited 7 on a proofs-only fix until the builder
added [proof, validation] by hand (9d6a99d336bd needed the same on 2026-11-28).

Fixture, all marked testing, on the pattern of the 4fe6ec75cfa1 proof: a scratch repo holding one
component with a red proof and an orphaned file, and a scratch CairnCommons in git carrying the live
store charter. The sorted door and the cast door are the real ones, and so is the referent judge;
the outline check, which reads with a model, is stood down.

  1. a red cast's how and D1 name 9.4.2.3.7.6, ask whether the code or the tooth is wrong, and say
     a tooth change records its decision in the same act;
  2. a red cast carries top-level writes_to [the proof, its validation], both repo-relative, and
     bounds.in holds both;
  3. an orphan cast carries no writes_to and its how does not name 9.4.2.3.7.6.

Ticket d415ab2bcf29 (the cast door admits only a plan of outcomes, outline 9.3.5.1.2.1):

  4. a red casts as one outcome {n: 1, claim: the falsifier, writes_to: [the proof, its
     validation], reads: [the proof], after: []} and an orphan as one outcome with empty writes_to
     reading the orphaned file; neither carries decisions or a falsifier, and the door admits both.

Tooth 1 read the question from D1, the decision the cast door seeded from the sorted berth's
builder_check. d415ab2bcf29 retires that seed (the door seeds no decisions), so tooth 1 now reads
the same words where they ride: the ticket's how and the sorted berth's builder_check.

Ticket 6d27661852ff changed tooth 4's expected claim, and only that (outline 17.11.7.2): a red's
claim was "the proof reseals green", and PROVED needs the hollow measured too (9.4.2.3.7.5,
9.4.2.3.8), so the claim now says both. What the tooth tests is unchanged: one outcome, its
claim the falsifier.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_cast_asks_code_or_tooth_and_names_its_writes.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

# The judged plan carries two outcomes, one tooth each; the orphan tooth guards outcome 1's
# "an orphan cast carries neither" beside them.
PROVES = {"f0c42d0a713b": {
    "1": "test_a_red_cast_asks_whether_the_code_or_the_tooth_is_wrong",
    "2": "test_a_red_cast_names_the_proof_and_its_validation_in_writes_to"},
    "d415ab2bcf29": {
    "4": "test_a_red_and_an_orphan_cast_as_one_outcome"}}

PROOF = "cairn/a/proofs/test_a.py"
SEAL = "cairn/a/validations/test_a.json"
STRAY = "cairn/a/stray.txt"


def _git(where: Path, *args: str) -> None:
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert got.returncode == 0, (args, got.stderr)


def _world(tag: str, monkeypatch) -> types.SimpleNamespace:
    from cairn.devices.tester import red_tickets
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-f0c4-{tag}-"))
    repo, commons = top / "cairn", top / "CairnCommons"
    (repo / "cairn" / "a" / "proofs").mkdir(parents=True)
    (repo / "cairn" / "a" / "validations").mkdir(parents=True)
    (repo / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}),
                                                            encoding="utf-8")
    (repo / PROOF).write_text('"""testing: a proof that reds."""\nraise SystemExit(1)\n',
                              encoding="utf-8")
    (repo / SEAL).write_text(json.dumps([{"testing": "the red's seal"}]), encoding="utf-8")
    (repo / STRAY).write_text("testing: a file no component claims\n", encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "-A"]):
        _git(repo, *cmd)
    (commons / "tickets").mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, commons / "tickets" / "_charter+why.json")
    for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                ["config", "user.email", "testing@invalid"], ["add", "-A"],
                ["commit", "-q", "-m", "testing: the store charter"]):
        _git(commons, *cmd)
    monkeypatch.setattr(red_tickets, "ROOTS", {
        "repo": repo, "tickets": commons / "tickets", "commons": commons,
        "berths": top / "berths", "trace": top / "trace",
        "raiser": {"repo": top / "world", "commons": top / "world", "instance": top / "world"}})
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-f0c42d0a713b")
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: [])
    return types.SimpleNamespace(top=top, repo=repo, commons=commons, red_tickets=red_tickets)


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def _cast(w, item: dict) -> dict:
    got = w.red_tickets._cast(item, w.repo, None, w.commons / "tickets")
    path = got[0] if isinstance(got, tuple) else got
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(got, tuple):  # the berth the sorted door printed (the ticket keeps it in its state)
        doc["_berth"] = str(got[1])
    return doc


def _red(w) -> dict:
    return _cast(w, {"kind": "red", "path": PROOF, "keys": [f"red:{PROOF}::test_a"],
                     "record": (w.repo / SEAL).as_posix()})


def _orphan(w) -> dict:
    return _cast(w, {"kind": "orphan", "path": STRAY, "keys": [f"orphan:{STRAY}"],
                     "why": "testing: no component's intention claims it"})


def _builder_check(doc: dict) -> str:
    """The sorted berth's builder_check: where the cast's own answers ride since d415ab2bcf29."""
    berth = json.loads(Path(doc["_berth"]).read_text(encoding="utf-8"))
    return str((berth.get("answers") or {}).get("builder_check") or "")


def _asks(text: str) -> list[str]:
    low = text.lower()
    return [lack for lack, ok in (
        ("names 9.4.2.3.7.6", "9.4.2.3.7.6" in text),
        ("asks whether the code is wrong", "is the code wrong" in low),
        ("asks whether the tooth measures the wrong thing", "is the tooth measuring the wrong thing" in low),
        ("says a tooth change records its decision in the same act", "same act" in low))
        if not ok]


def test_a_red_cast_asks_whether_the_code_or_the_tooth_is_wrong(monkeypatch):
    w = _world("asks", monkeypatch)
    try:
        doc = _red(w)
        assert not _asks(doc["how"]), (_asks(doc["how"]), doc["how"])
        assert not _asks(_builder_check(doc)), (_asks(_builder_check(doc)), _builder_check(doc))
    finally:
        _restore()


def test_a_red_cast_names_the_proof_and_its_validation_in_writes_to(monkeypatch):
    w = _world("writes", monkeypatch)
    try:
        doc = _red(w)
        assert doc.get("writes_to") == [PROOF, SEAL], doc.get("writes_to")
        assert PROOF in doc["bounds"]["in"] and SEAL in doc["bounds"]["in"], doc["bounds"]
    finally:
        _restore()


def test_an_orphan_cast_is_left_as_it_was(monkeypatch):
    w = _world("orphan", monkeypatch)
    try:
        doc = _orphan(w)
        assert "writes_to" not in doc, doc.get("writes_to")
        assert "9.4.2.3.7.6" not in doc["how"], doc["how"]
        assert doc["bounds"]["in"] == [STRAY], doc["bounds"]
    finally:
        _restore()


def test_a_red_and_an_orphan_cast_as_one_outcome(monkeypatch):
    w = _world("outcome", monkeypatch)
    try:
        red, orphan = _red(w), _orphan(w)
        for doc in (red, orphan):
            assert "decisions" not in doc and "falsifier" not in doc, sorted(doc)
        want_red = [{"n": 1, "claim": "the proof is sealed green and its hollow is measured: "
                                      "with the fix taken away it reds", "writes_to": [PROOF, SEAL],
                     "reads": [PROOF], "after": []}]
        want_orphan = [{"n": 1, "claim": "the path belongs to a component or is gone",
                        "writes_to": [], "reads": [STRAY], "after": []}]
        assert red.get("outcomes") == want_red, red.get("outcomes")
        assert orphan.get("outcomes") == want_orphan, orphan.get("outcomes")
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
