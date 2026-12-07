"""Proof that build_inspector holds the file lanes, one component at a time: no code asks a lane
that is a file over the bus.

Ticket c4f97c7f1e2c. Trouble's proofs held this by walking the whole tree (census 2026-12-06:
test_trouble.py read 1407 files outside trouble): test_nothing_asks_trouble_over_the_bus and
test_SENDING_to_the_trouble_lane_NEVER_DIALS_THE_BUS. Trouble became a file lane at ee04bb869795.
Their import teeth were already encapsulation_holds' (measured 2026-12-07 over a fixture repo), so
the sieve ``a_file_lane_is_never_asked_over_the_bus`` holds only the ask, reading its lanes from
its seed.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree. The ask is never
spelled in this file: the teeth plant the seed row's ``example``.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_file_lane_is_never_asked_over_the_bus.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"c4f97c7f1e2c": {"1": "test_the_trouble_lane_is_a_declared_row",
                        "2": "test_an_ask_reds_the_component_that_makes_it",
                        "3": "test_what_the_scan_cannot_read_reds",
                        "4": "test_an_ask_outside_every_component_lands_on_build_inspector"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

LANES = "a_file_lane_is_never_asked_over_the_bus"
FILED = "ee04bb869795"
HOME = "devices/codemother/machines/build_inspector"


def _component(root: Path, rel: str) -> Path:
    """The smallest thing the census calls a component: a dir with a charter, code and a proof."""
    d = root / rel
    (d / "proofs").mkdir(parents=True)
    rung = Path(rel).parts[-2].rstrip("s")
    charter = {"component": Path(rel).name, "runtime_role": rung, "gated_by": ["CC"],
               "how_it_learns": "fixture component, does not learn", "public_interface": [],
               "claim_provenance": {"role": "cc-read", "what": "cc-read", "why": "cc-read"}}
    (d / "intention+why.json").write_text(json.dumps(charter))
    (d / "code.py").write_text("def helper():\n    return 1\n")
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    return d


def _found(root: Path, component: str) -> list[str]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert LANES in r["sieves_run"], f"{LANES} did not run against {component}: {r['sieves_run']}"
    return [f["about"] for f in r["findings"] if f["method"] == LANES]


def _tree(tag: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir(f"file-lane-{tag}-") / "cairn"


def _row() -> dict:
    from cairn.devices.codemother.machines.build_inspector import inspector
    rows = (inspector.sieve_seeds().get(LANES) or {}).get("dials", {}).get("lanes") or []
    mine = [r for r in rows if r.get("to") == "trouble"]
    assert len(mine) == 1, f"one lane row is trouble's: {rows}"
    return mine[0]


def test_the_trouble_lane_is_a_declared_row():
    from cairn.devices.codemother.machines.build_inspector.inspector import lane_asks
    r = _row()
    assert r["retired_by"] == FILED, f"trouble became a file at {FILED}: {r}"
    assert sorted(r.get("send_verbs") or []) == ["clear", "reconcile"], f"the send verbs: {r}"
    got = lane_asks(r["example"], ".py", [r])
    assert [a["how"] for a in got] == ["asks"], f"the row's example is not read as an ask: {got}"


def test_an_ask_reds_the_component_that_makes_it():
    r = _row()
    root = _tree("ask")
    d = _component(root, "tools/asker")
    (d / "asker.py").write_text("X = 1\n" + r["example"] + "\n", encoding="utf-8")
    via = r["example"].replace(f'to="{r["to"]}"', "to=LANE")
    assert via != r["example"], f"the example names its lane as a literal: {r['example']}"
    (d / "via.py").write_text(f'LANE = "{r["to"]}"\n\n\n' + via + "\n", encoding="utf-8")
    (d / "ask.sh").write_text("#!/bin/bash\n# a shell carries its Python as text\n"
                              f"python3 - <<'PY'\n{r['example']}\nPY\n", encoding="utf-8")
    (d / "bare").write_text("#!/usr/bin/env python3\n" + r["example"] + "\n", encoding="utf-8")
    other = r["example"].replace(f'"{r["to"]}"', '"harbor_master"')
    (d / "other.py").write_text(other + "\n", encoding="utf-8")
    (d / "proofs" / "test_plant.py").write_text(r["example"] + "\n", encoding="utf-8")
    got = sorted(_found(root, "asker"))
    want = ["tools/asker/asker.py:2", "tools/asker/via.py:4", "tools/asker/ask.sh:4", "tools/asker/bare:2"]
    named = [w for w in want if any(f"cairn/{w} asks the {r['to']} lane" in g and FILED in g for g in got)]
    assert named == want and len(got) == 4, f"four asks, four findings, each naming its site: {got}"


def test_what_the_scan_cannot_read_reds():
    r = _row()
    root = _tree("unread")
    d = _component(root, "tools/sender")
    for verb in r["send_verbs"]:
        (d / f"{verb}.py").write_text(f'def go(bus, dest):\n    bus.request(sender="x", to=dest, verb="{verb}")\n',
                                      encoding="utf-8")
    (d / "reader.py").write_text('def go(bus, dest):\n    bus.request(sender="x", to=dest, verb="live")\n',
                                 encoding="utf-8")
    (d / "broken.py").write_text("def (:\n", encoding="utf-8")
    got = sorted(_found(root, "sender"))
    want = [f"cairn/tools/sender/{v}.py:2 unresolved the {r['to']} lane" for v in r["send_verbs"]]
    want.append(f"cairn/tools/sender/broken.py:0 unparseable the {r['to']} lane")
    missed = [w for w in want if not any(g.startswith(w) for g in got)]
    assert not missed and len(got) == len(want), f"unread sends and an unparseable file red, a read does not: {got}"


def test_an_ask_outside_every_component_lands_on_build_inspector():
    r = _row()
    root = _tree("outside")
    _component(root, HOME)
    _component(root, "tools/bystander")
    (root.parent / "bin").mkdir()
    (root.parent / "bin" / "verb").write_text("#!/usr/bin/env python3\n" + r["example"] + "\n", encoding="utf-8")
    got = _found(root, "build_inspector")
    assert len(got) == 1 and got[0].startswith(f"bin/verb:2 asks the {r['to']} lane"), (
        f"an ask in bin/ lands on build_inspector's row: {got}")
    assert _found(root, "bystander") == [], "an ask outside every component landed on another row"


def main() -> int:
    failed = 0
    teeth = PROVES["c4f97c7f1e2c"]
    for name in teeth.values():
        try:
            globals()[name]()
            print(f"  ok    {name}")
        except Exception as e:  # noqa: BLE001 — the reason is the record
            failed += 1
            print(f"  FAIL  {name}\n        {type(e).__name__}: {str(e)[:400]}")
    print(f"{'RED' if failed else 'GREEN'} — {len(teeth) - failed}/{len(teeth)} teeth")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
