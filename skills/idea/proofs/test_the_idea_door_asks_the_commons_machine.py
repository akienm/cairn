"""PROOF: the idea door lands its record through codemother's commons machine (ticket 3281fe647e5d).

Measured 2026-12-12: 0051182c3, an /idea capture, was the newest house-commons commit with no
Commons-Writer trailer. The door wrote the record through artifact.write and never committed, so a
hand did. Under the house commons the record is now one queueme ask of the commons machine, which
writes and commits it; under any other commons it still lands through the artifact door.

Every root is a scratch root. commons_client is told the scratch commons is the house (its HOUSE),
and cairn.tools.bus_client.reach is replaced by a recording bus, so no ask reaches a live bus.

Run: bin/cairn test skills/idea/proofs/test_the_idea_door_asks_the_commons_machine.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO))

PROVES = {"3281fe647e5d": {"1": "the_door_asks_the_machine_for_a_house_record",
                           "2": "a_scratch_commons_lands_locally_with_no_ask"}}

PROSE = "an idea captured in a scratch world, verbatim (ticket 3281fe647e5d)"
PAYLOAD = {"prose": PROSE, "author": "CC", "title": "scratch idea",
           "bullets": [{"text": "nothing noticed at capture", "stratum": "code"}]}
SHA = "f" * 40


class _RecordingBus:
    def __init__(self):
        self.asks = []

    def request(self, **kw):
        self.asks.append(kw)
        return {"body": {"accepted": True, "sha": SHA}}


def _world(name: str):
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = scratch_dir(f"idea-commons-{name}-")
    return dict(trace_root=tmp / "traces", berths=tmp / "berths", commons=tmp / "commons"), tmp


def _fire(house: Path, kw: dict):
    """Fire the idea door with ``house`` as commons_client's house and a recording bus."""
    import cairn.tools.bus_client as bc
    from cairn.devices.codemother.tools.commons_client import client
    sys.path.insert(0, str(_REPO / "skills" / "idea"))
    import door
    bus = _RecordingBus()
    saved = (client.HOUSE, bc.reach)
    client.HOUSE, bc.reach = house, (lambda *a, **k: bus)
    try:
        got = door.fire(dict(PAYLOAD), **kw)
    finally:
        client.HOUSE, bc.reach = saved
    return got, bus


def the_door_asks_the_machine_for_a_house_record():
    kw, _ = _world("house")
    kw["commons"].mkdir(parents=True)
    got, bus = _fire(kw["commons"], kw)
    assert len(bus.asks) == 1, f"expected one ask of the commons machine, saw {len(bus.asks)}"
    ask = bus.asks[0]
    assert ask.get("to") == "codemother" and ask.get("verb") == "machines/commons/queueme", \
        f"the ask went to {ask.get('to')!r} verb {ask.get('verb')!r}, not codemother machines/commons/queueme"
    writes = (ask.get("body") or {}).get("writes") or []
    assert len(writes) == 1, f"expected one write in the ask, saw {writes}"
    w = writes[0]
    assert w["path"] == f"ideas/{got['id']}.json", f"the ask names {w['path']!r}, not ideas/{got['id']}.json"
    assert w["verb"] == "idea", f"the ask carries verb {w['verb']!r}, not idea"
    assert json.loads(w["content"])["prose"] == PROSE, "the ask's content does not carry the prose verbatim"
    landed = list((kw["commons"] / "ideas").glob("*.json")) if (kw["commons"] / "ideas").exists() else []
    assert not landed, f"the door wrote the record itself: {landed}"


def a_scratch_commons_lands_locally_with_no_ask():
    kw, tmp = _world("local")
    house = tmp / "house"
    house.mkdir(parents=True)
    got, bus = _fire(house, kw)
    assert not bus.asks, f"a commons outside the house sent {len(bus.asks)} ask(s)"
    rec = kw["commons"] / "ideas" / f"{got['id']}.json"
    assert rec.is_file(), f"the record did not land at {rec}"
    assert json.loads(rec.read_text())["prose"] == PROSE, "the landed record lost the prose"


TEETH = (the_door_asks_the_machine_for_a_house_record,
         a_scratch_commons_lands_locally_with_no_ask)


def main() -> int:
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print("  green %s" % tooth.__name__)
        except Exception as exc:  # a tooth's red is any failure, named
            failed += 1
            print("  RED   %s: %s: %s" % (tooth.__name__, type(exc).__name__, exc))
    print("%d passed, %d failed out of %d" % (len(TEETH) - failed, failed, len(TEETH)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
