"""Proof for ticket 00ced7595a95: `cairn shutdown` ends this box's Claude Code sessions after their
slates land, then stops the system, and ends the caller's own session last.

Outline 5.3.4.2. Akien, 2026-11-30: "Stop Cairn + CC sessions".

NO TOOTH TOUCHES A LIVE SESSION (the orchestrator's bound, 2026-11-30): a live run would end
every Claude on the box. Teeth 1-4 call ``cycle.shutdown(seams)`` with every OS-touching callable
replaced: sessions, launchers and slates live in a scratch HOME; ``kill`` only records and marks a
fake pid dead; ``ask`` writes nothing or a fake slate; ``stop`` only records; the clock is fake.
Tooth 5 runs the wrapper as a subprocess whose HOME is a scratch folder holding no session
records, and only with ``-h`` or an unknown argument.

    python3 cairn/devices/cairn/proofs/test_shutdown_ends_the_sessions_after_their_slates_then_stops.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"00ced7595a95": {
    "1": "test_no_session_ends_before_its_slate_and_a_missing_slate_ends_nothing",
    "2": "test_the_callers_own_session_is_not_asked_and_without_a_fresh_slate_nothing_happens",
    "3": "test_the_do_not_restart_flag_stands_before_the_kill",
    "4": "test_others_then_stop_then_the_caller_last",
    "5": "test_the_wrapper_reaches_the_verb_and_refuses_what_it_does_not_know",
}}

T0 = datetime(2026, 11, 30, 12, 0, 0)
FLAG = "COMMAND_DO_NOT_RESTART.flag"


class _World:
    """A scratch HOME with fake sessions, each under a fake superclaude loop, and a slates dir.

    sessions: {name: (claude pid, loop pid, instance)}. ``caller`` names the session the command
    runs inside, or None for Akien's own shell."""

    def __init__(self, sessions: dict, caller: str | None = None) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-shutdown-proof-")
        self.home = self.base / "home"
        self.slates = self.base / "slates"
        self.slates.mkdir(parents=True)
        sd = self.home / ".claude" / "sessions"
        sd.mkdir(parents=True)
        self.sessions = sessions
        self.alive = set()
        self.parent = {}
        self.events: list[tuple] = []
        self.clock = [T0]
        self.slate_on_ask: set[str] = set()
        for name, (pid, loop, inst) in sessions.items():
            (sd / f"{pid}.json").write_text(json.dumps(
                {"pid": pid, "name": name, "kind": "interactive", "status": "idle"}), encoding="utf-8")
            lh = self.flags(inst)
            lh.mkdir(parents=True)
            (lh / "loop.pid").write_text(f"{loop}\n", encoding="utf-8")
            self.alive |= {pid, loop}
            self.parent[pid] = loop
        self.caller = caller
        self.chain = [99999, 99998] + ([sessions[caller][0]] if caller else []) + [1]

    def flags(self, inst: str) -> Path:
        return self.home / ".cairn" / "launchers" / "superclaude" / inst

    def slate(self, author: str, at: datetime) -> None:
        sid = f"proof-{author}-{at:%H%M%S}"
        (self.slates / f"{sid}.json").write_text(json.dumps(
            {"id": sid, "author": author, "written_at": at.strftime("%Y-%m-%dT%H:%M:%S")}),
            encoding="utf-8")

    def seams(self) -> dict:
        def ask(name):
            self.events.append(("ask", name))
            if name in self.slate_on_ask:
                self.slate(name, self.clock[0] + timedelta(seconds=30))

        def kill(pid, sig):
            name = next((n for n, v in self.sessions.items() if v[0] == pid), None)
            inst = self.sessions[name][2] if name else None
            armed = bool(inst) and (self.flags(inst) / FLAG).exists()
            self.events.append(("kill", name, armed))
            self.alive.discard(pid)

        def stop():
            self.events.append(("stop",))
            return 0

        def sleep(s):
            self.clock[0] += timedelta(seconds=s)

        return {"home": self.home, "slates": self.slates, "caller_chain": list(self.chain),
                "pid_alive": lambda p: p in self.alive, "parent": lambda p: self.parent.get(p),
                "ask": ask, "kill": kill, "stop": stop, "sleep": sleep,
                "now": lambda: self.clock[0]}

    def close(self) -> None:
        shutil.rmtree(self.base, ignore_errors=True)


def _two():
    return {"box_cc_weather": (5001, 5000, "weather"), "box_cc_orchestrator": (6001, 6000, "orchestrator")}


