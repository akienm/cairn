"""Proof for ticket 207c4074b3d5: each test run tickets every new red and orphaned file it finds.

Outline 9.4.2.3.7.5 (Akien 2026-11-13): "every test failure, every orphaned file, HAS TO BE FIXED
... reds don't get lost". cairn/devices/tester/red_tickets.py casts the tickets; run_proof calls
it on every red, and a whole-tree run calls it with scan_orphans=True.

Fixture: a scratch git repo holding component cairn/a (a red proof test_a.py, and a seal
validations/test_gone.json whose proof is gone) and cairn/stray/loose.py under no charter; a
scratch commons with the live store charter; scratch berth and trace roots. Every door is the
real one, pointed at scratch through red_tickets.ROOTS and artifact.set_diagnostic_roots. For
clauses 5 and 6 the machine at the bus is a stand-in that commits each ask by name, as the
machine does.

  1. run_proof over the red proof and a red fixture, then a whole-tree call, casts exactly three
     tickets: the red, orphan (a) and orphan (b), each with its file in fixes and a sorted berth
     on disk (the fixture, which another proof runs to see a red, is never ticketed);
  2. the same run repeated casts nothing;
  3. a red whose proof an open ticket names in bounds.in casts nothing (and casts one without it);
  4. a cast the door refuses raises out of run_proof naming the refusal, and no ticket lands;
  5. what the run casts lands in the same act, one ask of codemother's commons machine per cast
     (ticket bf21d1522d1c; the tester commits nothing of its own): every commit the run made is
     one an ask's reply named, together they carry every cast file, nothing is left staged, and
     the remote is where the tester left it (pushing is the machine's);
  6. someone else's staged change in the commons no longer holds the run (the old D7 hold went
     with the N-writer tree, ticket bf21d1522d1c): the three casts land, the staged change is
     still staged and in none of their commits, and no cast is raised as held;
  7. (FIXME 1, measured 2026-11-14 on the Dell: every `bin/cairn test` from a worktree with no
     commons beside it died in run_proof's tail on RedTicketRefused "the ticket store ... is in
     no git tree") a red run whose ticket store is in no git tree returns its red record whole,
     casts nothing, and names on stderr that the red was not ticketed and why.

    bin/cairn test cairn/devices/tester/proofs/test_each_run_tickets_its_new_reds_and_orphans.py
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

# Measured 2026-12-23 at 7632e2418 (ticket 96bbadca3c0b): `cairn test --seal --timeout 900`
# on this proof alone, quiet Dell, wall 197.869s; the 12-22 seal's wall was 91.803s, and in
# b1a374460d47's 238-proof hook reseal it timed out at the 120s default. The bound is 1.5x the
# larger measured wall, rounded up to 10s: 1.5 x 197.869 = 296.8, so 300.
PROOF_TIMEOUT_S = 300

PROVES = {"207c4074b3d5": {
    "1": "test_a_run_casts_one_ticket_per_red_and_orphan",
    "2": "test_the_same_run_repeated_casts_nothing",
    "3": "test_a_red_an_open_ticket_bounds_casts_nothing",
    "4": "test_a_refused_cast_raises_and_lands_nothing",
    "5": "test_each_cast_lands_as_its_own_ask_and_the_tester_pushes_nothing",
    "6": "test_staged_changes_from_another_no_longer_hold_the_casts",
    "7": "test_a_store_in_no_git_tree_leaves_the_run_whole_and_says_so"},
    "a62ef3aaa48f": {"1": "test_a_refused_cast_raises_and_lands_nothing"}}

RED = "cairn/a/proofs/test_a.py"
ORPHAN_SEAL = "cairn/a/validations/test_gone.json"
ORPHAN_FILE = "cairn/stray/loose.py"
FIXTURE = "cairn/a/proofs/fixtures/red_proof.py"   # a fixture another proof runs: never ticketed
OPEN = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"


class _Machine:
    """testing: stands in for codemother's commons machine at the bus (ticket bf21d1522d1c; RULE 1:
    a tester proof reaches codemother only through her published commons client). Each queueme
    ask's writes land through the artifact door and are committed by name, as the machine does;
    the reply carries the commit. Asks past ``accept`` are refused."""

    def __init__(self, commons: Path, accept=None) -> None:
        self.commons, self.accept, self.asks, self.shas = commons, accept, [], []

    def request(self, **kw):
        self.asks.append(kw)
        if self.accept is not None and len(self.asks) > self.accept:
            return {"body": {"accepted": False, "reason": "testing: refused"}}
        from cairn.tools.artifact import artifact
        body = kw["body"]
        paths = []
        for x in body["writes"]:
            artifact.write(self.commons / x["path"], x["content"], verb=x["verb"], why=body["why"])
            paths.append(x["path"])
        journal = artifact.journal_path(self.commons)
        if journal.exists():
            paths.append(journal.relative_to(self.commons).as_posix())
        _mgit(self.commons, "add", "--", *paths)
        _mgit(self.commons, "commit", "-q", "-m", body["why"], "--", *paths)
        sha = _mgit(self.commons, "rev-parse", "HEAD")
        self.shas.append(sha)
        return {"body": {"accepted": True, "sha": sha}}


def _mgit(where: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, env=env)
    assert got.returncode == 0, (args, got.stderr)
    return got.stdout.strip()


def _wire(w, monkeypatch, accept=None) -> "_Machine":
    """Make the scratch commons the house the commons client asks, and the stand-in its machine."""
    from cairn.devices.codemother.tools.commons_client import client
    from cairn.tools import bus_client
    machine = _Machine(w.commons, accept)
    monkeypatch.setattr(client, "HOUSE", w.commons)
    monkeypatch.setattr(bus_client, "reach", lambda *a, **k: machine)
    return machine


def _world(tag: str, monkeypatch) -> types.SimpleNamespace:
    from cairn.devices.tester import red_tickets
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-207c-{tag}-"))
    repo, commons = top / "repo", top / "CairnCommons"
    (repo / "cairn" / "a" / "proofs").mkdir(parents=True)
    (repo / "cairn" / "a" / "validations").mkdir()
    (repo / "cairn" / "stray").mkdir()
    (repo / "cairn" / "a" / "proofs" / "fixtures").mkdir()
    (repo / FIXTURE).write_text('"""testing: a fixture that reds."""\nraise SystemExit(1)\n', encoding="utf-8")
    (repo / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}), encoding="utf-8")
    (repo / RED).write_text('"""testing: a proof that reds."""\nraise SystemExit(1)\n', encoding="utf-8")
    (repo / ORPHAN_SEAL).write_text("[]\n", encoding="utf-8")
    (repo / ORPHAN_FILE).write_text("x = 1\n", encoding="utf-8")
    (repo / "cairn" / "__init__.py").write_text("", encoding="utf-8")   # plumbing, never an orphan
    for cmd in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True, capture_output=True)
    tickets = commons / "tickets"
    tickets.mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, tickets / "_charter+why.json")
    remote = top / "remote.git"
    _git(top, "init", "-q", "--bare", str(remote))
    for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                ["config", "user.email", "testing@invalid"], ["add", "-A"],
                ["commit", "-q", "-m", "testing: the store charter"],
                ["remote", "add", "origin", str(remote)], ["push", "-q", "origin", "HEAD:main"]):
        _git(commons, *cmd)
    raiser = {"repo": top / "world", "commons": top / "world", "instance": top / "world"}
    monkeypatch.setattr(red_tickets, "ROOTS", {"repo": repo, "tickets": tickets, "commons": commons,
                                               "berths": top / "berths", "trace": top / "trace",
                                               "raiser": raiser})
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
    # the casts' doors ask the inspector (transitions.ask_inspector); a proof's ask rides
    # inspect_wire's in-process scratch CodeMother, never the live one, whether or not the
    # run that started this proof handed it the tester's env (FIXME 1 of 207c4074b3d5:
    # measured 2026-11-14, a bare run from a worktree reached the house bus and was refused
    # BusStale in 5 of 6 teeth)
    from cairn.tools.base import transitions
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-207c4074b3d5")
    return types.SimpleNamespace(top=top, repo=repo, commons=commons, tickets=tickets,
                                 remote=remote, raiser=raiser)


def _git(where: Path, *args: str) -> str:
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert got.returncode == 0, (args, got.stderr)
    return got.stdout.strip()


def _plans(w) -> list[Path]:
    from cairn.tools.base import ticket_file as tf
    return tf.plans(w.tickets)


def _run(w):
    """One whole run: the red proof through run_proof (its wiring tickets the red), then the
    whole-tree call that scans orphans."""
    from cairn.devices.tester import red_tickets
    from cairn.devices.tester.device import TesterDevice
    for proof in (RED, FIXTURE):
        record = TesterDevice().run_proof(w.repo / proof, sink="none", timeout=60)
        assert record["verdict"] == "red", (proof, record["verdict"])
    return red_tickets.ticket_what_is_new([], scan_orphans=True)


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def test_a_run_casts_one_ticket_per_red_and_orphan(monkeypatch):
    from cairn.tools.base.ticket_file import read_ticket
    w = _world("cast", monkeypatch)
    try:
        _run(w)
        docs = [read_ticket(p) for p in _plans(w)]
        fixed = sorted(Path(f).resolve().relative_to(w.repo.resolve()).as_posix()
                       for d in docs for f in d["fixes"])
        assert fixed == sorted([RED, ORPHAN_SEAL, ORPHAN_FILE]), fixed
        for d in docs:
            assert Path(d["sorted_berth"]).is_file(), d["sorted_berth"]
            assert json.loads(Path(d["sorted_berth"]).read_text(encoding="utf-8"))["skill"] == "sorted"
        red = next(d for d in docs if d["fixes"][0].endswith(RED))
        assert "red:cairn/a/proofs/test_a.py::*" in red["measured"][0]["how"], red["measured"]
        assert red["owning_intention"] == "cairn/a/intention+why.json", red["owning_intention"]
    finally:
        _restore()


def test_the_same_run_repeated_casts_nothing(monkeypatch):
    w = _world("repeat", monkeypatch)
    try:
        _run(w)
        first = _plans(w)
        assert len(first) == 3, [p.name for p in first]
        again = _run(w)
        assert again == [] and _plans(w) == first, [p.name for p in _plans(w)]
    finally:
        _restore()


def _open_ticket(w, tid: str, bounds_in: list[str]) -> None:
    (w.tickets / f"{tid}-testing-an-open-ticket.json").write_text(json.dumps({
        "id": tid, "title": "testing an open ticket", "workflow_and_state": OPEN,
        "bounds": {"in": bounds_in, "out": []}}), encoding="utf-8")


def test_a_red_an_open_ticket_bounds_casts_nothing(monkeypatch):
    from cairn.devices.tester import red_tickets
    red = [{"proof": None, "verdict": "red"}]
    w = _world("bounds", monkeypatch)
    try:
        red[0]["proof"] = str(w.repo / RED)
        _open_ticket(w, "207c00000b01", [RED])
        assert red_tickets.ticket_what_is_new(red) == [], [p.name for p in _plans(w)]
        assert len(_plans(w)) == 1, [p.name for p in _plans(w)]
    finally:
        _restore()
    w2 = _world("unbound", monkeypatch)
    try:
        red[0]["proof"] = str(w2.repo / RED)
        _open_ticket(w2, "207c00000b02", ["cairn/a/elsewhere.py"])
        assert len(red_tickets.ticket_what_is_new(red)) == 1, "the unbound red cast nothing: " \
            "the bounded case would pass for the wrong reason"
    finally:
        _restore()


def test_a_refused_cast_raises_and_lands_nothing(monkeypatch):
    from cairn.devices.tester import red_tickets
    from cairn.devices.tester.device import TesterDevice
    w = _world("refused", monkeypatch)
    try:
        held = "207c00000c01"
        _open_ticket(w, held, ["cairn/a/elsewhere.py"])
        # A full 32-hex uuid whose first 12 are the held id: the patch is global, so the bus's own
        # envelope ids come from it too. Since a1ede642a (05c2040ca4fe) an envelope id that is not
        # 32 hex is refused before the cast is ever asked, and the bus refuses an id it already
        # holds, so each call gets its own tail; the cast still mints the held id.
        calls = iter(range(1, 1 << 40))
        monkeypatch.setattr(red_tickets.uuid, "uuid4",
                            lambda: types.SimpleNamespace(hex=held + f"{next(calls):020x}"))
        before = _plans(w)
        try:
            TesterDevice().run_proof(w.repo / RED, sink="none", timeout=60)
        except red_tickets.RedTicketRefused as exc:
            assert exc.door == "cast" and any("already held" in str(x) for x in exc.lacks), exc
            assert RED in str(exc), str(exc)
        else:
            raise AssertionError("the refused cast did not raise out of the run")
        assert _plans(w) == before, [p.name for p in _plans(w)]
    finally:
        _restore()


def test_each_cast_lands_as_its_own_ask_and_the_tester_pushes_nothing(monkeypatch):
    w = _world("commit", monkeypatch)
    machine = _wire(w, monkeypatch)
    try:
        before = _git(w.commons, "rev-parse", "HEAD")
        _run(w)
        assert len(_plans(w)) == 3, [p.name for p in _plans(w)]
        assert _git(w.commons, "diff", "--cached", "--name-only") == "", "the run left the commons staged"
        log = _git(w.commons, "rev-list", f"{before}..HEAD").split()
        # one ask, and so one commit, per cast: the red, then the two orphans
        assert len(machine.asks) == 3 and sorted(log) == sorted(machine.shas), (log, machine.shas)
        files = set(_git(w.commons, "diff", "--name-only", before, "HEAD").split())
        for plan in _plans(w):
            assert plan.resolve().relative_to(w.commons.resolve()).as_posix() in files, (plan, files)
        assert any(f.startswith("berths/sorted/") for f in files), files
        assert _git(w.remote, "rev-parse", "main") == before, "the run pushed"
    finally:
        _restore()


def _raised(w) -> list[dict]:
    from cairn.tools.base.address import log_path
    home = Path(log_path("tester", 0, w.raiser))
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(home.glob("*.raise_trouble.json"))] if home.exists() else []


def test_staged_changes_from_another_no_longer_hold_the_casts(monkeypatch):
    w = _world("held", monkeypatch)
    machine = _wire(w, monkeypatch)
    try:
        (w.commons / "another.txt").write_text("someone else's work\n", encoding="utf-8")
        _git(w.commons, "add", "--", "another.txt")
        before = _git(w.commons, "rev-parse", "HEAD")
        _run(w)
        assert len(_plans(w)) == 3, [p.name for p in _plans(w)]
        assert len(machine.shas) == 3, machine.shas
        assert _git(w.commons, "diff", "--cached", "--name-only") == "another.txt"
        landed = set(_git(w.commons, "diff", "--name-only", before, "HEAD").split())
        assert "another.txt" not in landed, "a cast's commit carried someone else's staged change"
        held = [r["pointer"] for r in _raised(w) if r["pointer"].startswith("red_tickets:held:")]
        assert held == [], held
    finally:
        _restore()


def test_a_store_in_no_git_tree_leaves_the_run_whole_and_says_so(monkeypatch, capsys):
    from cairn.devices.tester import red_tickets
    from cairn.devices.tester.device import TesterDevice
    w = _world("nogit", monkeypatch)
    try:
        nowhere = Path(scratch_dir("testing-207c-nogit-store-")) / "CairnCommons" / "tickets"
        monkeypatch.setattr(red_tickets, "ROOTS", {**red_tickets.ROOTS, "tickets": nowhere})
        record = TesterDevice().run_proof(w.repo / RED, sink="none", timeout=60)
        assert record["verdict"] == "red", record["verdict"]
        err = capsys.readouterr().err
        assert "NOT ticketed" in err and "in no git tree" in err and RED in err.replace("\\", "/"), err
        assert not nowhere.exists() or not list(nowhere.iterdir()), "a store in no git tree was written"
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
