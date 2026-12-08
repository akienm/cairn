"""Proof for ticket 246791be4a40: the three rehearsal acts that still wrote the house commons through
a local artifact-door write (scope's plan, an unclean pass's record, a failed run's record) land
through ``commons_client.write_all``, so under the house commons each is one ask of codemother's
commons machine and one commit on main (outline 9.4.15.1).

Measured 2026-12-08: rehearsal.py ``_write_ticket`` (scope, and the one-shot plan_migration) calls
``door.write``, and ``rehearse`` writes an unclean pass's record and ``_record_the_failed_run`` a
failed run's record with ``door.write``: three local writes into the house commons that nothing
commits. 90ee4aae8ec3 moved the clean pass, decide and retire; these three were left.

The world is 90ee4aae8ec3's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. Codemother's published answerer (``commons_client.house``) runs her real commons
machine on a joined thread. The readers are stubs: one reads D2 stopped, one returns nothing.

    bin/cairn test cairn/machines/rehearsal/proofs/test_every_rehearsal_write_lands_through_the_commons_machine.py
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

PROVES = {"246791be4a40": {
    "1": "test_a_scope_is_one_ask_and_one_commit",
    "2": "test_an_unclean_pass_is_one_ask_and_one_commit",
    "3": "test_a_failed_run_is_one_ask_and_one_commit",
    "4": "test_a_scope_on_a_scratch_ticket_writes_locally_and_asks_nothing",
}}

_TID = "2467f1a7e000"
_SLUG = "testing-246791be4a40-a-rehearsal-write-fixture"
_TRAILER = "Commons-Writer: codemother"
_TICKET = {
    "id": _TID, "title": "testing-246791be4a40-a-rehearsal-write-fixture",
    "intention": "testing: a fixture ticket for the 246791be4a40 proof",
    "decisions": [{"n": 1, "text": "write the widget", "by": "cc"},
                  {"n": 2, "text": "prove the widget", "by": "cc"}],
}
_STATE = {"workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED",
          "node_class": "code-seam"}
_UNCLEAN = {"nodes": [{"step": "D1", "state": "builds", "missing": "", "confidence": 0.9},
                      {"step": "D2", "state": "stopped", "missing": "which widget", "confidence": 0.9}]}


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _unclean(text, schema_doc):
    return json.loads(json.dumps(_UNCLEAN)), {"model": "stub", "cost_usd": 0.0, "duration_ms": 1}


def _nothing(text, schema_doc):
    return None, {"model": "stub", "cost_usd": 0.0, "duration_ms": 0,
                  "error": "testing: the stub reader returns nothing"}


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
    """A scratch git commons (bare origin, live charter, one fixture ticket); the artifact door,
    the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-2467-rehearsal-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        for d in ("tickets", "rehearsals", "questions"):
            (self.commons / d).mkdir()
        charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
            Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
        (self.tickets / "_charter+why.json").write_bytes(charter.read_bytes())
        self.plan = self.tickets / f"{_TID}-{_SLUG}.json"
        self.plan.write_text(json.dumps(_TICKET, indent=2) + "\n", encoding="utf-8")
        from cairn.tools.base.ticket_file import state_path
        state_path(self.plan).write_text(json.dumps(_STATE, indent=2) + "\n", encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")

        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO,
                                       "trail": self.base / "trail"})
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        """The scratch commons is the house; codemother's published answerer runs her real
        commons machine over it on its own thread (commons_client.house)."""
        from cairn.devices.codemother.tools.commons_client import house
        self._client.HOUSE = self.commons
        self.bus = house.answerer(self.commons)

    def rel(self, p: Path) -> str:
        return p.relative_to(self.commons).as_posix()

    def asks(self) -> list[dict]:
        return [{x["path"]: x for x in (r.get("body") or {}).get("writes") or []}
                for r in self.bus.requests]

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def dirty(self) -> list[str]:
        return [ln[3:].strip() for ln in _git(self.commons, "status", "--porcelain").splitlines()]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _R():
    from cairn.machines.rehearsal import rehearsal as R   # at call time: hollow reverts this file
    return R


def _one_landed_commit(w: _World, before: int, what: str) -> dict:
    assert w.dirty() == [], f"{what}: uncommitted commons files {w.dirty()}"
    asks = w.asks()
    assert len(asks) == 1, f"{what}: {len(asks)} asks for one act: {[list(a) for a in asks]}"
    assert w.head_count() == before + 1, f"{what}: {w.head_count() - before} commits for one act"
    body = _git(w.commons, "log", "-1", "--format=%B")
    assert _TRAILER in body, f"{what}: the commit is not the machine's: {body!r}"
    assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
        f"{what}: the commit did not land on main"
    return asks[0]


def test_a_scope_is_one_ask_and_one_commit():
    R = _R()
    w = _World("scope")
    try:
        w.house()
        before = w.head_count()
        R.scope(_TID, [2], by="cc", because="testing: D2 describes the session", root=w.commons)
        ask = _one_landed_commit(w, before, "scope")
        assert set(ask) == {w.rel(w.plan)}, f"scope: the ask carries {list(ask)}"
        d2 = [d for d in json.loads(ask[w.rel(w.plan)]["content"])["decisions"] if d["n"] == 2][0]
        assert (d2.get("context") or {}).get("by") == "cc", f"scope: the asked D2 is {d2}"
        assert w.plan.read_text(encoding="utf-8") == ask[w.rel(w.plan)]["content"], \
            "scope: the plan on disk is not the plan asked"
    finally:
        w.close()


def test_an_unclean_pass_is_one_ask_and_one_commit():
    R = _R()
    w = _World("unclean")
    try:
        w.house()
        before = w.head_count()
        rec = R.rehearse(_TID, reader=_unclean, root=w.commons, repo=w.base / "no-repo")
        assert not rec["clean"] and rec["gaps"], f"the stub pass read clean: {rec}"
        ask = _one_landed_commit(w, before, "unclean pass")
        assert set(ask) == {rec["record"]}, f"unclean pass: the ask carries {list(ask)}"
        assert json.loads(ask[rec["record"]]["content"])["gaps"] == rec["gaps"], \
            "unclean pass: the asked record is not the record returned"
    finally:
        w.close()


def test_a_failed_run_is_one_ask_and_one_commit():
    R = _R()
    w = _World("failed")
    try:
        w.house()
        before = w.head_count()
        rec = R.rehearse(_TID, reader=_nothing, root=w.commons, repo=w.base / "no-repo")
        assert rec.get("ran") is False, f"the stub pass ran: {rec}"
        ask = _one_landed_commit(w, before, "failed run")
        assert set(ask) == {rec["record"]}, f"failed run: the ask carries {list(ask)}"
        assert json.loads(ask[rec["record"]]["content"])["ran"] is False, \
            "failed run: the asked record is not a ran:false record"
    finally:
        w.close()


def test_a_scope_on_a_scratch_ticket_writes_locally_and_asks_nothing():
    R = _R()
    w = _World("scratch")
    try:
        R.scope(_TID, [2], by="cc", because="testing: D2 describes the session", root=w.commons)
        assert w.bus.requests == [], f"a scratch scope asked: {w.bus.requests}"
        d2 = [d for d in json.loads(w.plan.read_text(encoding="utf-8"))["decisions"] if d["n"] == 2][0]
        assert (d2.get("context") or {}).get("by") == "cc", f"the scratch D2 is {d2}"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["246791be4a40"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['246791be4a40']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
