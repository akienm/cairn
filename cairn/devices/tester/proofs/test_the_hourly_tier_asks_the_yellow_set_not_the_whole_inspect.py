"""Proof for ticket eea6630cd0aa: the hourly tier asks codemother for the yellow set alone.

Measured 2026-12-17: reseal_yellow asked codemother's judge ``inspect`` (all sieves over the whole
repo, ~854 s CPU inside the bus process) once an hour for one list of its reply. Envelope
f556b3784b78 (21:00:02 UTC) held her ask thread at 593 s CPU at 21:10, and she answered no commons
ask from 20:46 to 21:14. Her judge ``yellow_set`` (ticket 3ecc37cfc29a) reads that list alone.

The live route is taken with the proof env and the held scratch bus both removed, and
bus_client.reach replaced by a recorder, so no bus is dialled:

  1. reseal_yellow's live ask names judge ``yellow_set`` on codemother's ``inspect`` verb, and no
     ask names judge ``inspect``; the yellow it is answered drives the run;
  3. a refusing codemother (a refused reply, and an unreachable bus) raises InspectRefused naming
     ``yellow_set``, and nothing is resealed.

Clause 2 (the reseal-yellow fixture reseals the same proofs through yellow_set) is tooth 1 of
test_reseal_yellow_reseals_yellow_and_its_dependents.py.

    bin/cairn test cairn/devices/tester/proofs/test_the_hourly_tier_asks_the_yellow_set_not_the_whole_inspect.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"eea6630cd0aa": {
    "1": "test_the_live_ask_names_yellow_set_and_never_inspect",
    "3": "test_a_refusing_codemother_raises_and_reseals_nothing"}}


class _Bus:
    """bus_client.reach's stand-in: records each request and answers with ``answer``."""

    def __init__(self, answer):
        self.answer, self.asks = answer, []

    def __call__(self, device):
        self.asks.append({"reach": device})
        return self

    def request(self, **kw):
        self.asks.append(kw)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class _Tester:
    def __init__(self):
        self.runs = []


def _live(monkeypatch, bus: _Bus):
    from cairn.devices.tester import tiers
    from cairn.tools.bus_client import bus_client
    from cairn.tools.inspect_wire import inspect_wire as iw
    monkeypatch.delenv(tiers._PROOF_ENV, raising=False)
    monkeypatch.setattr(iw, "_HELD", {k: v for k, v in iw._HELD.items() if k != "bus"})
    monkeypatch.setattr(bus_client, "reach", bus)
    seen = []
    monkeypatch.setattr(tiers, "_run", lambda proofs, *a, **k: seen.append(list(proofs)) or {"proofs": []})
    monkeypatch.setattr(tiers, "_census", lambda root: Path(root))
    return tiers, seen


def _judges(bus: _Bus) -> list:
    return [a["body"]["judge"] for a in bus.asks if "body" in a]


def test_the_live_ask_names_yellow_set_and_never_inspect(monkeypatch):
    from cairn.tools.inspect_wire import inspect_wire as iw
    root = Path(scratch_dir("testing-eea6-live-")) / "cairn"
    (root / "a" / "proofs").mkdir(parents=True)
    yellow = [{"kind": "proof-yellow", "at": "a", "proof": "test_a.py"}]
    bus = _Bus({"sender": "codemother", "body": {"accepted": True, "data": iw.wire_encode(yellow)}})
    tiers, seen = _live(monkeypatch, bus)
    tiers.reseal_yellow(root=root, home=Path(scratch_dir("testing-eea6-home-")))
    judges = _judges(bus)
    assert judges == ["yellow_set"], f"the hourly tier asked {judges}, not yellow_set alone"
    assert [a["verb"] for a in bus.asks if "verb" in a] == ["inspect"], bus.asks
    assert {"reach": "codemother"} in bus.asks, bus.asks
    assert seen == [[root / "a" / "proofs" / "test_a.py"]], f"the answered yellow did not drive the run: {seen}"
    print(f"ok test_the_live_ask_names_yellow_set_and_never_inspect (judges {judges})")


def test_a_refusing_codemother_raises_and_reseals_nothing(monkeypatch):
    from cairn.tools.inspect_wire import inspect_wire as iw
    root = Path(scratch_dir("testing-eea6-refused-")) / "cairn"
    root.mkdir(parents=True)
    for answer in ({"sender": "codemother", "body": {"accepted": False, "reason": "testing: refused"}},
                   TimeoutError("testing: no answer")):
        bus = _Bus(answer)
        tiers, seen = _live(monkeypatch, bus)
        try:
            tiers.reseal_yellow(root=root, home=Path(scratch_dir("testing-eea6-home-")))
        except iw.InspectRefused as exc:
            assert "yellow_set" in str(exc) or getattr(exc, "judge", None) == "yellow_set", (
                f"the refusal does not name yellow_set: {exc!r}")
        else:
            raise AssertionError(f"a refusing codemother ({answer!r}) returned quietly")
        assert seen == [], f"a refused ask still resealed: {seen}"
        assert _judges(bus) == ["yellow_set"], _judges(bus)
    print("ok test_a_refusing_codemother_raises_and_reseals_nothing (refused reply, unreachable bus)")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
