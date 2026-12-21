"""Proof for ticket 6d27661852ff: a red ticket the tester casts claims what PROVED needs, names where
its code-or-tooth decision is written, and no unran tooth is cast as red.

Measured 2026-12-17: twelve outline-check questions on red-proof tickets (Q#313/314/315/318/328/329/
341/354/359/362/363/376) traced to the one template in red_tickets.py. Akien: "these ALL look like the
same question". The template claimed only "the proof reseals green" (9.4.2.3.7.5 and 9.4.2.3.8 need
the hollow too). It said to record the decision "as a measured row" (9.4.2.3.7.6 and 17.11.7.2 say the
proof's why, and corrosion for a tooth change). And it cast 346711ee75b6 for five UNRAN Windows-only
teeth (9.4.2.3.4, 9.4.8.1.4: not run is not red).

Fixture, all marked testing, on the pattern of the f0c42d0a713b proof: a scratch repo holding one
component with a red proof, and a scratch CairnCommons in git carrying the live store charter. The
sorted door and the cast door are the real ones; the outline check, which reads with a model, is
stood down.

  1. a red cast's how says a code fix widens writes_to, a tooth change is written in the proof's
     why naming the ticket (17.11.7.2) and passes corrosion in the same act, and it no longer says
     "as a measured row";
  2. a red cast's title and its one outcome's claim require a green seal and a measured hollow,
     and its how cites 9.4.2.3.8;
  3. red_keys drops every tooth whose text says UNRAN: a result whose teeth all say UNRAN yields
     no item, and a mixed one keys only its real reds.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_ticket_claims_proved_and_names_where_its_decision_is_written.py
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

PROVES = {"6d27661852ff": {
    "1": "test_a_red_cast_names_where_its_code_or_tooth_decision_is_written",
    "2": "test_a_red_cast_claims_a_green_seal_and_a_measured_hollow",
    "3": "test_an_unran_tooth_is_never_keyed_red"}}

PROOF = "cairn/a/proofs/test_a.py"
SEAL = "cairn/a/validations/test_a.json"


def _git(where: Path, *args: str) -> None:
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert got.returncode == 0, (args, got.stderr)


def _world(tag: str, monkeypatch) -> types.SimpleNamespace:
    from cairn.devices.tester import red_tickets
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-6d27-{tag}-"))
    repo, commons = top / "cairn", top / "CairnCommons"
    (repo / "cairn" / "a" / "proofs").mkdir(parents=True)
    (repo / "cairn" / "a" / "validations").mkdir(parents=True)
    (repo / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}),
                                                            encoding="utf-8")
    (repo / PROOF).write_text('"""testing: a proof that reds."""\nraise SystemExit(1)\n',
                              encoding="utf-8")
    (repo / SEAL).write_text(json.dumps([{"testing": "the red's seal"}]), encoding="utf-8")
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
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-6d27661852ff")
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: [])
    return types.SimpleNamespace(top=top, repo=repo, commons=commons, red_tickets=red_tickets)


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def _red(w) -> dict:
    got = w.red_tickets._cast({"kind": "red", "path": PROOF, "keys": [f"red:{PROOF}::test_a"],
                               "record": (w.repo / SEAL).as_posix()},
                              w.repo, None, w.commons / "tickets")
    path = got[0] if isinstance(got, tuple) else got
    return json.loads(Path(path).read_text(encoding="utf-8"))


def test_a_red_cast_names_where_its_code_or_tooth_decision_is_written(monkeypatch):
    w = _world("decision", monkeypatch)
    try:
        how = _red(w)["how"]
        low = how.lower()
        lacks = [lack for lack, ok in (
            ("cites 17.11.7.2", "17.11.7.2" in how),
            ("says the proof's why names this ticket", "why names this ticket" in low),
            ("names corrosion for a tooth change", "corrosion" in low and "same act" in low),
            ("says a code fix widens writes_to", "code fix widens writes_to" in low),
            ("no longer says 'as a measured row'", "measured row" not in low)) if not ok]
        assert not lacks, (lacks, how)
    finally:
        _restore()


def test_a_red_cast_claims_a_green_seal_and_a_measured_hollow(monkeypatch):
    w = _world("proved", monkeypatch)
    try:
        doc = _red(w)
        claim = doc["outcomes"][0]["claim"]
        for text in (doc["title"], claim):
            assert "sealed green" in text and "hollow" in text, text
            assert "reseals green" not in text, text
        assert "9.4.2.3.8" in doc["how"], doc["how"]
    finally:
        _restore()


def test_an_unran_tooth_is_never_keyed_red():
    from cairn.devices.tester import red_tickets
    repo = _REPO_ROOT
    rel = "cairn/devices/tester/proofs/test_cli.py"  # testing: any proof path inside the repo
    unran = "tooth_1_x: AssertionError: UNRAN: cairn.cmd is Windows-only; run this on a Windows box"
    real = "tooth_6_y: AssertionError: exited 1, not the reserved 70"
    all_unran = red_tickets.red_keys(
        [{"proof": rel, "verdict": "red", "record": "testing", "teeth_red": [unran, unran.replace("1_x", "2_z")]}],
        repo)
    assert all_unran == [], all_unran
    mixed = red_tickets.red_keys(
        [{"proof": rel, "verdict": "red", "record": "testing", "teeth_red": [unran, real]}], repo)
    assert [e["keys"] for e in mixed] == [[f"red:{rel}::{real}"]], mixed
    nameless = red_tickets.red_keys([{"proof": rel, "verdict": "red", "record": "testing"}], repo)
    assert [e["keys"] for e in nameless] == [[f"red:{rel}::*"]], nameless


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
