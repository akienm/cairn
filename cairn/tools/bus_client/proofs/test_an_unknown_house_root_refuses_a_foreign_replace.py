"""Proof for ticket df67dc4d0e0b "the foreign-replace guard fails closed when the house root is unknown".

MEASURED 2026-12-07 on akiendelllinux (trouble a-proof-run-outside-its-seal-shuts-down-the-live-bus,
~/.cairn/logs/cc/0/20261207.171715.417328.cc.raise_trouble.json): 3deafc9e36de's guard is PROVED but
never armed. ``_house_root()`` returns None on the box (CAIRN_BUS_CLIENT_HOUSE_ROOT unset; the cairn
distribution is an egg-info with no direct_url.json), and the guard then returned early, so a client
from a WORKTREE (~/.akien/temp/xwd/cairn) found the live bus stale, sent it shutdown, and tried to
start one from the worktree. The fix: with no house root, the client replaces the live bus only when
the stale bus serves this client's own class root; any other root, or none named, raises BusStale
and sends nothing.

  1. test_an_unknown_house_root_and_a_foreign_bus_root_sends_no_shutdown: _house_root None, the live
     bus serves another root: through RemoteBus._call, BusStale naming both roots, no shutdown;
  2. test_an_unknown_house_root_and_no_named_bus_root_sends_no_shutdown: _house_root None, the stale
     answer names no root: BusStale, no shutdown;
  3. test_an_unknown_house_root_and_the_callers_own_root_sends_no_shutdown: _house_root None, the
     live bus serves this client's own root: no shutdown either (ticket e9585e66f1b1);
  4. test_a_scratch_home_still_replaces: a scratch home is the caller's own, house root or not.

The wire is replaced for the call (remote.exchange records and answers, so nothing dials),
``subprocess.run`` is replaced so no systemctl runs, and ``_spawn`` raises, so a build that still
replaced could never start a bus at the live home.

    bin/cairn test cairn/tools/bus_client/proofs/test_an_unknown_house_root_refuses_a_foreign_replace.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"df67dc4d0e0b": {
    "1": "test_an_unknown_house_root_and_a_foreign_bus_root_sends_no_shutdown",
    "2": "test_an_unknown_house_root_and_no_named_bus_root_sends_no_shutdown",
    "3": "test_an_unknown_house_root_and_the_callers_own_root_sends_no_shutdown",
    "4": "test_a_scratch_home_still_replaces",
}}

_FOREIGN_BUS_ROOT = "/nonexistent/testing-bg-worktree-root"
_ENV = "CAIRN_BUS_CLIENT_HOUSE_ROOT"


def _wired(monkeypatch, *, bus_root):
    """No house root resolves; the wire answers stale naming ``bus_root`` (None: names none)."""
    from cairn.tools.bus_client import remote
    sent: list[dict] = []
    state = {"down": False}

    def exchange(req, h=None, timeout=None):
        sent.append(dict(req))
        if req.get("op") == "shutdown":
            state["down"] = True
            return {"ok": True, "json": {"stopping": True}}
        if state["down"]:
            raise ConnectionRefusedError("testing-bg: the replaced bus is gone")
        reply = {"ok": False, "stale": True}
        if bus_root is not None:
            reply["root"] = bus_root
        return reply

    def no_spawn(*a, **k):
        raise RuntimeError("testing-bg: this proof never spawns a bus")

    def no_distribution(name):
        raise remote.importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(remote, "exchange", exchange)
    monkeypatch.setattr(remote, "_spawn", no_spawn)
    # No house declaration reaches this proof (ticket 08597a245068): it reads env and install.
    monkeypatch.setattr(remote, "_cairn_home", lambda: Path("/nonexistent/testing-b2-no-account"))
    monkeypatch.setattr(remote.subprocess, "run",
                        lambda args, *a, **k: remote.subprocess.CompletedProcess(args, 1, "", ""))
    monkeypatch.delenv(_ENV, raising=False)
    monkeypatch.setattr(remote.importlib.metadata, "distribution", no_distribution)
    assert remote._house_root() is None, "testing-bg: the house root still resolves"
    return remote, sent


def _shutdowns(sent) -> int:
    return sum(1 for r in sent if r.get("op") == "shutdown")


def _refused(remote, sent) -> str:
    bus = remote.RemoteBus(remote._live_home())
    try:
        bus.stats()
    except remote.BusStale as exc:
        return str(exc)
    raise AssertionError(f"an unknown house root replaced the live bus: {sent!r}")


def test_an_unknown_house_root_and_a_foreign_bus_root_sends_no_shutdown(monkeypatch):
    remote, sent = _wired(monkeypatch, bus_root=_FOREIGN_BUS_ROOT)
    said = _refused(remote, sent)
    assert _shutdowns(sent) == 0, f"a foreign root sent shutdown to the live bus: {sent!r}"
    assert _FOREIGN_BUS_ROOT in said, f"the refusal does not name the live bus's root: {said}"
    assert str(remote._CLASS_ROOT) in said, f"the refusal does not name the caller's root: {said}"
    assert "CAIRN_BUS_HOME=" in said, f"the refusal does not say the way out: {said}"


def test_an_unknown_house_root_and_no_named_bus_root_sends_no_shutdown(monkeypatch):
    remote, sent = _wired(monkeypatch, bus_root=None)
    _refused(remote, sent)
    assert _shutdowns(sent) == 0, f"a stale answer naming no root drew a shutdown: {sent!r}"


def test_an_unknown_house_root_and_the_callers_own_root_sends_no_shutdown(monkeypatch):
    # Since ticket e9585e66f1b1 no client shuts the live bus down, its own root's included.
    from cairn.tools.bus_client import remote as r
    remote, sent = _wired(monkeypatch, bus_root=str(r._CLASS_ROOT))
    _refused(remote, sent)
    assert _shutdowns(sent) == 0, f"the caller's own root sent shutdown to the live bus: {sent!r}"


def test_a_scratch_home_still_replaces(monkeypatch):
    remote, sent = _wired(monkeypatch, bus_root=_FOREIGN_BUS_ROOT)
    from cairn.tools.scratch.scratch import scratch_dir
    remote._replace(Path(scratch_dir("testing-bg-home-")), _FOREIGN_BUS_ROOT)
    assert _shutdowns(sent) == 1, f"a scratch home's stale bus was not replaced: {sent!r}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
