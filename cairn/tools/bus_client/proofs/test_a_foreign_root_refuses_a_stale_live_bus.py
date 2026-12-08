"""Proof for ticket 3deafc9e36de "a client from another checkout refuses a stale live bus instead
of shutting it down".

MEASURED 2026-11-12 (memory: another root evicts the host bus): a run from an old sha or a git
worktree, on the live HOME, found the house bus answering ``stale`` (it serves the house root, not
the caller's), and ``_replace`` shut it down and started one from the worktree. Every other client
on the box was then served by a throwaway checkout's code. The fix: at the live home, a client
whose class root is not the house's own refuses, LOUDLY (Law 7), naming both roots and the way
out (``CAIRN_BUS_HOME=<scratch home>``), and sends no shutdown.

  1. test_a_foreign_root_at_the_live_home_sends_no_shutdown: through RemoteBus._call, a stale
     live bus meets a foreign root: BusStale names both roots and CAIRN_BUS_HOME, no shutdown;
  2. test_the_house_root_sends_no_shutdown_either: since ticket e9585e66f1b1 no client shuts the
     live bus down, the house root's own included;
  3. test_a_foreign_root_at_a_scratch_home_still_replaces: a scratch home is the caller's own;
  4. test_no_resolvable_house_root_sends_no_shutdown: no env, no editable install, the caller's own
     root: no shutdown either (ticket e9585e66f1b1).

The wire is replaced for the call (remote.exchange records and answers, so nothing dials),
``subprocess.run`` is replaced so no systemctl runs, and ``_spawn`` raises, so a build that
still replaced could never start a bus at the live home. The subject is bound inside each tooth.

    bin/cairn test cairn/tools/bus_client/proofs/test_a_foreign_root_refuses_a_stale_live_bus.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"3deafc9e36de": {
    "1": "test_a_foreign_root_at_the_live_home_sends_no_shutdown",
    "2": "test_the_house_root_sends_no_shutdown_either",
    "3": "test_a_foreign_root_at_a_scratch_home_still_replaces",
    "4": "test_no_resolvable_house_root_sends_no_shutdown",
}}

_FOREIGN_HOUSE = "/nonexistent/testing-3deaf-house-root"
_LIVE_BUS_ROOT = "/nonexistent/testing-3deaf-live-bus-root"
_ENV = "CAIRN_BUS_CLIENT_HOUSE_ROOT"


def _wired(monkeypatch, *, house: str | None):
    """Replace the wire and systemctl; set (or clear) the house root. Returns (remote, sent)."""
    from cairn.tools.bus_client import remote
    sent: list[dict] = []
    state = {"down": False}

    def exchange(req, h=None, timeout=None):
        sent.append(dict(req))
        op = req.get("op")
        if op == "shutdown":
            state["down"] = True
            return {"ok": True, "json": {"stopping": True}}
        if state["down"]:
            raise ConnectionRefusedError("testing-3deaf: the replaced bus is gone")
        return {"ok": False, "stale": True, "root": _LIVE_BUS_ROOT}

    def no_spawn(*a, **k):
        raise RuntimeError("testing-3deaf: this proof never spawns a bus")

    monkeypatch.setattr(remote, "exchange", exchange)
    monkeypatch.setattr(remote, "_spawn", no_spawn)
    # No house declaration reaches this proof (ticket 08597a245068): it reads env and install.
    monkeypatch.setattr(remote, "_cairn_home", lambda: Path("/nonexistent/testing-b2-no-account"))
    monkeypatch.setattr(remote.subprocess, "run",
                        lambda args, *a, **k: remote.subprocess.CompletedProcess(args, 1, "", ""))
    if house is None:
        monkeypatch.delenv(_ENV, raising=False)
    else:
        monkeypatch.setenv(_ENV, house)
    return remote, sent


def _shutdowns(sent) -> int:
    return sum(1 for r in sent if r.get("op") == "shutdown")


def _scratch_home() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return Path(scratch_dir("testing-3deaf-home-"))


def test_a_foreign_root_at_the_live_home_sends_no_shutdown(monkeypatch):
    remote, sent = _wired(monkeypatch, house=_FOREIGN_HOUSE)
    live = remote._live_home()
    bus = remote.RemoteBus(live)
    try:
        bus.stats()
    except remote.BusStale as exc:
        said = str(exc)
    else:
        raise AssertionError(f"a foreign root at the live home did not refuse: {sent!r}")
    assert _shutdowns(sent) == 0, f"a foreign root sent shutdown to the live bus: {sent!r}"
    assert _FOREIGN_HOUSE in said, f"the refusal does not name the house root: {said}"
    assert str(remote._CLASS_ROOT) in said, f"the refusal does not name the caller's root: {said}"
    assert _LIVE_BUS_ROOT in said, f"the refusal does not name the live bus's root: {said}"
    assert "CAIRN_BUS_HOME=" in said, f"the refusal does not say the way out: {said}"


def _refused_by_replace(remote, sent, *args) -> None:
    try:
        remote._replace(remote._live_home(), *args)
    except remote.BusStale:
        return
    raise AssertionError(f"a client replaced the live bus: {sent!r}")


def test_the_house_root_sends_no_shutdown_either(monkeypatch):
    # Since ticket e9585e66f1b1 no client shuts the live bus down: it ends itself once drained.
    from cairn.tools.bus_client import remote as r
    remote, sent = _wired(monkeypatch, house=str(r._CLASS_ROOT))
    _refused_by_replace(remote, sent)
    assert _shutdowns(sent) == 0, f"the house root's client sent shutdown to the live bus: {sent!r}"


def test_a_foreign_root_at_a_scratch_home_still_replaces(monkeypatch):
    remote, sent = _wired(monkeypatch, house=_FOREIGN_HOUSE)
    remote._replace(_scratch_home())
    assert _shutdowns(sent) == 1, f"a scratch home's stale bus was not replaced: {sent!r}"


def test_no_resolvable_house_root_sends_no_shutdown(monkeypatch):
    remote, sent = _wired(monkeypatch, house=None)

    def no_distribution(name):
        raise remote.importlib.metadata.PackageNotFoundError(name)
    monkeypatch.setattr(remote.importlib.metadata, "distribution", no_distribution)
    _refused_by_replace(remote, sent, str(remote._CLASS_ROOT))
    assert _shutdowns(sent) == 0, f"with no house root the caller's own root sent shutdown: {sent!r}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
