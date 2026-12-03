"""Proof: clearance's hollow rung admits a reading judged as a retirement (ticket 7d2c7178ee9f,
clause 4; outline 9.4.2.3.2.3).

A deletion-only build's hollow reading is ``{"judged_as": "retirement", "record": <rel>,
"callers": [...]}`` and not a ``{file: [teeth]}`` map, so the rung must read it as what it is.
It is covered only when the record it names stands under the commons and names no caller, and
the reading names none. The record is re-read, never taken on the reading's word.

One tooth, both halves:
  - a reading naming a record that resolves and is clean yields NO lack. A build that reads the
    dict as a file map reds it (``judged_as`` read as a file whose value is not a list).
  - each way it can fail is ``hollow_retirement_unproven``, naming the fix: no record, a record
    that does not resolve, callers on the reading, callers in the record, a record that does not
    parse. A build that waved every ``judged_as`` through dies here.

The fake ``seal_reader`` hands hollow_lacks the reading directly, so this measures the rung and
nothing else (RULE 1). ``hollow_lacks`` is resolved at call time so reverting clearance.py reds a
tooth instead of breaking the import.
    python3 cairn/devices/codemother/machines/clearance/proofs/test_clearance_admits_a_reading_judged_as_a_retirement.py
"""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "7d2c7178ee9f": {
        "4": "test_clearance_admits_a_reading_judged_as_a_retirement",
    },
}

_TID = "7d2cf1x7e0aa"
_PROOF = "cairn/devices/codemother/machines/clearance/proofs/test_clearance.py"
_REL = f"measurements/retire/{_TID}-20200101T000000000000Z.json"


def _lacks(reading, commons: Path) -> list[dict]:
    clearance = importlib.import_module("cairn.devices.codemother.machines.clearance.clearance")

    def seal_reader(path, artifact=False):
        return {"evidence": {"hollow": {_TID: reading}}}

    ticket = {"id": _TID, "node_class": "code-seam"}
    return clearance.hollow_lacks(ticket, [_PROOF], repo_root=_REPO_ROOT,
                                  seal_reader=seal_reader, commons_root=commons)


def _record(commons: Path, body) -> None:
    p = commons / _REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")


def _reading(record=_REL, callers=None) -> dict:
    return {"judged_as": "retirement", "record": record, "callers": [] if callers is None else callers}


def test_clearance_admits_a_reading_judged_as_a_retirement():
    with tempfile.TemporaryDirectory() as t:
        commons = Path(t) / "CairnCommons"
        _record(commons, {"ticket": _TID, "callers": []})
        got = _lacks(_reading(), commons)
        assert got == [], f"a clean retirement reading must yield [], got {[l['kind'] for l in got]}"

    cases = [
        ("no record", _reading(record=None), {"ticket": _TID, "callers": []}),
        ("a record that does not resolve", _reading(record=_REL.replace("2020", "2021")),
         {"ticket": _TID, "callers": []}),
        ("callers on the reading", _reading(callers=["p.py"]), {"ticket": _TID, "callers": []}),
        ("callers in the record", _reading(), {"ticket": _TID, "callers": ["p.py"]}),
        ("a record that does not parse", _reading(), "{not json"),
    ]
    for what, reading, body in cases:
        with tempfile.TemporaryDirectory() as t:
            commons = Path(t) / "CairnCommons"
            _record(commons, body)
            got = _lacks(reading, commons)
            kinds = sorted(l["kind"] for l in got)
            assert kinds == ["hollow_retirement_unproven"], f"{what}: want the retirement lack, got {kinds}"
            assert "cairn codemother retire --restored" in json.dumps(got), f"{what}: no fix named: {got}"


def main() -> int:
    failed = 0
    for name in PROVES["7d2c7178ee9f"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED ({failed} failed)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
