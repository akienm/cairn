"""Proof for ticket 9f807bd43818: a chart stage's draft on the plan and its berth on the state each
land in one ask of codemother's commons machine (outline 9.4.15), never a local write left for a
voyage script to sweep into a commit.

Measured 2026-12-01 on bf21d1522d1c's crossing: after ``sail.py draft`` and ``chart`` the house
commons held the ticket plan's ``chart`` field and the state's ``chart_claim`` uncommitted, because
``Ticket.draft`` rewrote the plan through ``ticket_file.rewrite_ticket`` and ``Ticket.berthed`` wrote
the state through ``_write``, both locally.

The world is 73b68bf50b28's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the ticket store, the client's house and ``bus_client.reach`` pointed at it,
restored in ``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a
joined thread. A ticket outside the house (the same world, the house left real) is written locally.

    bin/cairn test cairn/machines/ticket/proofs/test_a_chart_draft_and_berth_are_commits_by_the_commons_machine.py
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

PROVES = {"9f807bd43818": {
    "1": "test_a_draft_is_one_ask_and_one_commit",
    "2": "test_a_berthed_is_one_ask_and_one_commit",
    "3": "test_a_scratch_ticket_drafts_and_berths_locally_and_asks_nothing",
    "4": "test_the_machine_lands_the_bytes_the_local_write_lands",
}}

_TID = "9f80c4a7d000"
_SLUG = "a-fixture-charted-ticket"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_PACKET = {"stage": "orient", "said": "a fixture draft, ü"}
_BERTH = "/scratch/berths/orient-fixture.json"
_REQUEST = "fixture-envelope-0001"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    def post(self, **kw):
        return {"id": "post"}

    def request(self, **kw):
        raise AssertionError(f"the ticket asked a gate something: {kw}")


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
    """A scratch git commons (bare origin, live charter, one ticket with a state) with the artifact
    door, the ticket store, the client's house and ``bus_client.reach`` pointed at it until
    ``close``. The house stays the real one until ``house()``, so a world never housed is a
    scratch ticket the client writes locally."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        import cairn.tools.base.ticket_file as tf
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-9f80-chart-proof-{label}-")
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
        self.plan = self.tickets / f"{_TID}-{_SLUG}.json"
        self.plan.write_text(json.dumps(
            {"id": _TID, "title": "a fixture charted ticket",
             "owning_intention": "cairn/machines/ticket/intention+why.json"}, indent=2) + "\n",
            encoding="utf-8")
        self.state = tf.state_path(self.plan)
        self.state.write_text(json.dumps({"workflow_and_state": _WF, "node_class": "code-seam",
                                          "chart_claim": ""}, indent=2) + "\n", encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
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

    def draft(self) -> None:
        self.ticket().draft("orient", dict(_PACKET), why=f"{_TID}: a fixture draft")

    def berthed(self) -> None:
        self.ticket().berthed("orient", _BERTH, why=f"{_TID}: a fixture berth", request=_REQUEST)

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def dirty_tickets(self) -> list[str]:
        return [ln[3:].strip() for ln in _git(self.commons, "status", "--porcelain").splitlines()
                if ln[3:].strip().startswith("tickets/")]

    def rel(self, p: Path) -> str:
        return p.relative_to(self.commons).as_posix()

    def asks(self) -> list[dict]:
        return [{x["path"]: x for x in (r.get("body") or {}).get("writes") or []}
                for r in self.bus.requests]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._tf._TICKETS = self._was_tickets
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _landed_by_the_machine(w: _World, before: int, what: str) -> None:
    assert w.head_count() == before + 1, f"{what}: {w.head_count() - before} commons commits"
    body = _git(w.commons, "log", "-1", "--format=%B")
    assert _TRAILER in body, f"{what}: the commit is not the machine's: {body!r}"
    assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
        f"{what}: the commit did not land on main"
    assert w.dirty_tickets() == [], f"{what}: uncommitted ticket files {w.dirty_tickets()}"


def test_a_draft_is_one_ask_and_one_commit():
    w = _World("draft")
    try:
        w.house()
        before = w.head_count()
        w.draft()
        asks = w.asks()
        assert len(asks) == 1, f"{len(asks)} asks for one draft: {asks}"
        assert w.rel(w.plan) in asks[0], f"the ask carries no plan: {list(asks[0])}"
        asked = json.loads(asks[0][w.rel(w.plan)]["content"])
        assert asked.get("chart", {}).get("orient") == _PACKET, f"the asked plan: {asked}"
        _landed_by_the_machine(w, before, "draft")
        assert w.ticket().drafted("orient") == _PACKET, "the draft is not on the plan on disk"
    finally:
        w.close()


def test_a_berthed_is_one_ask_and_one_commit():
    w = _World("berthed")
    try:
        w.house()
        before = w.head_count()
        w.berthed()
        asks = w.asks()
        assert len(asks) == 1, f"{len(asks)} asks for one berthed: {asks}"
        assert list(asks[0]) == [w.rel(w.state)], f"the ask carries {list(asks[0])}"
        claim = json.loads(asks[0][w.rel(w.state)]["content"]).get("chart_claim")
        assert claim == {"orient_berth": _BERTH, "orient_request": _REQUEST}, claim
        _landed_by_the_machine(w, before, "berthed")
        assert w.ticket().berth("orient") == _BERTH, "the berth is not on the state on disk"
    finally:
        w.close()


def test_a_scratch_ticket_drafts_and_berths_locally_and_asks_nothing():
    w = _World("scratch")
    try:
        before = w.head_count()
        w.draft()
        w.berthed()
        assert w.bus.requests == [], f"a scratch ticket asked: {w.bus.requests}"
        assert w.ticket().drafted("orient") == _PACKET, "the scratch draft was not written"
        assert w.ticket().berth("orient") == _BERTH, "the scratch berth was not written"
        assert w.head_count() == before, "a scratch ticket's draft or berth was committed"
    finally:
        w.close()


def test_the_machine_lands_the_bytes_the_local_write_lands():
    landed: dict[str, dict[str, bytes]] = {}
    for label in ("house", "local"):  # one world at a time: each patches the same globals
        w = _World(f"bytes-{label}")
        try:
            if label == "house":
                w.house()
            w.draft()
            w.berthed()
            asked = len(w.bus.requests)
            assert asked == (2 if label == "house" else 0), f"{label}: {asked} asks"
            landed[label] = {"plan": w.plan.read_bytes(), "state": w.state.read_bytes()}
        finally:
            w.close()
    for name in ("plan", "state"):
        a, b = landed["house"][name], landed["local"][name]
        assert a == b, f"the {name} the machine landed differs from the local write:\n{a!r}\n{b!r}"


def main() -> int:
    failed = 0
    for name in PROVES["9f807bd43818"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['9f807bd43818']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
