"""Proof: close.sh's proved check admits a reading judged as a retirement (ticket 7d2c7178ee9f,
clause 5; outline 9.4.2.3.2.3).

cairn/devices/cc/scripts/hollow_ready.py ``proved`` reads the same seals clearance reads at the
PROVED ask, so the builder stops before crossing. A deletion-only build's reading is
``{"judged_as": "retirement", "record": <rel>, "callers": [...]}``. It is ready only when the
record stands under the commons and names no caller, and the reading names none, which is
clearance's ``hollow_retirement_unproven`` read one step early.

One tooth: a clean retirement reading exits 0; a missing record, callers on the reading, and
callers in the record each exit non-zero naming the proof and ``hollow_retirement_unproven``.
The helper runs as close.sh runs it, a subprocess with the house as cwd.
    python3 cairn/devices/cc/proofs/test_hollow_ready_admits_a_reading_judged_as_a_retirement.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HELPER = HERE.parent / "scripts" / "hollow_ready.py"

# the helper runs as a subprocess and is never imported, so the seal's closure reaches it only here
SCANS = ["cairn/devices/cc/scripts/hollow_ready.py"]

PROVES = {"7d2c7178ee9f": {
    "5": "test_hollow_ready_admits_a_reading_judged_as_a_retirement",
}}

ID = "7d2cf1x7e0bb"
PROOF = "cairn/x/proofs/test_fixture.py"
SOURCE = "cairn/x/x.py"
REL = f"measurements/retire/{ID}-20200101T000000000000Z.json"


def _run(reading: dict, record) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        house, commons = tmp / "cairn", tmp / "CairnCommons"
        link = house / "cairn" / "devices" / "cc" / "scripts" / "hollow_ready.py"
        link.parent.mkdir(parents=True)
        link.symlink_to(HELPER)
        (commons / "tickets").mkdir(parents=True)
        plan = {"id": ID, "title": "a fixture", "decisions": [{"n": 1, "writes_to": [SOURCE, PROOF]}],
                "bounds": {"in": [SOURCE, PROOF], "out": []}}
        (commons / "tickets" / f"{ID}-a-fixture.json").write_text(json.dumps(plan), encoding="utf-8")
        (commons / "tickets" / f"{ID}-a-fixture.state.json").write_text(
            json.dumps({"node_class": "code-seam"}), encoding="utf-8")
        p = house / PROOF
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'PROVES = {{"{ID}": {{"1": "test_one"}}}}\n', encoding="utf-8")
        v = p.parent.parent / "validations" / (p.stem + ".json")
        v.parent.mkdir(parents=True, exist_ok=True)
        v.write_text(json.dumps([{"verdict": "pass", "evidence": {"hollow": {ID: reading}}}]), encoding="utf-8")
        if record is not None:
            r = commons / REL
            r.parent.mkdir(parents=True, exist_ok=True)
            r.write_text(json.dumps(record), encoding="utf-8")
        out = subprocess.run([sys.executable, str(link), ID, str(commons), "proved"], cwd=house,
                             capture_output=True, text=True, timeout=120)
        return out.returncode, out.stdout + out.stderr


def test_hollow_ready_admits_a_reading_judged_as_a_retirement():
    clean = {"judged_as": "retirement", "record": REL, "callers": []}
    code, out = _run(clean, {"ticket": ID, "callers": []})
    assert code == 0, f"a clean retirement reading was refused: {out!r}"
    for what, reading, record in (
            ("no record", clean, None),
            ("callers on the reading", {**clean, "callers": ["p.py"]}, {"ticket": ID, "callers": []}),
            ("callers in the record", clean, {"ticket": ID, "callers": ["p.py"]})):
        code, out = _run(reading, record)
        assert code != 0, f"{what}: the proved check passed: {out!r}"
        assert PROOF in out and "hollow_retirement_unproven" in out, f"{what}: the refusal is unnamed: {out!r}"


def main() -> int:
    bad = 0
    for name in PROVES["7d2c7178ee9f"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:400]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
