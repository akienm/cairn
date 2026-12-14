"""Proof for ticket 1ca434d1d73e — Cairn keeps a queued tier ask open until its run answers
(parent 966fd2987ee2; sibling 6b37edfde910 makes the tester answer {queued} when a run holds
its tier lock).

Two teeth, one per outcome:

  1. A reply {queued} to an open daily ask keeps the ask in Cairn's asks, raises no trouble,
     and emits tester_queued; while it stays open the hourly still yields to it (the
     7f744cd1da4b yield reads an open daily ask). The run's result mail, carrying ran under the
     same reply_to, closes the ask and emits tester_answered.
  2. A refusal still raises tester-refused-the-<tier>-tier and closes the ask.

THE WORLD IS THE REAL CairnDevice, held with no bus and every diagnostic HELD (no trouble
reaches the live logs tree), and the asks seeded as ``_ask_tester`` records them. Nothing here
imports a sibling proof (RULE 1). The device is imported at call time.

    python3 cairn/devices/cairn/proofs/test_a_queued_tier_ask_stays_open_until_its_run_answers.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"1ca434d1d73e": {
    "1": "test_a_queued_reply_keeps_the_ask_open_until_the_run_answers",
    "2": "test_a_refusal_still_raises_the_tier_trouble",
}}


def _device(tmp: Path):
    from cairn.devices.cairn.device import CairnDevice
    roster = tmp / "empty_roster"
    roster.mkdir()
    dev = CairnDevice(bus=None, roots={"repo": tmp, "commons": tmp, "instance": tmp / "instance"},
                      roster_root=roster)
    dev.set_diagnostic_receiver(None)
    return dev


def _gates(dev, gate: str) -> list:
    return [r for r in dev.held_diagnostics() if r.get("gate") == gate]


def _troubles(dev) -> list:
    return [r.get("pointer") for r in _gates(dev, "raise_trouble")]


def _reply(ask_id: str, body: dict) -> dict:
    return {"sender": "tester", "to": "cairn", "reply_to": ask_id, "body": body,
            "why": "proof 1ca434d1d73e: the tester answers Cairn's tier ask"}


def test_a_queued_reply_keeps_the_ask_open_until_the_run_answers():
    with tempfile.TemporaryDirectory(prefix="proof-1ca4-queued-") as d:
        dev = _device(Path(d))
        ask = "ask-daily-1ca4"
        dev._asks[ask] = {"verb": "run-every-proof", "tier": "daily"}
        dev.receive(_reply(ask, {"queued": True, "tier": "daily",
                                 "behind": "a reseal-yellow run holds the tier lock"}))
        assert ask in dev._asks, f"a queued reply closed the ask: {dev._asks}"
        assert _troubles(dev) == [], f"a queued reply raised: {_troubles(dev)}"
        queued = [r.get("pointer") for r in _gates(dev, "tester_queued")]
        assert queued == [ask], f"tester_queued not emitted for the ask: {queued}"
        assert _gates(dev, "tester_answered") == [], "a queued reply read as answered"
        answer = dev.declared_verbs()["ask-tester-reseal-yellow"](
            {"body": {"scheduled": "test-tier-hourly"}})
        assert answer["outcome"] == "yielded" and answer["to_daily"] == ask, answer
        dev.receive(_reply(ask, {"accepted": True, "ran": "run-every-proof", "tier": "daily"}))
        assert ask not in dev._asks, f"the run's result mail left the ask open: {dev._asks}"
        answered = [r.get("pointer") for r in _gates(dev, "tester_answered")]
        assert answered == [ask], f"tester_answered not emitted once: {answered}"
        assert _troubles(dev) == [], f"the run's result mail raised: {_troubles(dev)}"


def test_a_refusal_still_raises_the_tier_trouble():
    with tempfile.TemporaryDirectory(prefix="proof-1ca4-refused-") as d:
        dev = _device(Path(d))
        ask = "ask-hourly-1ca4"
        dev._asks[ask] = {"verb": "reseal-yellow", "tier": "hourly"}
        dev.receive(_reply(ask, {"refused": "the tier lock is held"}))
        assert ask not in dev._asks, f"a refusal left the ask open: {dev._asks}"
        assert _troubles(dev) == ["tester-refused-the-hourly-tier"], _troubles(dev)
        assert _gates(dev, "tester_queued") == [], "a refusal read as queued"


def main() -> int:
    failed = 0
    for name in PROVES["1ca434d1d73e"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['1ca434d1d73e']) - failed}/{len(PROVES['1ca434d1d73e'])} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
