"""Proof for ticket 73b68bf50b28: every commons file a ticket crossing writes lands in one ask of
codemother's commons machine (outline 9.4.15.1), never a local write followed by a commit.

Measured 2026-11-29: ``Ticket.passed`` and ``Ticket.failed`` wrote the ticket's ``.state.json``
through the artifact door and then committed it themselves (``_commit_commons_state``), and
``set_phase`` wrote its ``phase_write`` log line and its state locally and committed nothing.

The world is 53bc5a4f001b's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a joined thread.
A second scratch git repo stands in for the crossed component (its history.json and state.json).

    bin/cairn test cairn/machines/ticket/proofs/test_a_crossing_state_is_a_commit_by_the_commons_machine.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"73b68bf50b28": {
    "1": "test_a_passed_or_failed_crossing_is_one_ask_and_one_commit",
    "2": "test_a_set_phase_lands_its_log_line_and_state_in_one_ask",
    "3": "test_a_scratch_ticket_writes_locally_and_asks_nothing",
    "4": "test_the_component_records_still_commit_through_commit_crossing_records",
    "5": "test_the_builders_write_nothing_and_carry_the_writers_bytes",
}}

_TID = "73b6f1x7e000"
_SLUG = "a-fixture-crossing-ticket"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"


def _wf(cursor: str) -> str:
    steps = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]
    return "code-seam@v2: " + " -> ".join(f"[{s}]" if s == cursor else s for s in steps)


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _init(repo: Path) -> None:
    _git(repo.parent, "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                 ("commit.gpgsign", "false")):
        _git(repo, "config", k, v)


class _Participant:
    def post(self, **kw):
        return {"id": "post"}

    def request(self, **kw):
        raise AssertionError(f"a crossing asked a gate something: {kw}")


class _Bus:
    def __init__(self, answer) -> None:
        self.requests: list[dict] = []
        self._answer = answer

    def request(self, **kw):
        self.requests.append(kw)
        return self._answer(kw)


def _never(kw):
    raise AssertionError(f"asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons (bare origin, live charter, one ticket at ``cursor``) and a scratch
    component repo; the artifact door, the ticket store, the client's house and
    ``bus_client.reach`` pointed at them until ``close``."""

    def __init__(self, label: str, cursor: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        import cairn.tools.base.ticket_file as tf
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-73b6-crossing-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _init(self.commons)
        self.tickets.mkdir()
        charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
            Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
        (self.tickets / "_charter+why.json").write_bytes(charter.read_bytes())
        self.plan = self.tickets / f"{_TID}-{_SLUG}.json"
        self.plan.write_text(json.dumps(
            {"id": _TID, "title": "a fixture crossing ticket",
             "owning_intention": "cairn/machines/ticket/intention+why.json"}, indent=2) + "\n",
            encoding="utf-8")
        self.state = tf.state_path(self.plan)
        self.state.write_text(json.dumps({"workflow_and_state": _wf(cursor),
                                          "node_class": "code-seam"}, indent=2) + "\n",
                              encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")

        self.repo = self.base / "repo"
        _init(self.repo)
        (self.repo / "comp").mkdir()
        self.history_path = self.repo / "comp" / "history.json"
        self.state_path = self.repo / "comp" / "state.json"
        self.history_path.write_text("[]\n", encoding="utf-8")
        self.state_path.write_text("{}\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "baseline")

        self.roots = {k: self.base / "roots" / k for k in ("repo_root", "commons", "instance")}
        for p in self.roots.values():
            p.mkdir(parents=True)

        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO,
                                       "trail": self.base / "trail"})
        self._tf, self._was_tickets = tf, tf._TICKETS
        tf._TICKETS = self.tickets
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        """The scratch commons is the house; the real machine answers on its own thread."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            box: dict = {}

            def run():
                try:
                    box["body"] = gate.queueme(envelope)
                except BaseException as exc:  # noqa: BLE001 — carried back to the asker
                    box["error"] = exc

            t = threading.Thread(target=run, name="commons-machine")
            t.start()
            t.join()
            if "error" in box:
                raise box["error"]
            return {"body": box["body"]}

        self._client.HOUSE = self.commons
        self.bus = _Bus(answer)

    def ticket(self):
        from cairn.machines.ticket.ticket import Ticket
        return Ticket.at(_TID, tickets_dir=self.tickets, roots=self.roots)

    def cross(self, how: str) -> None:
        t = self.ticket()
        if how == "failed":
            t.failed([{"kind": "coverage", "why": "a fixture lack"}], participant=_Participant(),
                     history_path=str(self.history_path), state_path=str(self.state_path),
                     actor="proof-actor", why="fixture fail")
        else:
            t.passed("TICKETME", participant=_Participant(), history_path=str(self.history_path),
                     state_path=str(self.state_path), actor="proof-actor", why="fixture pass")

    def head_count(self, repo: Path) -> int:
        return int(_git(repo, "rev-list", "--count", "HEAD").strip())

    def dirty_tickets(self) -> list[str]:
        return [ln[3:].strip() for ln in _git(self.commons, "status", "--porcelain").splitlines()
                if ln[3:].strip().startswith("tickets/")]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._tf._TICKETS = self._was_tickets
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _rel(w: _World, p: Path) -> str:
    return p.relative_to(w.commons).as_posix()


def _asked(w: _World) -> list[list[dict]]:
    return [list((r.get("body") or {}).get("writes") or []) for r in w.bus.requests]


def test_a_passed_or_failed_crossing_is_one_ask_and_one_commit():
    for cursor, how in (("THINKME", "passed"), ("BUILDME", "failed")):
        w = _World(how, cursor)
        try:
            w.house()
            before = w.head_count(w.commons)
            w.cross(how)
            asks = _asked(w)
            assert len(asks) == 1, f"{how}: {len(asks)} asks for one crossing: {asks}"
            by_path = {x["path"]: x for x in asks[0]}
            assert _rel(w, w.state) in by_path, f"{how}: the ask carries no state: {list(by_path)}"
            landed = json.loads(by_path[_rel(w, w.state)]["content"])
            assert landed.get("workflow_and_state") != _wf(cursor), \
                f"{how}: the asked state carries the old cursor"
            if how == "failed":
                assert landed.get("fixme") and landed["fixme"][0]["kind"] == "coverage", \
                    f"failed: the fixme is not in the asked state: {landed}"
            assert w.head_count(w.commons) == before + 1, \
                f"{how}: {w.head_count(w.commons) - before} commons commits for one crossing"
            body = _git(w.commons, "log", "-1", "--format=%B")
            assert _TRAILER in body, f"{how}: the commit is not the machine's: {body!r}"
            assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
                f"{how}: the commit did not land on main"
            assert w.dirty_tickets() == [], f"{how}: uncommitted ticket files {w.dirty_tickets()}"
            assert json.loads(w.state.read_text(encoding="utf-8")) == landed, \
                f"{how}: the state on disk is not the state asked"
        finally:
            w.close()


def test_a_set_phase_lands_its_log_line_and_state_in_one_ask():
    from cairn.tools.base.transitions import set_phase
    from cairn.tools.base.ticket_log import log_path
    w = _World("phase", "TICKETME")
    try:
        w.house()
        before = w.head_count(w.commons)
        new = set_phase(_wf("TICKETME"), "waiting", actor="proof-actor", ticket=_TID)
        asks = _asked(w)
        assert len(asks) == 1, f"{len(asks)} asks for one set_phase: {asks}"
        by_path = {x["path"]: x for x in asks[0]}
        log_rel, state_rel = _rel(w, log_path(w.plan)), _rel(w, w.state)
        assert log_rel in by_path and state_rel in by_path, f"the ask carries {list(by_path)}"
        assert by_path[log_rel]["verb"] == "append", f"the log rides verb {by_path[log_rel]['verb']}"
        line = json.loads(by_path[log_rel]["content"].splitlines()[-1])
        assert line["kind"] == "phase_write" and line["record"]["workflow"] == new, line
        assert json.loads(by_path[state_rel]["content"])["workflow_and_state"] == new
        assert w.head_count(w.commons) == before + 1, \
            f"{w.head_count(w.commons) - before} commons commits for one set_phase"
        assert _TRAILER in _git(w.commons, "log", "-1", "--format=%B")
        assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main")
        assert w.dirty_tickets() == [], f"uncommitted ticket files {w.dirty_tickets()}"
    finally:
        w.close()


def test_a_scratch_ticket_writes_locally_and_asks_nothing():
    from cairn.tools.base.transitions import set_phase
    from cairn.tools.base.ticket_log import read_log
    w = _World("scratch", "THINKME")
    try:
        # the house stays the real one, so this scratch commons is written locally
        w.cross("passed")
        crossed = json.loads(w.state.read_text(encoding="utf-8"))["workflow_and_state"]
        assert "[TICKETME" in crossed, f"the scratch crossing did not write its state: {crossed}"
        set_phase(crossed, "waiting", actor="proof-actor", ticket=_TID)
        assert [x["kind"] for x in read_log(w.plan)] == ["phase_write"], "no local log line"
        assert w.bus.requests == [], f"a scratch ticket asked: {w.bus.requests}"
    finally:
        w.close()


def test_the_component_records_still_commit_through_commit_crossing_records():
    for cursor, how in (("THINKME", "passed"), ("BUILDME", "failed")):
        w = _World(f"records-{how}", cursor)
        try:
            w.house()
            before = w.head_count(w.repo)
            w.cross(how)
            assert w.head_count(w.repo) == before + 1, f"{how}: the component records' commit"
            subject = _git(w.repo, "log", "-1", "--format=%s").strip()
            assert subject.startswith(f"crossing records: {_TID} "), subject
            names = set(_git(w.repo, "log", "-1", "--name-only", "--format=").split())
            assert names == {"comp/history.json", "comp/state.json"}, names
            assert _git(w.repo, "status", "--porcelain").strip() == "", "component dirt left"
        finally:
            w.close()


def test_the_builders_write_nothing_and_carry_the_writers_bytes():
    from cairn.tools.base import ticket_file as tf
    from cairn.tools.base import ticket_log as tl
    w = _World("builders", "TICKETME")
    was_now = tl._now
    tl._now = lambda: "2026-11-30T12:00:00"
    try:
        log = tl.log_path(w.plan)
        snap = {p: p.read_bytes() for p in w.tickets.iterdir()}

        def unchanged(what: str) -> None:
            now = {p: p.read_bytes() for p in w.tickets.iterdir()}
            assert now == snap, f"{what} wrote: {sorted(set(now) ^ set(snap)) or 'bytes changed'}"

        # log_write vs append_log
        got = tl.log_write(w.plan, [("phase_write", {"record": {"a": "é"}})], actor="proof-actor")
        unchanged("log_write")
        assert got[0] == log and got[1] == "append", got[:2]
        tl.append_log(w.plan, "phase_write", {"record": {"a": "é"}}, actor="proof-actor",
                      why="fixture")
        assert log.read_text(encoding="utf-8") == got[2], "log_write's text is not append_log's"
        snap = {p: p.read_bytes() for p in w.tickets.iterdir()}

        # state_write vs write_state
        got = tf.state_write(w.plan, {"release": "x", "fixme": [{"n": 1}]}, drop=("node_class",))
        unchanged("state_write")
        assert got[0] == w.state and got[1] == "phase", got[:2]
        tf.write_state(w.plan, {"release": "x", "fixme": [{"n": 1}]}, why="fixture",
                       drop=("node_class",))
        assert w.state.read_text(encoding="utf-8") == got[2], "state_write's text is not write_state's"
        snap = {p: p.read_bytes() for p in w.tickets.iterdir()}

        # rewrite_writes vs rewrite_ticket
        doc = tf.read_ticket(w.plan)
        doc["title"] = "a fixture crossing ticket, retitled ü"
        doc["workflow_and_state"] = _wf("BUILDME")
        got = tf.rewrite_writes(w.plan, doc, verb="cast")
        unchanged("rewrite_writes")
        assert [(g[0], g[1]) for g in got] == [(w.state, "cast"), (w.plan, "cast")], \
            [(g[0], g[1]) for g in got]
        tf.rewrite_ticket(w.plan, doc, why="fixture", verb="cast")
        assert w.state.read_text(encoding="utf-8") == got[0][2], "rewrite_writes' state text"
        assert w.plan.read_text(encoding="utf-8") == got[1][2], "rewrite_writes' plan text"
        assert w.bus.requests == [], "a builder asked the machine"
    finally:
        tl._now = was_now
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["73b68bf50b28"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['73b68bf50b28']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
