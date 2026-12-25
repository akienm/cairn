"""Proof for ticket c1a9a91cf7a5 — the database proxy tells its relay from a stranger reusing its pid.

Measured 2026-12-25 on akienyoga9i: ~/.cairn/devices/dbproxy/0/relay.json read {pid 848, state
listening, since 2026-12-08T14:54:52}; nothing listened on 5432; pid 848 was svchost, started
2026-12-15 after a reboot. The proxy read the stranger as its relay: `start` spawned nothing and
said nothing, every codemother gate call failed "still refused 60s after waking the database
proxy", and `stop` would have terminated svchost.

1. over a record whose pid is a live child process but whose created differs, pid_alive answers
   False, the face's wake spawns (through a recording spawner), and the shim's stop kills nothing;
2. over a record whose (pid, created) match a live child process, pid_alive answers True;
3. over a record with no created field, pid_alive answers False;
4. the relay writes its own creation time as created in relay.json when it listens.

In-process: the "stranger" and the "relay" are a sleeping child of this proof (killed after), the
relay record lives at a scratch path (record_path is swapped), spawns and kills are recorders,
and the shim's last_known snapshot is kept off disk.

    bin/cairn test cairn/devices/dbproxy/proofs/test_a_reused_pid_is_not_the_relay.py
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"c1a9a91cf7a5": {
    "1": "test_a_stranger_on_the_pid_is_not_the_relay",
    "2": "test_the_relay_itself_reads_alive",
    "3": "test_a_record_without_created_reads_not_alive",
    "4": "test_the_relay_records_its_creation_time_when_it_listens",
}}

# Measured wall on akienyoga9i 2026-12-25: under 3 s for all four; x1.5 floored at 30 s.
PROOF_TIMEOUT_S = 30


@contextlib.contextmanager
def _child():
    """A live process this proof owns, standing in for whoever holds the recorded pid."""
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        yield p.pid
    finally:
        p.kill()
        p.wait()


@contextlib.contextmanager
def _record_at(record: dict):
    from cairn.devices.dbproxy import __main__ as relay_main
    rec = scratch_dir("dbproxy-c1a9-") / "relay.json"
    rec.write_text(json.dumps(record))
    saved = relay_main.record_path
    relay_main.record_path = lambda: rec
    try:
        yield rec
    finally:
        relay_main.record_path = saved


class _Proc:
    pid = 424242


def test_a_stranger_on_the_pid_is_not_the_relay():
    from cairn.devices.dbproxy.device import DatabaseProxyDevice, pid_alive, process_created
    from cairn.devices.dbproxy.shim import DatabaseProxyShim
    with _child() as pid:
        real = process_created(pid)
        assert real is not None, "the creation time of a live child must be readable"
        record = {"state": "listening", "pid": pid, "created": real + 1}
        assert pid_alive(pid, record["created"]) is False
        with _record_at(record):
            spawns: list = []
            face = DatabaseProxyDevice(popen=lambda argv, **kw: spawns.append(argv) or _Proc())
            assert len(spawns) == 1, f"the face's wake spawned {len(spawns)} relays over a stranger"
            assert face.state()["state"] == "stopped", face.state()
            kills: list = []
            shim = DatabaseProxyShim(bus=None)
            shim._persist_last_known = lambda: None
            shim._read_last_known = lambda: None
            shim._kill = lambda p: kills.append(p)
            out = shim.resolve(["stop"])
            assert kills == [], f"stop signalled the stranger: {kills}"
            assert out["text"] == "database is not running", out


def test_the_relay_itself_reads_alive():
    from cairn.devices.dbproxy.device import pid_alive, process_created
    with _child() as pid:
        assert pid_alive(pid, process_created(pid)) is True


def test_a_record_without_created_reads_not_alive():
    from cairn.devices.dbproxy.device import pid_alive
    with _child() as pid:
        record = {"state": "listening", "pid": pid}
        assert pid_alive(record["pid"], record.get("created")) is False


def test_the_relay_records_its_creation_time_when_it_listens():
    from cairn.devices.dbproxy import __main__ as relay_main
    from cairn.devices.dbproxy import forward
    from cairn.devices.dbproxy.device import process_created

    class _Relay:
        connections = 0
        refused = 0
        on_change = None

        def __init__(self, listen, upstream):
            pass

        def serve_forever(self):
            return None

    saved = forward.Relay
    forward.Relay = _Relay
    try:
        with _record_at({}) as rec:
            assert relay_main.main() == 0
            written = json.loads(rec.read_text())
    finally:
        forward.Relay = saved
    assert written["state"] == "listening", written
    assert written["pid"] == os.getpid(), written
    assert "created" in written, f"the relay record carries no created: {written}"
    assert written["created"] == process_created(os.getpid()), written


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
