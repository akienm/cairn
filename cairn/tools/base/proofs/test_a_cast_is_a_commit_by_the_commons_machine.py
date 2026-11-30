"""Proof for ticket 53bc5a4f001b: the cast door asks codemother's commons machine to land a ticket.

Outline 9.4.15 names codemother's commons machine the one writer of the house commons; 9.4.15.1
(Q#177) makes one act one request. A cast writes the berths it carries, the plan, the state file
and the log, so ``cast_ticket`` lands them with one ``commons_client.write_all`` (ticket
9e3cdcd69897): under the house commons one ask and one commit on main, or none of it; under a
scratch tickets_dir the client writes locally and asks nothing.

The world is the one cairn/devices/codemother/tools/commons_client/proofs/
test_many_writes_are_one_ask_and_one_commit_or_none.py builds: a scratch commons on ``main`` with a
bare origin and the live ticket charter committed, the artifact door pointed at it, and the real
``CommonsGate`` over it behind a stub bus. The client's house is pointed at the scratch commons and
``bus_client.reach`` at the stub, both restored in ``finally``.

    bin/cairn test cairn/tools/base/proofs/test_a_cast_is_a_commit_by_the_commons_machine.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"53bc5a4f001b": {
    "1": "test_a_house_cast_is_one_ask_and_its_files_are_in_the_one_commit_on_main",
    "2": "test_a_refused_cast_sends_no_ask_and_writes_nothing",
    "3": "test_a_scratch_cast_writes_locally_and_sends_no_ask",
}}

_WORKFLOW = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_VERB = "machines/commons/queueme"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _doc(tid: str, sorted_berth: str, intent_berth: str) -> dict:
    """A shaped ticket the cast door admits (the berth proof's fixture), one trail field."""
    return {
        "id": tid, "title": f"testing a cast is a commit {tid}", "date": "2026-11-30", "owner": "CC",
        "owning_intention": "cairn/tools/base/intention+why.json",
        "intention": "a fixture cast the commons machine must land as one commit.",
        "why": "Outline 9.4.15: the house commons has one writer.",
        "traces_to": "Law 6: one owner gates writes.",
        "how": "a fixture cast into a scratch commons.",
        "falsifier": {"clauses": [{"n": 1, "claim": "the cast is one commit"}]},
        "decisions": [{"n": 1, "text": "D1: a fixture decision.",
                       "writes_to": [], "reads": ["cairn/tools/base/transitions.py"]}],
        "bounds": {"in": [], "out": ["every other component"]},
        "measured": [{"when": "2026-11-30", "saw": "a fixture", "how": "this proof"}],
        "node_class": "code-seam", "workflow_and_state": _WORKFLOW,
        "watchme": "none, because its proof cairn/tools/base/proofs/"
                   "test_a_cast_is_a_commit_by_the_commons_machine.py is the whole of its correctness",
        "sorted_berth": sorted_berth, "intent_berth": intent_berth,
        "from_idea": "none, because a fixture; see cairn/tools/base/transitions.py",
    }


def _berths(base: Path, tid: str) -> tuple[Path, Path]:
    out = []
    for skill, doc in (("sorted", {"skill": "sorted", "answers": {"workflow": _WORKFLOW,
                                                                   "node_class": "code-seam"}}),
                       ("intent", {"skill": "intent", "mark": "café"})):
        p = base / "fired" / skill / f"{skill}-20261130T000000-{tid}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        out.append(p)
    return out[0], out[1]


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
    raise AssertionError(f"the cast asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons with a bare origin and the live ticket charter; the artifact door,
    the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        self.base = Path(tempfile.mkdtemp(prefix=f"cairn-cast-commit-proof-{label}-"))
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
        _git(self.commons, "add", "tickets/_charter+why.json")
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

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_cast_is_one_ask_and_its_files_are_in_the_one_commit_on_main():
    from cairn.tools.base.transitions import cast_ticket
    w = _World("house")
    try:
        w.house()
        tid = "53bc00000001"
        s, i = _berths(w.base, tid)
        before = w.head_count()
        p = cast_ticket(_doc(tid, str(s), str(i)), actor="proof-actor", tickets_dir=w.tickets)
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one cast"
        assert w.head_count() == before + 1, f"the cast landed as {w.head_count() - before} commits"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        _git(w.commons, "fetch", "-q", "origin")
        assert head == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        in_commit = set(_git(w.commons, "show", "--name-only", "--format=", head).split())
        rel = p.relative_to(w.commons).as_posix()
        want = {rel, rel[:-5] + ".state.json", rel[:-5] + ".log.jsonl",
                f"berths/sorted/{s.name}", f"berths/intent/{i.name}"}
        assert want <= in_commit, f"missing from the one commit: {sorted(want - in_commit)}"
        assert (w.commons / f"berths/intent/{i.name}").read_bytes() == i.read_bytes()
        log = [json.loads(x) for x in (w.commons / (rel[:-5] + ".log.jsonl")).read_text(
            encoding="utf-8").splitlines()]
        assert [x["field"] for x in log if x.get("kind") == "field"] == ["from_idea"], log
        state = json.loads((w.commons / (rel[:-5] + ".state.json")).read_text(encoding="utf-8"))
        assert state.get("workflow_and_state") == _WORKFLOW, state
        dirt = _git(w.commons, "status", "--porcelain", "--", "tickets").strip()
        assert dirt == "", f"the cast left an uncommitted ticket file: {dirt}"
    finally:
        w.close()


def test_a_refused_cast_sends_no_ask_and_writes_nothing():
    from cairn.tools.base.transitions import CastRefused, cast_ticket
    w = _World("refused")
    try:
        w.house()
        tid = "53bc00000002"
        s, i = _berths(w.base, tid)
        doc = _doc(tid, str(s), str(i))
        doc["owner"] = ""
        try:
            cast_ticket(doc, actor="proof-actor", tickets_dir=w.tickets)
            raise AssertionError("a doc with a blank owner cast")
        except CastRefused as exc:
            assert any("owner" in x for x in exc.lacks), exc.lacks
        assert w.bus.requests == [], f"a refused cast asked: {w.bus.requests}"
        assert list(w.tickets.glob(f"{tid}*")) == [], "a refused cast wrote a ticket file"
        assert not (w.commons / "berths").exists(), "a refused cast carried its berths"
        assert w.head_count() == 1, "a refused cast committed"
    finally:
        w.close()


def test_a_scratch_cast_writes_locally_and_sends_no_ask():
    from cairn.tools.base.transitions import cast_ticket
    w = _World("scratch")
    try:
        # the house stays the real one, so this scratch commons is not under it
        tid = "53bc00000003"
        s, i = _berths(w.base, tid)
        p = cast_ticket(_doc(tid, str(s), str(i)), actor="proof-actor", tickets_dir=w.tickets)
        assert w.bus.requests == [], f"a scratch cast asked: {w.bus.requests}"
        assert p.is_file() and p.with_name(p.name[:-5] + ".state.json").is_file()
        assert p.with_name(p.name[:-5] + ".log.jsonl").is_file()
        assert (w.commons / f"berths/sorted/{s.name}").read_bytes() == s.read_bytes()
        assert w.head_count() == 1, "a scratch cast committed"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["53bc5a4f001b"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['53bc5a4f001b']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
