"""Proof for ticket f75814278cc8: the question door lands each question through codemother's
commons machine (outline 9.4.15). Under the house commons, opening a question is ONE ask whose
writes are the question record and the ticket that gains its id, so the two ends
question_links_agree compares land in one commit; answering is one ask; a question in a scratch
questions dir writes locally and asks nothing.

Measured 2026-11-30 at afd82f311: cairn/tools/question/question.py writes each record with
``door.write`` (``_write``) and the ticket end with ``rewrite_ticket`` (``_link_to_ticket``): two
local writes in the house commons, committed by nobody, read back by question_links_agree.

The world is 6fafdbe6045d's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a joined thread.

    bin/cairn test cairn/tools/question/proofs/test_a_question_is_a_commit_by_the_commons_machine.py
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

PROVES = {"f75814278cc8": {
    "1": "test_opening_a_house_question_is_one_ask_carrying_the_question_and_the_ticket",
    "2": "test_answering_a_house_question_is_one_ask_and_one_commit",
    "3": "test_a_scratch_question_writes_locally_and_asks_nothing",
}}

_TID = "f758f0a7e000"
_SLUG = "testing-f75814278cc8-question-fixture"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_TICKET = {
    "id": _TID, "title": _SLUG,
    "intention": "testing: a fixture ticket for the f75814278cc8 proof",
    "outcomes": [{"n": 1, "claim": "testing: the widget is written", "writes_to": [], "reads": [],
                  "after": []}],
}
_STATE = {"workflow_and_state": "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED",
          "node_class": "code-seam"}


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
    """A scratch git commons (bare origin, live charter, a questions dir, one fixture ticket); the
    artifact door, the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_file import state_path
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-f758-question-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        self.tickets.mkdir()
        self.questions = self.commons / "questions"
        self.questions.mkdir()
        (self.questions / ".keep").write_text("", encoding="utf-8")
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


def _Q():
    from cairn.tools.question import question as Q   # at call time: hollow reverts this file
    return Q


def _ticket_questions(w) -> list:
    from cairn.tools.base.ticket_file import read_ticket
    return read_ticket(w.plan).get("questions")


def test_opening_a_house_question_is_one_ask_carrying_the_question_and_the_ticket():
    Q = _Q()
    w = _World("open")
    try:
        w.house()
        before = w.head_count()
        rec = Q.open_question(_TID, "testing: which door lands it?", "testing: the build needs it",
                              root=w.questions)
        asks = w.asks()
        assert len(asks) == 1, f"{len(asks)} asks for one open: {[list(a) for a in asks]}"
        qrel = f"questions/{rec['id']}.json"
        ask = asks[0]
        assert qrel in ask, f"the ask carries {list(ask)}, not {qrel}"
        # the ticket's questions field lives in its state file (the three-file ticket), so the
        # ticket end is whichever asked ticket file names the id
        ticket_side = [p for p in ask if p.startswith("tickets/") and rec["id"] in ask[p]["content"]]
        assert ticket_side, f"no asked ticket file names the question id: {list(ask)}"
        assert w.head_count() == before + 1, f"{w.head_count() - before} commits for one open"
        names = _git(w.commons, "show", "--name-only", "--format=%B", "HEAD")
        assert _TRAILER in names, f"the commit is not the machine's: {names!r}"
        for p in [qrel, *ticket_side]:
            assert p in names.split("\n"), f"{p} is not in the one commit: {names!r}"
        assert rec["id"] in (_ticket_questions(w) or []), \
            f"the ticket's questions read {_ticket_questions(w)}"
        assert w.dirty() == [], f"uncommitted commons files {w.dirty()}"
    finally:
        w.close()


def test_answering_a_house_question_is_one_ask_and_one_commit():
    Q = _Q()
    w = _World("answer")
    try:
        w.house()
        rec = Q.open_question(_TID, "testing: which door lands it?", "testing: the build needs it",
                              root=w.questions)
        before, asked = w.head_count(), len(w.bus.requests)
        Q.answer(rec["id"], "testing: the commons machine", spawned=[], root=w.questions)
        asks = w.asks()[asked:]
        assert len(asks) == 1, f"{len(asks)} asks for one answer: {[list(a) for a in asks]}"
        qrel = f"questions/{rec['id']}.json"
        assert qrel in asks[0], f"the answer's ask carries {list(asks[0])}"
        assert w.head_count() == before + 1, f"{w.head_count() - before} commits for one answer"
        shown = json.loads(_git(w.commons, "show", f"HEAD:{qrel}"))
        assert shown.get("resolved") is True and shown.get("answer") == "testing: the commons machine", \
            f"the committed record is {shown}"
        assert w.dirty() == [], f"uncommitted commons files {w.dirty()}"
    finally:
        w.close()


def test_a_scratch_question_writes_locally_and_asks_nothing():
    Q = _Q()
    w = _World("scratch")
    try:
        rec = Q.open_question(_TID, "testing: which door lands it?", "testing: the build needs it",
                              root=w.questions)
        Q.answer(rec["id"], "testing: locally", spawned=[], root=w.questions)
        assert w.bus.requests == [], f"a scratch question asked: {w.bus.requests}"
        got = json.loads((w.questions / f"{rec['id']}.json").read_text(encoding="utf-8"))
        assert got.get("resolved") is True, f"the scratch record is {got}"
        assert rec["id"] in (_ticket_questions(w) or []), \
            f"the scratch ticket's questions read {_ticket_questions(w)}"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["f75814278cc8"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['f75814278cc8']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
