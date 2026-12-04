"""Proof for ticket f023e1cfead6: a ticket's log line lands through codemother's commons machine.

Outline 9.4.15 names codemother's commons machine the one writer of the house commons (Law 6).
``ticket_log.append_log`` wrote each line straight through the artifact door, so a gate_dialog
line (Ticket.queueme) or a plan-migration line left the house tree dirty with a file no one
committed. It now lands ``log_write``'s ``(path, "append", text)`` through
``commons_client.write``: under the house commons one ask and one commit on main; under a scratch
tickets dir the client writes locally and asks nothing.

The world is the one test_a_cast_is_a_commit_by_the_commons_machine.py builds: a scratch commons
on ``main`` with a bare origin and the live ticket charter, here with one plan and a one-line log
committed; the artifact door pointed at it; the real ``CommonsGate`` over it behind a stub bus.
The client's house and ``bus_client.reach`` are restored in ``finally``.

    bin/cairn test --exec 'python3 cairn/tools/base/proofs/test_a_ticket_log_line_is_a_commit_by_the_commons_machine.py'
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"f023e1cfead6": {
    "1": "test_a_house_log_line_is_one_ask_of_the_old_log_plus_that_line_and_the_commit_carries_it",
    "2": "test_a_scratch_log_line_writes_locally_and_sends_no_ask",
    "3": "test_two_lines_in_a_row_both_survive_in_the_committed_log_in_order",
    "4": "test_the_text_append_log_lands_is_the_text_log_write_returns",
}}

_VERB = "machines/commons/queueme"
_PLAN = "f02300000001-a-fixture-ticket-for-the-log-line-proof.json"
_SEED = {"kind": "field", "at": "2026-11-30T00:00:00", "actor": "seed", "field": "seed", "value": "é"}


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    def post(self, **kw):
        return {"id": "post"}


class _Bus:
    def __init__(self, answer) -> None:
        self.requests: list[dict] = []
        self._answer = answer

    def request(self, **kw):
        self.requests.append(kw)
        return self._answer(kw)


def _never(kw):
    raise AssertionError(f"the log line asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons with a bare origin, the live ticket charter, and one plan whose log
    holds one line, all committed; the artifact door, the client's house and ``bus_client.reach``
    pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-log-line-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        self.tickets.mkdir()
        charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
            Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
        (self.tickets / "_charter+why.json").write_bytes(charter.read_bytes())
        self.plan = self.tickets / _PLAN
        self.plan.write_text(json.dumps({"id": "f02300000001", "title": "a fixture"}, indent=1)
                             + "\n", encoding="utf-8")
        self.log = self.plan.with_name(self.plan.name[:-5] + ".log.jsonl")
        self.log.write_text(json.dumps(_SEED, ensure_ascii=False, sort_keys=True) + "\n",
                            encoding="utf-8")
        _git(self.commons, "add", "tickets")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO})
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        """The scratch commons is the house, and the real machine answers over it."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            return {"body": gate.queueme(envelope)}

        self._client.HOUSE = self.commons
        self.bus = _Bus(answer)

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def committed_log(self) -> list[dict]:
        rel = self.log.relative_to(self.commons).as_posix()
        return [json.loads(x) for x in _git(self.commons, "show", f"origin/main:{rel}").splitlines()]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_log_line_is_one_ask_of_the_old_log_plus_that_line_and_the_commit_carries_it():
    from cairn.tools.base import ticket_log as L
    w = _World("house")
    try:
        w.house()
        old = w.log.read_text(encoding="utf-8")
        before = w.head_count()
        line = L.append_log(w.plan, "gate_dialog", {"gate": "clearance", "queued": True},
                            actor="proof-actor", why="f023 proof: one line")
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one log line"
        writes = w.bus.requests[0]["body"]["writes"]
        rel = w.log.relative_to(w.commons).as_posix()
        assert [x["path"] for x in writes] == [rel], writes
        want = old + json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n"
        assert writes[0]["content"] == want, "the ask is not the old log plus exactly that line"
        assert w.head_count() == before + 1, f"one line landed as {w.head_count() - before} commits"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        _git(w.commons, "fetch", "-q", "origin")
        assert head == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        assert rel in _git(w.commons, "show", "--name-only", "--format=", head).split()
        assert w.committed_log() == [_SEED, line], w.committed_log()
        dirt = _git(w.commons, "status", "--porcelain", "--", "tickets").strip()
        assert dirt == "", f"the log line left the house tree dirty: {dirt}"
    finally:
        w.close()


def test_a_scratch_log_line_writes_locally_and_sends_no_ask():
    from cairn.tools.base import ticket_log as L
    w = _World("scratch")
    try:
        # the house stays the real one, so this scratch commons is not under it
        line = L.append_log(w.plan, "gate_dialog", {"gate": "clearance", "queued": False},
                            actor="proof-actor", why="f023 proof: scratch")
        assert w.bus.requests == [], f"a scratch log line asked: {w.bus.requests}"
        got = [json.loads(x) for x in w.log.read_text(encoding="utf-8").splitlines()]
        assert got == [_SEED, line], got
        assert w.head_count() == 1, "a scratch log line committed"
    finally:
        w.close()


def test_two_lines_in_a_row_both_survive_in_the_committed_log_in_order():
    from cairn.tools.base import ticket_log as L
    w = _World("two")
    try:
        w.house()
        a = L.append_log(w.plan, "field", {"field": "first", "value": 1}, actor="proof-actor",
                         why="f023 proof: line one")
        b = L.append_log(w.plan, "field", {"field": "second", "value": 2}, actor="proof-actor",
                         why="f023 proof: line two")
        assert len(w.bus.requests) == 2, f"{len(w.bus.requests)} asks for two lines"
        _git(w.commons, "fetch", "-q", "origin")
        assert w.committed_log() == [_SEED, a, b], w.committed_log()
        assert w.head_count() == 3, f"two lines landed as {w.head_count() - 1} commits"
    finally:
        w.close()


def test_the_text_append_log_lands_is_the_text_log_write_returns():
    from cairn.tools.base import ticket_log as L
    w = _World("text")
    real_now = L._now
    try:
        w.house()
        L._now = lambda: "2026-11-30T12:00:00"
        body = {"gate": "clearance", "reply": {"reason": "café"}, "queued": False}
        _, verb, want = L.log_write(w.plan, [("gate_dialog", body)], actor="proof-actor")
        L.append_log(w.plan, "gate_dialog", body, actor="proof-actor", why="f023 proof: text")
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks"
        got = w.bus.requests[0]["body"]["writes"][0]
        assert (got["verb"], got["content"]) == (verb, want), "append_log landed other text"
        assert w.log.read_text(encoding="utf-8") == want
    finally:
        L._now = real_now
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["f023e1cfead6"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['f023e1cfead6']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