def test_no_session_ends_before_its_slate_and_a_missing_slate_ends_nothing():
    from cairn.devices.cairn import cycle
    w = _World(_two())
    try:
        w.slate_on_ask = {"box_cc_weather"}           # the orchestrator never writes one
        w.slate("box_cc_orchestrator", T0 - timedelta(minutes=5))   # an old slate does not count
        rc = cycle.shutdown(w.seams())
        assert rc == 1, f"a missing slate exited {rc}"
        kinds = [e[0] for e in w.events]
        assert "kill" not in kinds and "stop" not in kinds, w.events
        assert sorted(e[1] for e in w.events if e[0] == "ask") == sorted(_two()), w.events
        assert not any((w.flags(i) / FLAG).exists() for _, _, i in _two().values())
        # with both slates landing after the ask, both end, each after its own ask
        w2 = _World(_two())
        try:
            w2.slate_on_ask = set(_two())
            assert cycle.shutdown(w2.seams()) == 0, w2.events
            for name in _two():
                ia = w2.events.index(("ask", name))
                ik = next(i for i, e in enumerate(w2.events) if e[0] == "kill" and e[1] == name)
                assert ia < ik, w2.events
        finally:
            w2.close()
    finally:
        w.close()


def test_the_callers_own_session_is_not_asked_and_without_a_fresh_slate_nothing_happens():
    from cairn.devices.cairn import cycle
    sess = {**_two(), "box_cc_0": (7001, 7000, "0")}
    w = _World(sess, caller="box_cc_0")
    try:
        w.slate_on_ask = set(sess)
        w.slate("box_cc_0", T0 - timedelta(hours=2))  # stale: older than SLATE_FRESH_S
        rc = cycle.shutdown(w.seams())
        assert rc == 1, f"no fresh caller slate exited {rc}"
        assert w.events == [], f"it acted before refusing: {w.events}"
        w.slate("box_cc_0", T0 - timedelta(minutes=10))
        assert cycle.shutdown(w.seams()) == 0, w.events
        assert ("ask", "box_cc_0") not in w.events, w.events
    finally:
        w.close()


def test_the_do_not_restart_flag_stands_before_the_kill():
    from cairn.devices.cairn import cycle
    sess = {**_two(), "box_cc_0": (7001, 7000, "0")}
    w = _World(sess, caller="box_cc_0")
    try:
        w.slate_on_ask = set(sess)
        w.slate("box_cc_0", T0 - timedelta(minutes=1))
        assert cycle.shutdown(w.seams()) == 0, w.events
        kills = [e for e in w.events if e[0] == "kill"]
        assert sorted(k[1] for k in kills) == sorted(sess), kills
        assert all(k[2] for k in kills), f"a claude was killed before its flag stood: {kills}"
    finally:
        w.close()


def test_others_then_stop_then_the_caller_last():
    from cairn.devices.cairn import cycle
    sess = {**_two(), "box_cc_0": (7001, 7000, "0")}
    w = _World(sess, caller="box_cc_0")
    try:
        w.slate_on_ask = set(sess)
        w.slate("box_cc_0", T0 - timedelta(minutes=1))
        assert cycle.shutdown(w.seams()) == 0, w.events
        acts = [e[:2] for e in w.events if e[0] in ("kill", "stop")]
        assert acts[-1] == ("kill", "box_cc_0"), acts
        assert acts[-2] == ("stop",), acts
        assert sorted(a[1] for a in acts[:-2]) == sorted(_two()), acts
        # from a plain shell: the sessions, then stop
        w2 = _World(_two())
        try:
            w2.slate_on_ask = set(_two())
            assert cycle.shutdown(w2.seams()) == 0
            assert [e[0] for e in w2.events if e[0] in ("kill", "stop")] == ["kill", "kill", "stop"]
        finally:
            w2.close()
    finally:
        w.close()


def test_the_wrapper_reaches_the_verb_and_refuses_what_it_does_not_know():
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("cairn-shutdown-proof-bin-")
    try:
        env = {**os.environ, "HOME": str(base)}       # no session records here: nothing to end
        for argv in (["shutdown", "-h"], ["cairn", "shutdown", "--help"]):
            r = subprocess.run([str(REPO / "bin" / "cairn"), *argv], capture_output=True, text=True,
                               env=env, timeout=120)
            assert r.returncode == 0 and "usage: cairn shutdown" in r.stdout, (argv, r.returncode, r.stdout, r.stderr)
        r = subprocess.run([str(REPO / "cairn" / "devices" / "cairn" / "bin" / "shutdown"), "now"],
                           capture_output=True, text=True, env=env, timeout=120)
        assert r.returncode == 2 and "now" in r.stderr, (r.returncode, r.stderr)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main() -> int:
    failed = 0
    for name in PROVES["00ced7595a95"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['00ced7595a95']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
