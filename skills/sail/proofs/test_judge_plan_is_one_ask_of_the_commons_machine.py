"""Proof for ticket 60b464d02423: judge_plan's write lands the judged plan's retired-line and field
log lines together with the plan rewrite in one ``commons_client.write_all``, so under the house
commons it is one ask of codemother's commons machine and one commit on main (outline 9.4.15.1).

Measured 2026-11-30: skills/sail/judge_plan.py:185-193 appended decision_retired and field lines
to a ticket's log, then rewrote the plan at :194: one act, two local door writes in the house
commons.

The world is 53bc5a4f001b's: a scratch git commons with a bare origin and the live ticket charter,
the artifact door, the client's house and ``bus_client.reach`` pointed at it, restored in
``finally``. The stub bus answers by running the real ``CommonsGate.queueme`` on a joined thread.

    bin/cairn test skills/sail/proofs/test_judge_plan_is_one_ask_of_the_commons_machine.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"60b464d02423": {
    "1": "test_a_judged_house_ticket_is_one_ask_and_one_commit",
    "2": "test_a_packet_with_a_lack_asks_nothing_and_writes_nothing",
    "3": "test_a_scratch_ticket_writes_locally_and_asks_nothing",
}}

_TID = "60b4f0a7e000"
_SLUG = "testing-60b464d02423-judge-plan-fixture"
_VERB = "machines/commons/queueme"
_TRAILER = "Commons-Writer: codemother"
_READ = "skills/sail/SKILL.md"
_CLAIMS = ["the reader sees every claim", "the old shape reads as before"]
_HOW = "D3: keep the one door"
_CONFLICT = "D4: also rewrite the inbox, superseded by 8f3d"
_PLAN = {
    "id": _TID, "title": "testing-60b464d02423-judge-plan-fixture",
    "bounds": {"in": ["skills/x.py", "skills/p.py", "skills/inbox.py"], "out": ["the rest"]},
    "measured": [{"when": "2026-11-30", "saw": "a scratch ticket", "how": "written by this proof"}],
    "falsifier": {"clauses": [{"n": i, "claim": c} for i, c in enumerate(_CLAIMS, 1)],
                  "horizon": "the next build"},
    "decisions": [
        {"n": 1, "text": "D1: read through the plan view", "writes_to": ["skills/x.py"],
         "reads": [_READ], "by": "CC at cast"},
        {"n": 2, "text": "D2: the red-first proof", "writes_to": ["skills/p.py"], "reads": [_READ]},
        {"n": 3, "text": _HOW, "writes_to": [], "reads": [], "by": "Akien"},
        {"n": 4, "text": _CONFLICT, "writes_to": ["skills/inbox.py"], "reads": []}],
}
_PACKET = {"1": {"claim": _CLAIMS[0]}, "2": {"claim": _CLAIMS[1]}, "3": {"constraint": True},
           "conflicts": [{"n": 4, "disposition": "log", "why": "superseded"}]}
_LACKING = {"1": {"claim": _CLAIMS[0]}, "3": {"constraint": True},
            "conflicts": [{"n": 4, "disposition": "log", "why": "superseded"}]}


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
    """A scratch git commons (bare origin, live charter, one decisions-plan fixture ticket); the
    artifact door, the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-60b4-judge-plan-proof-{label}-")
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
        self.plan.write_text(json.dumps(_PLAN, indent=2) + "\n", encoding="utf-8")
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

    def files(self) -> dict:
        return {p.name: p.read_bytes() for p in sorted(self.tickets.glob(f"{_TID}-*"))}

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _J():
    from skills.sail import judge_plan as J   # at call time: hollow reverts this file
    return J


def _log_lines(text: str) -> list[tuple]:
    out = []
    for ln in text.splitlines():
        if ln.strip():
            x = json.loads(ln)
            out.append((x.get("kind"), x.get("field") or (x.get("decision") or {}).get("n")))
    return out


def test_a_judged_house_ticket_is_one_ask_and_one_commit():
    J = _J()
    w = _World("judged")
    try:
        w.house()
        before = w.head_count()
        r = J.apply(w.plan, _PACKET)
        assert r["written"], f"not written: {r['lacks']}"
        asks = w.asks()
        assert len(asks) == 1, f"{len(asks)} asks for one judgement: {[list(a) for a in asks]}"
        ask = asks[0]
        assert set(ask) == {w.rel(w.log()), w.rel(w.plan)}, f"the ask carries {list(ask)}"
        assert _log_lines(ask[w.rel(w.log())]["content"]) == \
            [("decision_retired", 4), ("field", "falsifier")], \
            f"the asked log is {ask[w.rel(w.log())]['content']!r}"
        plan = json.loads(ask[w.rel(w.plan)]["content"])
        assert "decisions" not in plan and [o["n"] for o in plan["outcomes"]] == [1, 2], \
            f"the asked plan is not the judged one: {plan}"
        assert w.head_count() == before + 1, f"{w.head_count() - before} commits for one judgement"
        body = _git(w.commons, "log", "-1", "--format=%B")
        assert _TRAILER in body, f"the commit is not the machine's: {body!r}"
        assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
            "the commit did not land on main"
        assert w.dirty() == [], f"uncommitted commons files {w.dirty()}"
        assert w.plan.read_text(encoding="utf-8") == ask[w.rel(w.plan)]["content"], \
            "the plan on disk is not the plan asked"
    finally:
        w.close()


def test_a_packet_with_a_lack_asks_nothing_and_writes_nothing():
    J = _J()
    w = _World("lacking")
    try:
        w.house()
        before, files = w.head_count(), w.files()
        r = J.apply(w.plan, _LACKING)
        assert not r["written"] and any("line 2 is unjudged" in lk for lk in r["lacks"]), r
        assert w.bus.requests == [], f"a lacking packet asked: {w.bus.requests}"
        assert w.files() == files and w.head_count() == before and w.dirty() == [], \
            "a lacking packet wrote something"
    finally:
        w.close()


def test_a_scratch_ticket_writes_locally_and_asks_nothing():
    J = _J()
    w = _World("scratch")
    try:
        r = J.apply(w.plan, _PACKET)
        assert r["written"], f"not written: {r['lacks']}"
        assert w.bus.requests == [], f"a scratch judgement asked: {w.bus.requests}"
        plan = json.loads(w.plan.read_text(encoding="utf-8"))
        assert [o["n"] for o in plan["outcomes"]] == [1, 2], f"the scratch plan is {plan}"
        assert _log_lines(w.log().read_text(encoding="utf-8")) == \
            [("decision_retired", 4), ("field", "falsifier")], "the scratch log is not written"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["60b464d02423"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['60b464d02423']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
