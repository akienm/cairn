"""Proof for ticket e9585e66f1b1 "no client shuts down the live home's bus".

MEASURED 2026-12-07 on akiendelllinux (trouble a-proof-run-outside-its-seal-shuts-down-the-live-bus,
~/.cairn/logs/cc/0/20261207.171715.417328.cc.raise_trouble.json): a client that found the live bus
stale sent it shutdown (remote.py ``_replace``) and 0131bceeb193's PROVEME crossing lost its socket
mid-request. A client cannot see what the bus holds. Since ticket 503a3f419f29 the live bus, stale
by its code, serves on and ends itself once drained, and the next client's ensure_bus starts the new
code. So at the live home no client sends shutdown, from any root, the house's own included: a stale
answer there raises BusStale, naming the rule and the way out (``CAIRN_BUS_HOME=<scratch home>``).
A scratch home's stale bus is still replaced, as before.

  1. test_the_house_roots_client_sends_no_shutdown: the house root resolves to this client's own
     root; through RemoteBus._call a stale live bus raises BusStale naming the self-end and
     CAIRN_BUS_HOME=, and no shutdown is sent;
  2. test_ensure_bus_sends_no_shutdown_at_the_live_home: ensure_bus at the live home finding stale
     raises BusStale, sends no shutdown and spawns nothing;
  3. test_no_house_root_and_the_callers_own_root_sends_no_shutdown: no house root resolves and the
     stale bus serves this client's own root: BusStale, no shutdown;
  4. test_a_scratch_home_is_still_replaced: a scratch home's stale bus gets one shutdown.

The wire is replaced for the call (remote.exchange records and answers, so nothing dials),
``subprocess.run`` is replaced so no systemctl runs, and ``_spawn`` raises, so a build that still
replaced could never start a bus at the live home.

    bin/cairn test cairn/tools/bus_client/proofs/test_no_client_shuts_down_the_live_bus.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"e9585e66f1b1": {
    "1": "test_the_house_roots_client_sends_no_shutdown",
    "2": "test_ensure_bus_sends_no_shutdown_at_the_live_home",
    "3": "test_no_house_root_and_the_callers_own_root_sends_no_shutdown",
    "4": "test_a_scratch_home_is_still_replaced",
}, "fe659025ec2b": {
    "1": "test_no_house_root_and_the_callers_own_root_sends_no_shutdown",
}}

_ENV = "CAIRN_BUS_CLIENT_HOUSE_ROOT"


def _wired(monkeypatch, *, house: str | None):
    """Replace the wire, systemctl and the spawn; the stale bus serves this client's own root.
    ``house`` None: no house root resolves. Returns (remote, sent)."""
    from cairn.tools.bus_client import remote
    sent: list[dict] = []
    state = {"down": False}

    def exchange(req, h=None, timeout=None):
        sent.append(dict(req))
        if req.get("op") == "shutdown":
            state["down"] = True
            return {"ok": True, "json": {"stopping": True}}
        if state["down"]:
            raise ConnectionRefusedError("testing-a3: the replaced bus is gone")
        return {"ok": False, "stale": True, "root": str(remote._CLASS_ROOT)}

    def no_spawn(*a, **k):
        raise RuntimeError("testing-a3: this proof never spawns a bus")

    def no_distribution(name):
        raise remote.importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(remote, "exchange", exchange)
    monkeypatch.setattr(remote, "_spawn", no_spawn)
    if hasattr(remote, "_house_file"):  # ticket 08597a245068: a standing declaration outranks the env
        monkeypatch.setattr(remote, "_house_file", lambda: Path("/nonexistent/testing-a3-no-declaration.json"))
    if hasattr(remote, "_declared_house"):  # ticket fe659025ec2b: _house_root reads the declaration here, not via _house_file
        monkeypatch.setattr(remote, "_declared_house", lambda: (None, None))
    monkeypatch.setattr(remote.subprocess, "run",
                        lambda args, *a, **k: remote.subprocess.CompletedProcess(args, 1, "", ""))
    if house is None:
        monkeypatch.delenv(_ENV, raising=False)
        monkeypatch.setattr(remote.importlib.metadata, "distribution", no_distribution)
        assert remote._house_root() is None, "testing-a3: the house root still resolves"
    else:
        monkeypatch.setenv(_ENV, house)
    return remote, sent


def _shutdowns(sent) -> int:
    return sum(1 for r in sent if r.get("op") == "shutdown")


def _raises_stale(remote, sent, call) -> str:
    try:
        call()
    except remote.BusStale as exc:
        return str(exc)
    raise AssertionError(f"a stale live bus did not raise BusStale: {sent!r}")


def test_the_house_roots_client_sends_no_shutdown(monkeypatch):
    from cairn.tools.bus_client import remote as r
    remote, sent = _wired(monkeypatch, house=str(r._CLASS_ROOT))
    said = _raises_stale(remote, sent, lambda: remote.RemoteBus(remote._live_home()).stats())
    assert _shutdowns(sent) == 0, f"the house root's client sent shutdown to the live bus: {sent!r}"
    assert "ends itself" in said, f"the refusal does not say the bus ends itself: {said}"
    assert "CAIRN_BUS_HOME=" in said, f"the refusal does not say the way out: {said}"


def test_ensure_bus_sends_no_shutdown_at_the_live_home(monkeypatch):
    from cairn.tools.bus_client import remote as r
    remote, sent = _wired(monkeypatch, house=str(r._CLASS_ROOT))
    _raises_stale(remote, sent, lambda: remote.ensure_bus(remote._live_home()))
    assert _shutdowns(sent) == 0, f"ensure_bus sent shutdown to the live bus: {sent!r}"


def test_no_house_root_and_the_callers_own_root_sends_no_shutdown(monkeypatch):
    remote, sent = _wired(monkeypatch, house=None)
    _raises_stale(remote, sent, lambda: remote.RemoteBus(remote._live_home()).stats())
    assert _shutdowns(sent) == 0, f"the caller's own root sent shutdown to the live bus: {sent!r}"


def test_a_scratch_home_is_still_replaced(monkeypatch):
    from cairn.tools.bus_client import remote as r
    from cairn.tools.scratch.scratch import scratch_dir
    remote, sent = _wired(monkeypatch, house=str(r._CLASS_ROOT))
    remote._replace(Path(scratch_dir("testing-a3-home-")), str(r._CLASS_ROOT))
    assert _shutdowns(sent) == 1, f"a scratch home's stale bus was not replaced: {sent!r}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
