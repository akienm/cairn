"""Proof for ticket 6fafdbe6045d: question migrate's ``_move_inline`` lands the questions field line
on the ticket's log and the state carrying open-* ids only in one ``commons_client.write_all``, so
under the house commons it is one ask of codemother's commons machine and one commit on main
(outline 9.4.15.1).

Measured 2026-11-30: cairn/tools/question/migrate.py:213 appended a questions field line to a
ticket's log, then write_state rewrote its state at :216: one act, two local door writes in the
house commons.

The world is 53bc5a4f001b's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a joined thread.

    bin/cairn test cairn/tools/question/proofs/test_an_inline_question_move_is_one_ask_of_the_commons_machine.py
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

PROVES = {"6fafdbe6045d": {
    "1": "test_a_house_move_is_one_ask_and_one_commit",
    "2": "test_a_scratch_move_writes_locally_and_asks_nothing",
}}

_TID = "6faff0a7e000"
_SLUG = "testing-6fafdbe6045d-inline-question-fixture"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_OPEN = "open-6faff0a7e001"
_INLINE = [{"q": "testing: which door?", "a": "the one door"}, _OPEN]
_TICKET = {
    "id": _TID, "title": _SLUG,
    "intention": "testing: a fixture ticket for the 6fafdbe6045d proof",
    "decisions": [{"n": 1, "text": "write the widget", "by": "cc"}],
}
_STATE = {"workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED",
          "node_class": "code-seam", "questions": _INLINE}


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
        raise AssertionError(f"the machine asked a gate something: {kw}")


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
    """A scratch git commons (bare origin, live charter, one three-file fixture ticket whose state
    holds an inline question); the artifact door, the client's house and ``bus_client.reach``
    pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_file import state_path
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-6faf-inline-proof-{label}-")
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
        self.plan.write_text(json.dumps(_TICKET, indent=2) + "\n", encoding="utf-8")
        self.state = state_path(self.plan)
        self.state.write_text(json.dumps(_STATE, indent=2) + "\n", encoding="utf-8")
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

    def log(self) -> Path:
        from cairn.tools.base.ticket_log import log_path
        return log_path(self.plan)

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


def _M():
    from cairn.tools.question import migrate as M   # at call time: hollow reverts this file
    return M


def _field_lines(text: str) -> list:
    return [x.get("value") for x in (json.loads(ln) for ln in text.splitlines() if ln.strip())
            if x.get("kind") == "field" and x.get("field") == "questions"]


def test_a_house_move_is_one_ask_and_one_commit():
    M = _M()
    w = _World("house")
    try:
        w.house()
        before = w.head_count()
        M._move_inline(w.plan, list(_INLINE))
        asks = w.asks()
        assert len(asks) == 1, f"{len(asks)} asks for one move: {[list(a) for a in asks]}"
        ask = asks[0]
        assert list(ask) == [w.rel(w.log()), w.rel(w.state)], f"the ask carries {list(ask)}"
        assert _field_lines(ask[w.rel(w.log())]["content"]) == [_INLINE], \
            f"the asked log is {ask[w.rel(w.log())]['content']!r}"
        state = json.loads(ask[w.rel(w.state)]["content"])
        assert state.get("questions") == [_OPEN], f"the asked state holds {state.get('questions')}"
        assert w.head_count() == before + 1, f"{w.head_count() - before} commits for one move"
        body = _git(w.commons, "log", "-1", "--format=%B")
        assert _TRAILER in body, f"the commit is not the machine's: {body!r}"
        assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
            "the commit did not land on main"
        assert w.dirty() == [], f"uncommitted commons files {w.dirty()}"
    finally:
        w.close()


def test_a_scratch_move_writes_locally_and_asks_nothing():
    M = _M()
    w = _World("scratch")
    try:
        M._move_inline(w.plan, list(_INLINE))
        assert w.bus.requests == [], f"a scratch move asked: {w.bus.requests}"
        assert _field_lines(w.log().read_text(encoding="utf-8")) == [_INLINE], \
            "the scratch log does not carry the inline list"
        state = json.loads(w.state.read_text(encoding="utf-8"))
        assert state.get("questions") == [_OPEN], f"the scratch state holds {state.get('questions')}"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["6fafdbe6045d"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['6fafdbe6045d']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
