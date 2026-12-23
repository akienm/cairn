"""Proof for ticket 363e0c8415aa — Cairn's scheduled list asks the tester for no test tier.

Akien, 2026-12-21: "When we change code, we run that code's tests. and it's intention's tests.
but not everything else." Measured 2026-12-22: the 23:00 daily ran 1163 proofs over 108
components in 6.4 h, its reds held zero real misses, and on 2026-12-22 it ran again from 23:28
into the morning, holding the Dell through the f942 hollow's slot. No proof runs on a clock now.
One tooth per outcome:

  1. cairn/devices/cairn/0/schedule.json holds no entry whose verb asks the tester (none starts
     ``ask-tester-``); the sleep entry stays, hourly, verb sleep-check.
  2. Cairn's device answers no ``ask-tester-*`` verb, and the tier-ask book (``_ask_tester``,
     ``_asks``, ``_drop_stale_asks``, ``TIER_ASK_STALE_S``) is gone from it.
  3. Outline 9.4.2.3.7 states the regime (no proof runs on a clock, Akien 2026-12-21 quoted);
     .7.2, .7.3 and .7.4 read retired; .7.1, .7.5 and .7.6 stand; and .7.7 states "a gate asked
     while busy queues the ask, never refuses it" for every gate, with no tier in it.

CARRIED, NOT NEW (c811a8b1b8c7 outcome 2). The deleted proof test_cairns_list_asks_the_tester_
for_each_tier held the one tooth on sleep-check: inside an away window it mints Cairn's own
sleep once, and a second check mints nothing. Sleep stays on the list, so its tooth moves here
whole, over the same scratch bus, rather than leaving with the tiers.

Every diagnostic is HELD (set_diagnostic_receiver(None)), so no trouble reaches the live logs.

    bin/cairn test cairn/devices/cairn/proofs/test_cairns_list_asks_the_tester_for_no_tier.py
"""
from __future__ import annotations

import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

SCANS = ["cairn/devices/cairn/requirements/09-codemother-device.md"]

PROVES = {
    "363e0c8415aa": {
        "1": "test_the_list_holds_no_entry_that_asks_the_tester",
        "2": "test_the_device_answers_no_ask_tester_verb",
        "3": "test_the_outline_states_no_proof_runs_on_a_clock",
    },
    "c811a8b1b8c7": {
        "2": "test_sleep_on_the_list_mints_cairns_own_sleep_once",
    },
}

OUTLINE = _REPO_ROOT / "cairn" / "devices" / "cairn" / "requirements" / "09-codemother-device.md"


def test_the_list_holds_no_entry_that_asks_the_tester():
    from cairn.tools.base import scheduler
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    asks = [e["name"] for e in entries if str(e.get("verb", "")).startswith("ask-tester-")]
    assert asks == [], f"entries still ask the tester: {asks}"
    sleep = [(e["cadence"], e["verb"]) for e in entries if e["name"] == "sleep"]
    assert sleep == [("hourly", "sleep-check")], entries
    print(f"the list holds {[e['name'] for e in entries]}; none asks the tester")


def test_the_device_answers_no_ask_tester_verb():
    from cairn.devices.cairn.device import CairnDevice
    dev = CairnDevice()
    dev.set_diagnostic_receiver(None)
    verbs = [v for v in dev.declared_verbs() if v.startswith("ask-tester-")]
    assert verbs == [], f"cairn still answers {verbs}"
    left = [n for n in ("_ask_tester", "_asks", "_drop_stale_asks", "TIER_ASK_STALE_S",
                        "_handle_ask_run_every_proof", "_handle_ask_reseal_yellow",
                        "_handle_ask_weekly_run") if hasattr(dev, n)]
    assert left == [], f"the tier-ask book is still on the device: {left}"
    print("cairn answers no ask-tester verb and holds no tier-ask book")


def _line(text: str, number: str) -> str:
    """The outline item numbered ``number``, through to the next numbered item."""
    m = re.search(rf"^\s*- {re.escape(number)} (.*?)(?=^\s*- \d+(?:\.\d+)+ |\Z)", text, re.M | re.S)
    assert m, f"outline {number} not found"
    return " ".join(m.group(1).split())


def test_the_outline_states_no_proof_runs_on_a_clock():
    text = OUTLINE.read_text(encoding="utf-8")
    head = _line(text, "9.4.2.3.7")
    assert "no proof runs on a clock" in head, head
    assert "When we change code, we run that code's tests" in head, head
    for n in ("9.4.2.3.7.2", "9.4.2.3.7.3", "9.4.2.3.7.4"):
        assert _line(text, n).startswith("Retired"), (n, _line(text, n))
    for n in ("9.4.2.3.7.1", "9.4.2.3.7.5", "9.4.2.3.7.6"):
        assert not _line(text, n).startswith("Retired"), (n, _line(text, n))
    queue = _line(text, "9.4.2.3.7.7")
    assert "a gate asked while busy queues the ask, never refuses it" in queue.lower(), queue
    assert "tier ask" not in queue.lower(), queue
    print("9.4.2.3.7 runs nothing on a clock; daily and weekly retired; the queue rule stands for every gate")


def test_sleep_on_the_list_mints_cairns_own_sleep_once():
    from cairn.devices.cairn.device import CairnDevice
    from cairn.devices.cairn.machines.sleep_cycle import token
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    with tempfile.TemporaryDirectory(prefix="proof-363e-sleep-") as d, \
            scratch_bus.scratch_bus("363e_sleep") as bus:
        tmp = Path(d)
        roots = {"repo": tmp, "commons": tmp, "instance": tmp / "instance"}
        roster_root = tmp / "empty_roster"
        roster_root.mkdir()
        dev = CairnDevice(bus=bus, roots=roots, roster_root=roster_root)
        dev.set_diagnostic_receiver(None)
        verbs = dev.declared_verbs()
        now = datetime.now(timezone.utc)
        verbs["away"]({"body": {"act": "set", "start": (now - timedelta(hours=1)).isoformat(),
                                "end": (now + timedelta(hours=1)).isoformat(),
                                "why": "proof 363e: an away window makes sleep due at once"}})
        first = verbs["sleep-check"]({"body": {"scheduled": "sleep"}})
        assert first["due"] is True and first["minted"], first
        cycle = token.standing(roots)
        assert cycle is not None and cycle["cycle_id"] == first["minted"], cycle
        second = verbs["sleep-check"]({"body": {"scheduled": "sleep"}})
        assert second["due"] is False and not second["minted"], second
        assert token.standing(roots)["cycle_id"] == first["minted"], token.standing(roots)
    print("sleep-check mints Cairn's own sleep once inside an away window")


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
