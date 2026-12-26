"""Proof for ticket 16315a377835, clauses 2 and 3: the system device's presence probe.

The device is driven with a stub sampler (a dict the test flips) and an in-memory bus that
records what the shim posts; the real SystemRackmountShim fires the subscription on each pulse.

  2. the device advertises a ``presence`` probe with doors subscribe and ask; a subscriber is
     poked once when presence changes (present to absent and back, on consecutive pulses too)
     and not on pulses where it holds; ask answers the current state as a bool; the poke carries
     the verdict, never the raw reading (Law 6).
  3. no bin/cmd/presence verb exists, the system device's sampler imports the presence tool, and
     the tool's charter names its users [system_rackmount, recovery]; that nobody else imports
     it is build_inspector's only_named_users_import_a_tool (ticket 29a2776fbffb).

    bin/cairn test cairn/devices/system_rackmount/proofs/test_a_subscriber_is_poked_when_presence_changes.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Tooth 3 reads the sampler that must import the tool, the tool's charter, and bin/cmd/presence*.
SCANS = ["cairn/devices/system_rackmount/rackmount.py",
         "cairn/devices/system_rackmount/tools/presence/intention+why.json",
         "bin/cmd/presence*"]

PROVES = {"16315a377835": {
    "2": "test_a_subscriber_is_poked_once_per_change_and_ask_answers_a_bool",
    "3": "test_no_presence_verb_and_only_the_two_users_import_the_tool"},
          "29a2776fbffb": {
    "1": "test_every_scan_stays_inside_the_system_device",
    "2": "test_no_presence_verb_and_only_the_two_users_import_the_tool"}}

# What this proof may read: the system device, and bin/cmd/presence* for the no-verb check.
# Who else imports the presence tool is build_inspector's only_named_users_import_a_tool,
# over the charter's users (ticket 71375fdabc76), not a repo scan here (ticket 29a2776fbffb).
_SCAN_HOMES = ("cairn/devices/system_rackmount/", "bin/cmd/presence")


class _Bus:
    def __init__(self):
        self.posts = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"e{len(self.posts)}"}

    # the rest of the shim's wiring surface: no mail, nothing to drain
    def wire_delivery(self, device_id, _deliver=None):
        return None

    def undelivered(self, *a, **kw):
        return []

    def record_delivery(self, *a, **kw):
        return None

    def read(self, *a, **kw):
        return []

    def count(self, *a, **kw):
        return 0

    def to(self, address):
        """What reached one subscriber (the shim also announces its menu on its own channel)."""
        return [p for p in self.posts if p.get("to") == address]


def _reading(full_screen, idle_s):
    return {"cpu": None, "memory_available_mb": None,
            "presence": {"read": True, "full_screen": full_screen, "idle_s": idle_s}}


def test_a_subscriber_is_poked_once_per_change_and_ask_answers_a_bool():
    from cairn.devices.system_rackmount.rackmount import SystemRackmountDevice, SystemRackmountShim
    menu = {m["probe"]: m for m in SystemRackmountDevice().advertises()}
    assert "presence" in menu and set(menu["presence"]["doors"]) == {"subscribe", "ask"}, menu.get("presence")

    world = {"r": _reading(False, 4000.0)}          # nobody: idle long, not full screen
    dev = SystemRackmountDevice(sampler=lambda: world["r"])
    bus = _Bus()
    shim = SystemRackmountShim(dev, bus)
    dev.subscribe("presence", address="orchestrator", why="defer heavy work", value=300)

    def pulse():
        before = len(bus.to("orchestrator"))
        shim.on_pulse(datetime.now(timezone.utc))
        return bus.to("orchestrator")[before:]

    assert pulse() == [], "the first pulse only learns the state; nothing changed"
    assert pulse() == [], "absent and still absent: no poke"
    assert dev.ask("presence", 300) is False

    world["r"] = _reading(True, 4000.0)              # a full-screen video, no input
    got = pulse()
    assert len(got) == 1 and got[0]["to"] == "orchestrator", got
    assert got[0]["body"]["present"] is True, got[0]["body"]
    assert dev.ask("presence", 300) is True
    assert pulse() == [] and pulse() == [], "present and still present: no poke"

    world["r"] = _reading(False, 4000.0)             # the video ends
    got = pulse()
    assert len(got) == 1 and got[0]["body"]["present"] is False, got
    world["r"] = _reading(False, 5.0)                # and he touches the mouse the next pulse
    got = pulse()
    assert len(got) == 1 and got[0]["body"]["present"] is True, "a change on the very next pulse is its own poke"
    assert pulse() == []

    # ask is a bool on every branch, the threshold is the caller's, unread is not present
    assert dev.ask("presence", 3) is False and dev.ask("presence", 300) is True
    world["r"] = {"cpu": None, "presence": {"read": False, "full_screen": None, "idle_s": None}}
    assert dev.ask("presence", 300) is False
    assert pulse() == [], "an unread host manufactures no change"

    # Law 6: the poke carries the verdict, never the reading
    for p in bus.to("orchestrator"):
        text = json.dumps(p["body"])
        assert "idle_s" not in text and "4000" not in text and "full_screen" not in text, p["body"]


def test_no_presence_verb_and_only_the_two_users_import_the_tool():
    assert not (ROOT / "bin" / "cmd" / "presence").exists(), "a bare presence verb exists"
    assert not list((ROOT / "bin" / "cmd").glob("presence*"))
    # Who else imports the tool is only_named_users_import_a_tool's, over the charter's users
    # (ticket 71375fdabc76); this tooth reads the one file that must import it (ticket 29a2776fbffb).
    pat = re.compile(r"(from|import)\s+cairn\.devices\.system_rackmount\.tools\.presence\b"
                     r"|system_rackmount\.tools\s+import\s+presence")
    sampler = (ROOT / "cairn/devices/system_rackmount/rackmount.py").read_text()
    assert pat.search(sampler), "the system device's sampler does not import the tool"
    charter = json.loads((ROOT / "cairn/devices/system_rackmount/tools/presence/intention+why.json").read_text())
    assert charter.get("users") == ["system_rackmount", "recovery"], charter.get("users")


def test_every_scan_stays_inside_the_system_device():
    outside = [g for g in SCANS if not g.startswith(_SCAN_HOMES)]
    assert outside == [], f"SCANS reaches outside the system device: {outside}"


def main() -> int:
    fails = 0
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}  — {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not fails else 'RED'} — {len(tests) - fails}/{len(tests)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
