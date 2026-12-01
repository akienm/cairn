"""Proof for ticket bf21d1522d1c: the tester's red tickets land through codemother's commons machine.

Outline 9.4.15 (Akien 2026-11-28): codemother's commons machine is the one writer of the house
commons. Measured 2026-11-29 on the Dell: the cast door already lands each cast as one ask of the
machine (cairn/tools/base/transitions.py cast_ticket, ticket 53bc5a4f001b), and the tester then
ran its own ``git add``/``git commit`` over the same files (red_tickets._commit), and its own
``git diff --cached`` to hold behind another writer's staged changes (_staged, _hold). Now the
tester sends no ask and runs no git of its own in the commons: each cast is the cast door's ask,
and a refused ask raises that cast and every one after it as a trouble.

  1. a run that casts three reds sends three asks of the machine, one per cast; each ask's writes
     are that cast's own files, plan first among them, and the commit each reply names holds
     every one of them;
  2. when the machine refuses the second ask, the first cast stands in its commit, and the second
     and third each raise a ``red_tickets:held:`` trouble naming the refusal; neither plan lands;
  3. across that whole run the tester runs no git in the commons tree: every git there was the
     machine's.

The world: a scratch repo with three red proofs and an outline; a scratch commons in git with the
live store charter, made the house the published commons client asks; a fake claude reader. The
machine at the bus is a stand-in (RULE 1: a tester proof reaches codemother only through her
published commons client, never her machine's module): it writes each ask's files through the
artifact door and commits exactly them, by name, as the machine does, and its reply carries that
commit.

    bin/cairn test cairn/devices/tester/proofs/test_red_tickets_land_through_the_commons_machine.py
"""
from __future__ import annotations

import inspect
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

PROVES = {"bf21d1522d1c": {
    "1": "test_each_cast_is_one_ask_and_its_reply_commit_holds_the_cast",
    "2": "test_a_refused_ask_holds_that_cast_and_every_one_after_it",
    "3": "test_the_tester_runs_no_git_in_the_commons"}}

PROOF_TIMEOUT_S = 600

REDS = ("cairn/a/proofs/test_one.py", "cairn/a/proofs/test_two.py", "cairn/a/proofs/test_three.py")
OUTLINE = "1 Cairn\n  1.1 the tester\n"

_FAKE = r'''#!/usr/bin/env python3
"""testing: a fake claude reader for ticket bf21d1522d1c."""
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
    past ``accept`` are refused, naming ``testing: refused``."""

    def __init__(self, commons: Path, accept: int | None = None) -> None:
        self.commons, self.accept, self.asks, self.shas = commons, accept, [], []

    def request(self, **kw):
        self.asks.append(kw)
        if self.accept is not None and len(self.asks) > self.accept:
            return {"body": {"accepted": False, "reason": "testing: refused"}}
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
    top = Path(scratch_dir(f"testing-bf21-{tag}-"))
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
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-bf21d1522d1c")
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


def test_each_cast_is_one_ask_and_its_reply_commit_holds_the_cast(monkeypatch):
    w = _world("land", monkeypatch)
    try:
        plans = _run(w)
        assert len(plans) == 3, plans
        asks = w.machine.asks
        assert len(asks) == 3, f"{len(asks)} asks for three casts"
        for plan, ask, sha in zip(plans, asks, w.machine.shas):
            sent = [x["path"] for x in ask["body"]["writes"]]
            assert _rel(w, plan) in sent, (plan, sent)
            others = [_rel(w, p) for p in plans if p != plan]
            assert not set(others) & set(sent), f"one ask carried another cast's plan: {sent}"
            held = set(_git(w.commons, "show", "--name-only", "--format=", sha).split())
            assert set(sent) <= held, f"the reply's commit {sha} lacks {set(sent) - held}"
        assert _git(w.commons, "diff", "--cached", "--name-only") == "", "the run left something staged"
        assert [r["pointer"] for r in _raised(w) if "held" in r["pointer"]] == []
    finally:
        _restore()


def test_a_refused_ask_holds_that_cast_and_every_one_after_it(monkeypatch):
    w = _world("refused", monkeypatch, accept=1)
    try:
        before = _git(w.commons, "rev-list", "--count", "HEAD")
        plans = _run(w)
        assert len(plans) == 1, plans
        assert len(w.machine.asks) == 2, "a refusal must stop the asks: the rest are held, not asked"
        assert _rel(w, plans[0]) in _git(w.commons, "show", "--name-only", "--format=", w.machine.shas[0])
        assert int(_git(w.commons, "rev-list", "--count", "HEAD")) == int(before) + 1
        held = {r["pointer"]: r["values"] for r in _raised(w) if r["pointer"].startswith("red_tickets:held:")}
        named = sorted(k.split(":")[3] for k in held)
        assert len(held) == 2 and named == sorted(REDS[1:]), sorted(held)
        assert all("testing: refused" in v["why"] for v in held.values()), held
        from cairn.tools.base import ticket_file as tf
        assert [_rel(w, p) for p in tf.plans(w.tickets)] == [_rel(w, plans[0])], tf.plans(w.tickets)
    finally:
        _restore()


def test_the_tester_runs_no_git_in_the_commons(monkeypatch):
    w = _world("nogit", monkeypatch, accept=2)
    real = subprocess.run
    theirs: list = []

    def spy(argv, *a, **k):
        args = [str(x) for x in (argv if isinstance(argv, (list, tuple)) else [argv])]
        if args and Path(args[0]).name == "git":
            where = Path(args[args.index("-C") + 1] if "-C" in args else (k.get("cwd") or os.getcwd()))
            mine = any(f.function == "request" and f.frame.f_locals.get("self") is w.machine
                       for f in inspect.stack())
            try:
                inside = where.resolve() == w.commons.resolve() or w.commons.resolve() in where.resolve().parents
            except OSError:
                inside = False
            if inside and not mine:
                theirs.append(args)
        return real(argv, *a, **k)

    monkeypatch.setattr(subprocess, "run", spy)
    try:
        plans = _run(w)
        assert len(plans) == 2 and len(w.machine.asks) == 3, (plans, len(w.machine.asks))
        assert theirs == [], f"the tester ran git in the commons: {theirs}"
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
