"""Proof for ticket 90ee4aae8ec3: each rehearsal act that writes a ticket's log lines together with a
second commons file lands both in one ``commons_client.write_all``, so under the house commons it is
one ask of codemother's commons machine and one commit on main (outline 9.4.15.1).

Measured 2026-11-30: the clean pass (its pointer line, then its record), decide (its retired lines,
then the plan) and retire (its lines, then the plan) each wrote two commons files through two local
door writes, and the 2026-11-30 --decide on 73b68bf50b28 left the plan and a new log uncommitted in
the house commons.

The world is 53bc5a4f001b's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a joined thread.
The reader is a stub replaying a recorded clean tree.

    bin/cairn test cairn/machines/rehearsal/proofs/test_a_rehearsal_act_is_one_ask_of_the_commons_machine.py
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

PROVES = {"90ee4aae8ec3": {
    "1": "test_a_decide_that_supersedes_is_one_ask_and_one_commit",
    "2": "test_a_retire_is_one_ask_and_one_commit",
    "3": "test_a_clean_pass_is_one_ask_and_one_commit",
    "4": "test_a_decide_on_a_scratch_ticket_writes_locally_and_asks_nothing",
}}

_TID = "90eef0a7e000"
_SLUG = "testing-90ee4aae8ec3-a-rehearsal-act-fixture"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_TICKET = {
    "id": _TID, "title": "testing-90ee4aae8ec3-a-rehearsal-act-fixture",
    "intention": "testing: a fixture ticket for the 90ee4aae8ec3 proof",
    "decisions": [{"n": 1, "text": "write the widget", "by": "cc"},
                  {"n": 2, "text": "prove the widget", "by": "cc"}],
}
_STATE = {"workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED",
          "node_class": "code-seam"}
_CLEAN = {"nodes": [{"step": s, "state": "builds", "missing": "", "confidence": 0.9}
                    for s in ("D1", "D2")]}


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Stub:
    def __call__(self, text, schema_doc):
        return json.loads(json.dumps(_CLEAN)), {"model": "stub", "cost_usd": 0.0, "duration_ms": 1}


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
    """A scratch git commons (bare origin, live charter, one fixture ticket); the artifact door,
    the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-90ee-rehearsal-proof-{label}-")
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


def _R():
    from cairn.machines.rehearsal import rehearsal as R   # at call time: hollow reverts this file
    return R


def _one_landed_commit(w: _World, before: int, what: str) -> dict:
    asks = w.asks()
    assert len(asks) == 1, f"{what}: {len(asks)} asks for one act: {[list(a) for a in asks]}"
    assert w.head_count() == before + 1, f"{what}: {w.head_count() - before} commits for one act"
    body = _git(w.commons, "log", "-1", "--format=%B")
    assert _TRAILER in body, f"{what}: the commit is not the machine's: {body!r}"
    assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
        f"{what}: the commit did not land on main"
    assert w.dirty() == [], f"{what}: uncommitted commons files {w.dirty()}"
    return asks[0]


def _log_kinds(text: str) -> list[tuple[str, int | None]]:
    out = []
    for ln in text.splitlines():
        if ln.strip():
            x = json.loads(ln)
            out.append((x.get("kind"), (x.get("decision") or {}).get("n")))
    return out


def test_a_decide_that_supersedes_is_one_ask_and_one_commit():
    R = _R()
    w = _World("decide")
    try:
        w.house()
        before = w.head_count()
        entry = R.decide(_TID, "unlisted: lint", "lint the widget", by="cc", root=w.commons,
                         supersedes=[2])
        ask = _one_landed_commit(w, before, "decide")
        assert set(ask) == {w.rel(w.log()), w.rel(w.plan)}, f"decide: the ask carries {list(ask)}"
        assert ("decision_retired", 2) in _log_kinds(ask[w.rel(w.log())]["content"]), \
            f"decide: the asked log carries no retired D2: {ask[w.rel(w.log())]['content']}"
        ns = [d["n"] for d in json.loads(ask[w.rel(w.plan)]["content"])["decisions"]]
        assert ns == [1, entry["n"]], f"decide: the asked plan carries {ns}"
        assert w.plan.read_text(encoding="utf-8") == ask[w.rel(w.plan)]["content"], \
            "decide: the plan on disk is not the plan asked"
    finally:
        w.close()


def test_a_retire_is_one_ask_and_one_commit():
    R = _R()
    w = _World("retire")
    try:
        w.house()
        before = w.head_count()
        R.retire(_TID, [2], by="cc", because="folded into D1", into=1, root=w.commons)
        ask = _one_landed_commit(w, before, "retire")
        assert set(ask) == {w.rel(w.log()), w.rel(w.plan)}, f"retire: the ask carries {list(ask)}"
        assert _log_kinds(ask[w.rel(w.log())]["content"]) == [("decision_retired", 2)], \
            f"retire: the asked log is {ask[w.rel(w.log())]['content']!r}"
        ns = [d["n"] for d in json.loads(ask[w.rel(w.plan)]["content"])["decisions"]]
        assert ns == [1], f"retire: the asked plan carries {ns}"
    finally:
        w.close()


def test_a_clean_pass_is_one_ask_and_one_commit():
    R = _R()
    w = _World("clean")
    try:
        w.house()
        plan_before = w.plan.read_bytes()
        before = w.head_count()
        rec = R.rehearse(_TID, reader=_Stub(), root=w.commons, repo=w.base / "no-repo")
        assert rec["clean"], rec["gaps"]
        ask = _one_landed_commit(w, before, "clean pass")
        assert set(ask) == {w.rel(w.log()), rec["record"]}, f"clean pass: the ask carries {list(ask)}"
        assert _log_kinds(ask[w.rel(w.log())]["content"]) == [("rehearsal", None)], \
            f"clean pass: the asked log is {ask[w.rel(w.log())]['content']!r}"
        assert json.loads(ask[w.rel(w.log())]["content"])["record"] == rec["record"], \
            "clean pass: the pointer line does not name the record"
        assert w.plan.read_bytes() == plan_before, "clean pass: the plan's bytes moved"
        assert json.loads(ask[rec["record"]]["content"])["ticket_sha256"] == R._sha(plan_before), \
            "clean pass: the record does not hash the plan the lane will see"
    finally:
        w.close()


def test_a_decide_on_a_scratch_ticket_writes_locally_and_asks_nothing():
    R = _R()
    w = _World("scratch")
    try:
        entry = R.decide(_TID, "unlisted: lint", "lint the widget", by="cc", root=w.commons,
                         supersedes=[2])
        assert w.bus.requests == [], f"a scratch decide asked: {w.bus.requests}"
        ns = [d["n"] for d in json.loads(w.plan.read_text(encoding="utf-8"))["decisions"]]
        assert ns == [1, entry["n"]], f"the scratch plan carries {ns}"
        assert ("decision_retired", 2) in _log_kinds(w.log().read_text(encoding="utf-8")), \
            "the scratch log carries no retired D2"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["90ee4aae8ec3"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['90ee4aae8ec3']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
