"""Proof for ticket dd3cae0a86c0: a cast that fails ANY way is held as a trouble, and a hold that
fails is loud.

Measured 2026-12-16 on the Dell: red ticket d3e725534993 was cast into the house commons by a
ticketing run at 06:13:30Z whose commons ask failed (the gate journaled the writes; the commit
did not land). The old gate answers a failed commit ``accepted: False``, which the commons client
turns into CommonsAskRefused and red_tickets holds as ``red_tickets:held:``; yet no held trouble
stands anywhere under the account home, and no run_proof line names the red. ticket_what_is_new
caught only CommonsAskRefused: anything else out of a cast (a bus.request that raises
ConnectionError, which the client does not catch) left every remaining red unticketed AND
unheld, and the caller learned of it only if it did not swallow it.

  1. a cast whose ask raises a non-refusal exception holds that red and every one after it as
     ``red_tickets:held:`` troubles naming the exception's type and text, the traceback tail in
     their detail (outline 3.4.3.1: everything needed to diagnose it); the run returns the
     casts that landed and raises nothing;
  2. when the hold itself cannot be raised, the failure goes to stderr naming the cast's
     exception, the hold's exception and every unheld red, and it raises.

The world is bf21d1522d1c's (test_red_tickets_land_through_the_commons_machine.py), all marked
testing: a scratch repo with three reds, a scratch commons in git made the house, a stand-in
machine at the bus (RULE 1), whose ask past ``accept`` raises ConnectionError.

    bin/cairn test cairn/devices/tester/proofs/test_a_cast_that_fails_any_way_is_held_as_a_trouble.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"dd3cae0a86c0": {
    "1": "test_a_cast_that_raises_holds_it_and_every_one_after_it",
    "2": "test_a_hold_that_cannot_be_raised_is_loud_and_raises"}}

PROOF_TIMEOUT_S = 600

REDS = ("cairn/a/proofs/test_one.py", "cairn/a/proofs/test_two.py", "cairn/a/proofs/test_three.py")
OUTLINE = "1 Cairn\n  1.1 the tester\n"

_FAKE = r'''#!/usr/bin/env python3
"""testing: a fake claude reader for ticket dd3cae0a86c0."""
import json, sys
sys.stdin.read()
print(json.dumps({"is_error": False, "structured_output": {"touches": [], "conflicts": []}}))
'''


def _git(where: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, env=env)
    assert got.returncode == 0, (args, got.stderr)
    return got.stdout.strip()


class _Machine:
    """testing: stands in for codemother's commons machine at the bus. Each queueme ask's writes
    land through the artifact door and are committed by name; the reply carries the commit. Asks
    past ``accept`` raise ConnectionError, as a bus.request that loses its socket does."""

    def __init__(self, commons: Path, accept: int | None = None) -> None:
        self.commons, self.accept, self.asks, self.shas = commons, accept, [], []

    def request(self, **kw):
        self.asks.append(kw)
        if self.accept is not None and len(self.asks) > self.accept:
            raise ConnectionError("testing: the bus dropped the ask")
        from cairn.tools.artifact import artifact
        body = kw["body"]
        paths = []
        for w in body["writes"]:
            artifact.write(self.commons / w["path"], w["content"], verb=w["verb"], why=body["why"])
            paths.append(w["path"])
        journal = artifact.journal_path(self.commons)
        if journal.exists():
            paths.append(journal.relative_to(self.commons).as_posix())
        _git(self.commons, "add", "--", *paths)
        _git(self.commons, "commit", "-q", "-m", body["why"], "--", *paths)
        sha = _git(self.commons, "rev-parse", "HEAD")
        self.shas.append(sha)
        return {"body": {"accepted": True, "sha": sha}}


def _world(tag: str, monkeypatch, accept: int | None = None) -> types.SimpleNamespace:
    from cairn.devices.codemother.tools.commons_client import client
    from cairn.devices.tester import red_tickets
    from cairn.tools import bus_client
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-dd3c-{tag}-"))
    repo, commons, reader = top / "repo", top / "CairnCommons", top / "reader"
    (repo / "cairn" / "a" / "proofs").mkdir(parents=True)
    (repo / "cairn/devices/cairn/requirements").mkdir(parents=True)
    (repo / "cairn/devices/cairn/requirements" / "00-outline.md").write_text(OUTLINE, encoding="utf-8")
    (repo / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}), encoding="utf-8")
    for red in REDS:
        (repo / red).write_text('"""testing: a proof that reds."""\nraise SystemExit(1)\n', encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "-A"]):
        _git(repo, *cmd)
    tickets = commons / "tickets"
    tickets.mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, tickets / "_charter+why.json")
    for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                ["config", "user.email", "testing@invalid"], ["add", "-A"],
                ["commit", "-q", "-m", "testing: the store charter"]):
        _git(commons, *cmd)
    reader.mkdir()
    fake = reader / "claude"
    fake.write_text(_FAKE, encoding="utf-8")
    fake.chmod(0o755)
    raiser = {"repo": top / "world", "commons": top / "world", "instance": top / "world"}
    monkeypatch.setattr(red_tickets, "ROOTS", {"repo": repo, "tickets": tickets, "commons": commons,
                                               "berths": top / "berths", "trace": top / "trace",
                                               "raiser": raiser, "claude": fake})
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
    from cairn.tools.base import transitions
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-dd3cae0a86c0")
    machine = _Machine(commons, accept)
    monkeypatch.setattr(client, "HOUSE", commons)              # the scratch commons is the house
    monkeypatch.setattr(bus_client, "reach", lambda *a, **k: machine)
    return types.SimpleNamespace(top=top, repo=repo, commons=commons, tickets=tickets,
                                 raiser=raiser, machine=machine)


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def _run(w) -> list[Path]:
    from cairn.devices.tester import red_tickets
    return red_tickets.ticket_what_is_new(
        [{"proof": rel, "verdict": "red", "teeth_red": ["test_it"]} for rel in REDS])


def _rel(w, p) -> str:
    return Path(p).resolve().relative_to(w.commons.resolve()).as_posix()


def _raised(w) -> list[dict]:
    from cairn.tools.base.address import log_path
    home = Path(log_path("tester", 0, w.raiser))
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(home.glob("*.raise_trouble.json"))] if home.exists() else []


def test_a_cast_that_raises_holds_it_and_every_one_after_it(monkeypatch):
    w = _world("raise", monkeypatch, accept=1)
    try:
        try:
            plans = _run(w)
        except Exception as exc:  # noqa: BLE001 — the tooth reads what escaped
            raise AssertionError(f"the cast's exception escaped instead of being held: {exc!r}")
        assert len(plans) == 1, plans
        assert len(w.machine.asks) == 2, "the asks must stop at the failure: the rest are held"
        held = {r["pointer"]: r["values"] for r in _raised(w) if r["pointer"].startswith("red_tickets:held:")}
        named = sorted(k.split(":")[3] for k in held)
        assert len(held) == 2 and named == sorted(REDS[1:]), sorted(held)
        for v in held.values():
            assert "ConnectionError" in v["why"] and "testing: the bus dropped the ask" in v["why"], v["why"]
            assert "ConnectionError" in v["detail"]["refused"], v["detail"]
            # everything needed to diagnose it (outline 3.4.3.1): where it was raised, not only what
            tail = v["detail"].get("traceback_tail") or ""
            assert "Traceback" in tail and "ConnectionError" in tail, tail
            assert "in request" in tail, tail
    finally:
        _restore()


def test_a_hold_that_cannot_be_raised_is_loud_and_raises(monkeypatch, capsys):
    from cairn.tools.base import diagnostic
    w = _world("loud", monkeypatch, accept=1)

    def cannot(self, *a, **k):
        raise OSError("testing: the trouble lane is unreachable")

    monkeypatch.setattr(diagnostic.ModuleRaiser, "raise_trouble", cannot)
    try:
        escaped = None
        try:
            _run(w)
        except Exception as exc:  # noqa: BLE001 — the tooth reads what escaped
            escaped = exc
        assert escaped is not None, "a hold that could not be raised went silent"
        err = capsys.readouterr().err
        assert "ConnectionError" in err and "testing: the bus dropped the ask" in err, err
        assert "OSError" in err and "testing: the trouble lane is unreachable" in err, err
        for red in REDS[1:]:
            assert red in err, (red, err)
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
