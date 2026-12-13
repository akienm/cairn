"""PROOF: `cairn artifact write` lands a house commons path through codemother's commons machine
(ticket 4b68a7a3ab02).

Measured 2026-12-12: 39e5668a1 and a92dd004f, ticket amendments made with `cairn artifact write` and
then a hand git commit, carried no Commons-Writer trailer. A path under the house commons is now one
queueme ask of the commons machine, which writes and commits it; any other path is still written by
the artifact door here.

Every root is a scratch root. commons_client is told a scratch directory is the house (its HOUSE),
and cairn.tools.bus_client.reach is replaced by a recording bus, so no ask reaches a live bus.

Run: bin/cairn test cairn/tools/artifact/proofs/test_a_house_write_from_the_cli_asks_the_commons_machine.py
"""

from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

PROVES = {"4b68a7a3ab02": {"1": "the_cli_asks_the_machine_for_a_house_path",
                           "2": "a_path_outside_the_house_lands_through_the_door"}}

CONTENT = '{"note": "a scratch record (ticket 4b68a7a3ab02)"}\n'
SHA = "e" * 40


class _RecordingBus:
    def __init__(self):
        self.asks = []

    def request(self, **kw):
        self.asks.append(kw)
        return {"body": {"accepted": True, "sha": SHA}}


def _run(house: Path, target: Path, src: Path):
    """Drive the CLI's write with ``house`` as commons_client's house and a recording bus."""
    import cairn.tools.bus_client as bc
    from cairn.devices.codemother.tools.commons_client import client
    from cairn.tools.artifact import __main__ as cli
    bus = _RecordingBus()
    saved = (client.HOUSE, bc.reach)
    client.HOUSE, bc.reach = house, (lambda *a, **k: bus)
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            rc = cli.main(["write", str(target), "--verb", "cast", "--why", "a scratch amendment",
                           "--from", str(src)])
    finally:
        client.HOUSE, bc.reach = saved
    return rc, out.getvalue(), bus


def _scratch(name: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"artifact-cli-{name}-")


def the_cli_asks_the_machine_for_a_house_path():
    tmp = _scratch("house")
    house = tmp / "CairnCommons"
    (house / "tickets").mkdir(parents=True)
    src = tmp / "src.json"; src.write_text(CONTENT)
    target = house / "tickets" / "000000000000-a-scratch-ticket.json"
    rc, out, bus = _run(house, target, src)
    assert rc == 0, f"the CLI exited {rc}: {out}"
    assert len(bus.asks) == 1, f"expected one ask of the commons machine, saw {len(bus.asks)}"
    ask = bus.asks[0]
    assert ask.get("to") == "codemother" and ask.get("verb") == "machines/commons/queueme", \
        f"the ask went to {ask.get('to')!r} verb {ask.get('verb')!r}, not codemother machines/commons/queueme"
    writes = (ask.get("body") or {}).get("writes") or []
    assert writes == [{"path": "tickets/000000000000-a-scratch-ticket.json", "verb": "cast",
                       "content": CONTENT}], f"the ask carried {writes}"
    assert not target.exists(), "the CLI wrote the house record itself"
    assert SHA in out, f"the CLI did not print the machine's commit: {out}"


def a_path_outside_the_house_lands_through_the_door():
    tmp = _scratch("local")
    house = tmp / "house"
    house.mkdir(parents=True)
    root = tmp / "CairnCommons"
    (root / "tickets").mkdir(parents=True)
    src = tmp / "src.json"; src.write_text(CONTENT)
    target = root / "tickets" / "000000000000-a-scratch-ticket.json"
    rc, out, bus = _run(house, target, src)
    assert not bus.asks, f"a path outside the house sent {len(bus.asks)} ask(s)"
    assert rc == 0, f"the CLI exited {rc}: {out}"
    assert target.is_file() and target.read_text() == CONTENT, f"the record did not land at {target}"


TEETH = (the_cli_asks_the_machine_for_a_house_path,
         a_path_outside_the_house_lands_through_the_door)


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
