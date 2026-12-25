"""Proof for ticket 446698ddf0ee: a refused database dial wakes the proxy through the box's own
bus, never through itself.

MEASURED 2026-12-24 21:03 on akienlivingroom (orchestrator). With CAIRN_BUS_HOME=<scratch>,
`bus serve --home <scratch> --scratch` ran BusDevice.scratch → store.scratch → connect →
ensure_database → _dial. The dial was refused at 127.0.0.1:5432, and the wake went to
ensure_bus at the SAME scratch home: a bus starting itself. 7 detached buses spawned in 14 s,
none wrote bus.port, and the parent saw only 'no bus process answered ... within 15s'.

The wake now asks the box's own bus (remote.live_home(), ticket 483c8f723d8b), and it carries
CAIRN_DB_WAKE_FROM in the env of any bus it starts. A dial that inherits that marker is inside
the chain it would start, so on a refusal it raises at once and names the loop.

  1. under a scratch CAIRN_BUS_HOME, with no PG socket and refused dials, the wake asks
     ensure_bus and RemoteBus for remote.live_home(), never the scratch home; ensure_bus's env
     carries CAIRN_DB_WAKE_FROM, and this process's os.environ does not.
  2. with CAIRN_DB_WAKE_FROM already in os.environ, a refused _dial raises OperationalError
     naming the loop and calls ensure_bus zero times.

Everything runs in-process: psycopg2.connect, remote.ensure_bus and remote.RemoteBus are
swapped for recorders. Nothing dials and no bus starts.

    bin/cairn test cairn/devices/db_domain/tools/client/proofs/test_a_wake_never_goes_through_the_bus_it_starts.py
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"446698ddf0ee": {
    "1": "test_the_wake_asks_the_boxs_own_bus_and_marks_only_the_child",
    "2": "test_a_dial_inside_the_wake_chain_raises_naming_the_loop",
}}

_MARK = "CAIRN_DB_WAKE_FROM"
_REFUSED = ('connection to server at "127.0.0.1", port 5432 failed: Connection refused\n'
            '\tIs the server running on that host and accepting TCP/IP connections?')


class _Conn:
    autocommit = False

    def close(self):
        pass


class _Bus:
    def __init__(self, calls, home):
        self._calls, self._home = calls, home

    def verbs(self, target, argv):
        self._calls.append(("verbs", str(self._home), target, list(argv)))
        return {"exit": 0, "text": "started", "data": None}


@contextlib.contextmanager
def _world(*, refusals, mark=None):
    """store under a scratch CAIRN_BUS_HOME, TCP loopback args, psycopg2.connect refused
    `refusals` times (None: always), ensure_bus and RemoteBus recording the home they are given."""
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.devices.db_domain.tools.client import store
    from cairn.tools.bus_client import remote
    import psycopg2
    scratch = scratch_dir("testing-446698ddf0ee-")
    calls: list = []
    dials = {"n": 0}

    def fake_connect(**kw):
        dials["n"] += 1
        if refusals is None or dials["n"] <= refusals:
            raise psycopg2.OperationalError(_REFUSED)
        return _Conn()

    def fake_ensure(home=None, *, scratch=False, env=None):
        calls.append(("ensure_bus", str(home) if home is not None else None, dict(env or {})))
        return {"ok": True}

    saved_env = {k: os.environ.get(k) for k in ("CAIRN_BUS_HOME", _MARK)}
    saved = {"connect": store.psycopg2.connect, "args": store._conn_args,
             "ensure": remote.ensure_bus, "remote": remote.RemoteBus,
             "woken": store._woken, "poll": store._WAKE_POLL}
    os.environ["CAIRN_BUS_HOME"] = str(scratch)
    if mark is None:
        os.environ.pop(_MARK, None)
    else:
        os.environ[_MARK] = mark
    store.psycopg2.connect = fake_connect
    store._conn_args = lambda: {"host": "127.0.0.1", "port": 5432, "passfile": "/nonexistent/pgpass"}
    remote.ensure_bus = fake_ensure
    remote.RemoteBus = lambda home=None, **k: _Bus(calls, home)
    store._woken = False
    store._WAKE_POLL = 0.01
    try:
        yield store, psycopg2, calls, dials, scratch, remote
    finally:
        store.psycopg2.connect = saved["connect"]
        store._conn_args = saved["args"]
        remote.ensure_bus = saved["ensure"]
        remote.RemoteBus = saved["remote"]
        store._woken = saved["woken"]
        store._WAKE_POLL = saved["poll"]
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(scratch, ignore_errors=True)


def test_the_wake_asks_the_boxs_own_bus_and_marks_only_the_child():
    with _world(refusals=2) as (store, psycopg2, calls, dials, scratch, remote):
        live = str(remote.live_home())
        assert live != str(scratch), f"live_home() answered the scratch home {scratch}"
        conn = store._dial("cairn")
        assert isinstance(conn, _Conn), conn
        ensures = [c for c in calls if c[0] == "ensure_bus"]
        wakes = [c for c in calls if c[0] == "verbs"]
        assert len(ensures) == 1, f"want one ensure_bus, got {calls}"
        assert ensures[0][1] == live, (
            f"ensure_bus was asked for {ensures[0][1]!r}, want the box's own bus home {live!r} "
            f"(scratch {scratch})")
        assert _MARK in ensures[0][2], f"ensure_bus's env carries no {_MARK}: {sorted(ensures[0][2])}"
        assert len(wakes) == 1 and wakes[0][1] == live, (
            f"RemoteBus was opened at {[w[1] for w in wakes]}, want [{live!r}]")
        assert _MARK not in os.environ, f"{_MARK} leaked into this process's os.environ"
    print("the wake asked the box's own bus and marked only the bus it would start")


def test_a_dial_inside_the_wake_chain_raises_naming_the_loop():
    with _world(refusals=None, mark="4242") as (store, psycopg2, calls, dials, scratch, remote):
        try:
            store._dial("cairn")
            raise AssertionError("a refused dial inside the wake chain connected")
        except psycopg2.OperationalError as exc:
            said = str(exc)
            assert "Connection refused" in said and "4242" in said and _MARK in said, (
                f"the refusal does not name the loop (marker {_MARK}, pid 4242): {said!r}")
        assert not [c for c in calls if c[0] == "ensure_bus"], f"ensure_bus was called: {calls}"
        assert dials["n"] == 1, f"the dial was retried {dials['n'] - 1} time(s) inside the loop"
    print("a dial inside the wake chain raised naming the loop and started no bus")


if __name__ == "__main__":
    failed = 0
    for _name in PROVES["446698ddf0ee"].values():
        try:
            globals()[_name]()
            print(f"PASS {_name}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_name}: {type(exc).__name__}: {exc}")
    raise SystemExit(1 if failed else 0)
