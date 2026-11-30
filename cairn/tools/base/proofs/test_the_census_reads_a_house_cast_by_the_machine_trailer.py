"""Proof for ticket be1746341e9d: the cast census reads a house cast by the commons machine's
commit trailer, not by a ``cast_ticket`` frame on the writing stack.

53bc5a4f001b made ``cast_ticket`` hand a house cast to codemother's commons machine, which
writes in its own process (gate.py ``_run``), so the plan's first journal entry no longer
carries transitions.py's ``cast_ticket`` frame. ``cast.classify`` read only that frame, so every
house cast read ``journaled_beside``. Measured 2026-11-30: the census classed be1746341e9d
itself, the first live house cast, ``journaled_beside``.

The world is 53bc5a4f001b's (cairn/tools/base/proofs/test_a_cast_is_a_commit_by_the_commons_
machine.py): a scratch git commons with a bare origin and the live ticket charter, the artifact
door, the client's house and ``bus_client.reach`` pointed at it, restored in ``finally``. The
stub bus answers by running the real ``CommonsGate.queueme`` on a ``threading.Thread`` and
joining it, so no ``cast_ticket`` frame is on the writing stack, as with the live machine in
its own process.

    bin/cairn test cairn/tools/base/proofs/test_the_census_reads_a_house_cast_by_the_machine_trailer.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"be1746341e9d": {
    "1": "test_a_house_cast_classes_through_the_door",
    "2": "test_another_askers_ticket_file_classes_journaled_beside",
    "3": "test_a_scratch_cast_still_classes_through_the_door",
    "4": "test_the_probe_counts_the_house_cast_through_the_door",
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
    """A shaped ticket the cast door admits (53bc5a4f001b's fixture)."""
    return {
        "id": tid, "title": f"testing the census reads a house cast {tid}", "date": "2026-11-30",
        "owner": "CC", "owning_intention": "cairn/tools/base/intention+why.json",
        "intention": "a fixture cast the census must class through the door.",
        "why": "Outline 9.4.15: the house commons has one writer.",
        "traces_to": "Law 3: nothing is known until measured.",
        "how": "a fixture cast into a scratch commons.",
        "falsifier": {"clauses": [{"n": 1, "claim": "the cast classes through the door"}]},
        "decisions": [{"n": 1, "text": "D1: a fixture decision.",
                       "writes_to": [], "reads": ["cairn/tools/base/cast.py"]}],
        "bounds": {"in": [], "out": ["every other component"]},
        "measured": [{"when": "2026-11-30", "saw": "a fixture", "how": "this proof"}],
        "node_class": "code-seam", "workflow_and_state": _WORKFLOW,
        "watchme": "none, because its proof cairn/tools/base/proofs/"
                   "test_the_census_reads_a_house_cast_by_the_machine_trailer.py is the whole "
                   "of its correctness",
        "sorted_berth": sorted_berth, "intent_berth": intent_berth,
        "from_idea": "none, because a fixture; see cairn/tools/base/cast.py",
    }


def _berths(base: Path, tid: str) -> tuple[Path, Path]:
    out = []
    for skill, doc in (("sorted", {"skill": "sorted", "answers": {"workflow": _WORKFLOW,
                                                                   "node_class": "code-seam"}}),
                       ("intent", {"skill": "intent"})):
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
    raise AssertionError(f"asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons with a bare origin and the live ticket charter; the artifact door,
    the client's house and ``bus_client.reach`` pointed at it until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        self.base = Path(tempfile.mkdtemp(prefix=f"cairn-census-trailer-proof-{label}-"))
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

    def cast(self, tid: str) -> str:
        from cairn.tools.base.transitions import cast_ticket
        s, i = _berths(self.base, tid)
        p = cast_ticket(_doc(tid, str(s), str(i)), actor="proof-actor", tickets_dir=self.tickets)
        return p.relative_to(self.commons).as_posix()

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def _first_entry(commons: Path, rel: str) -> dict:
    from cairn.tools.artifact import artifact
    return next(e for e in artifact.read_trail(commons) if e.get("path") == rel)


def test_a_house_cast_classes_through_the_door():
    from cairn.tools.base.cast import sweep_casts
    w = _World("house")
    try:
        w.house()
        rel = w.cast("be1700000001")
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one cast"
        stack = _first_entry(w.commons, rel).get("stack") or []
        assert not any("cast_ticket" in str(f) for f in stack), \
            f"the world is wrong: a cast_ticket frame is on the machine's writing stack: {stack}"
        got = sweep_casts(w.commons)["tickets"].get(rel)
        assert got == "through_the_door", f"the house cast {rel} classed {got!r}"
    finally:
        w.close()


def test_another_askers_ticket_file_classes_journaled_beside():
    from cairn.tools.base.cast import sweep_casts
    w = _World("beside")
    try:
        w.house()
        rel = "tickets/be1700000002-landed-by-another-asker.json"
        w._client.write(w.commons / rel, "cast", json.dumps({"id": "be1700000002"}, indent=2) + "\n",
                        "a hand lands a ticket file through the machine")
        assert len(w.bus.requests) == 1, "the write did not ride the machine"
        trailer = _git(w.commons, "log", "-1", "--format=%B")
        assert "Commons-Writer: codemother" in trailer, f"the world is wrong: {trailer!r}"
        got = sweep_casts(w.commons)["tickets"].get(rel)
        assert got == "journaled_beside", f"another asker's ticket file classed {got!r}"
    finally:
        w.close()


def test_a_scratch_cast_still_classes_through_the_door():
    from cairn.tools.base.cast import sweep_casts
    w = _World("scratch")
    try:
        # the house stays the real one, so this scratch commons is written locally
        rel = w.cast("be1700000003")
        assert w.bus.requests == [], f"a scratch cast asked: {w.bus.requests}"
        got = sweep_casts(w.commons)["tickets"].get(rel)
        assert got == "through_the_door", f"the scratch cast {rel} classed {got!r}"
    finally:
        w.close()


def test_the_probe_counts_the_house_cast_through_the_door():
    from cairn.tools.base.probes.the_casting_door_has_callers import survey_the_casts
    w = _World("probe")
    try:
        w.house()
        rel = w.cast("be1700000004")
        s = survey_the_casts(w.commons)
        # the cast's plan, state and log are each a tickets/ creation in the machine's one commit
        assert s["journaled_beside"] == [], f"the probe put the house cast's files beside: {s}"
        assert s["through_the_door"] >= 1 and s["through_the_door"] == s["arrivals"], \
            f"the probe did not count the house cast through the door: {s}"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["be1746341e9d"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['be1746341e9d']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
