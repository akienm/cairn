"""Proof for ticket a4ee5cb36a73: a seal this host cannot rewrite holds no reached component yellow,
and stays as loud as it was.

Outline 9.4.2.3.7.1-2. MEASURED 2026-12-20: 8 seals no reseal on this host rewrites (6 greens taken
on Windows, whose teeth print UNRAN here so the tester writes nothing; 1 red; 1 red orphan, its
proof gone) kept stale ``evidence.reached`` digests for 36 components, so every hourly tier read
those 36 'component-waits-on-dependents' and resealed their whole proof sets for nothing (34 of
88 components, 4.06 h, of the 03:00 tier's pass 1).

Fixture: component R and dependents sealed reaching R at a digest R has since moved past: DRED (red),
DOWED (owed), DORPHAN (a red seal whose proof is gone, beside a live proof), DWIN (green, taken under
a Windows interpreter), and in tooth 2 DHERE (green, taken under this host's interpreter).

  1. R carries no component-waits-on-dependents entry while only DRED, DOWED, DORPHAN and DWIN wait;
  2. with DHERE also waiting, R waits on DHERE's proof alone;
  3. each of the four reads as it read before this ticket, at its own address: DRED and DOWED red by
     component_color, DWIN yellow by a_reached_component_moved, DORPHAN's seal on disk byte for byte
     (the tester's whole-tree orphan scan names it); a build that drops them from the census, the
     seal walk or the store fails here.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_seal_this_host_cannot_rewrite_holds_no_reader_yellow.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"a4ee5cb36a73": {
    "1": "test_a_seal_this_host_cannot_rewrite_holds_no_wait",
    "2": "test_a_seal_this_host_can_rewrite_still_holds_the_wait_alone",
    "3": "test_each_unrewritable_seal_reads_as_loud_as_before"}}

WIN = "C:\\Users\\akien\\.cairn\\venv\\bin\\python3.exe 3.14.10"
HERE = f"{sys.executable} {sys.version.split()[0]}"
FOUR = ("dred", "dowed", "dorphan", "dwin")


def _seal(comp: Path, stem: str, fp: str, *, verdict: str = "green", reached: dict | None = None,
          interpreter: str = HERE) -> None:
    ev = {"source_fingerprint": fp, "conditions": {"interpreter": interpreter},
          "teeth_green": ["test_x"] if verdict == "green" else []}
    if reached is not None:
        ev["reached"] = reached
    if verdict == "owed":
        ev["unmeasured_on"] = {"host": "elsewhere", "os": "nt"}
        ev["owed_teeth"] = ["test_x"]
    (comp / "validations").mkdir(exist_ok=True)
    (comp / "validations" / f"{stem}.json").write_text(json.dumps([{
        "claim": stem, "caller": "fixture", "date": "2026-12-20T00:00:00", "method": "fixture",
        "verdict": verdict, "evidence": ev, "falsifier": "fixture", "horizon": "fixture"}]),
        encoding="utf-8")


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / "proofs" / f"test_{name}.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    return c


def _world(tag: str, *, with_here: bool = False) -> Path:
    """R sealed, its dependents sealed reaching R, then R resealed with a second proof: R's digest
    moves past every dependent's record."""
    from cairn.devices.codemother.machines.build_inspector.inspector import _source_fingerprint
    from cairn.tools.validation_store.validation_store import seal_digest
    root = Path(scratch_dir(f"testing-a4ee-{tag}-"))
    r = _component(root, "r")
    _seal(r, "test_r", _source_fingerprint(r))
    old = {"cairn/r": seal_digest(str(r))}
    kinds = list(FOUR) + (["dhere"] if with_here else [])
    for name in kinds:
        d = _component(root, name)
        verdict = {"dred": "red", "dowed": "owed", "dorphan": "red"}.get(name, "green")
        _seal(d, f"test_{name}", _source_fingerprint(d), verdict=verdict, reached=old,
              interpreter=WIN if name == "dwin" else HERE)
        if name == "dorphan":
            (d / "proofs" / "test_dorphan.py").unlink()
            (d / "proofs" / "test_kept.py").write_text("def test_z():\n    pass\n", encoding="utf-8")
            _seal(d, "test_kept", _source_fingerprint(d))
    (r / "proofs" / "test_r2.py").write_text("def test_y():\n    pass\n", encoding="utf-8")
    _seal(r, "test_r", _source_fingerprint(r))
    _seal(r, "test_r2", _source_fingerprint(r))
    assert seal_digest(str(r)) != old["cairn/r"], "R's digest did not move: no dependent is stale"
    return root


def _waits(report: dict) -> list[dict]:
    return [y for y in report.get("yellow", [])
            if y.get("kind") == "component-waits-on-dependents" and y.get("component") == "r"]


def test_a_seal_this_host_cannot_rewrite_holds_no_wait():
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    root = _world("none")
    report = inspect(root=root / "cairn")
    assert _waits(report) == [], f"R waits on seals no reseal here can rewrite: {_waits(report)}"


def test_a_seal_this_host_can_rewrite_still_holds_the_wait_alone():
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    root = _world("here", with_here=True)
    waits = _waits(inspect(root=root / "cairn"))
    assert len(waits) == 1 and waits[0]["waiting_on"] == ["cairn/dhere/proofs/test_dhere.py"], waits


def test_each_unrewritable_seal_reads_as_loud_as_before():
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    root = _world("loud")
    orphan = root / "cairn" / "dorphan" / "validations" / "test_dorphan.json"
    before = orphan.read_bytes()
    report = inspect(root=root / "cairn")
    color = {f["component"] for f in report["findings"] if f["method"] == "component_color"}
    assert {"dred", "dowed"} <= color, f"the red or the owed seal stopped reading red: {sorted(color)}"
    moved = [y for y in report.get("yellow", []) if y.get("method") == "a_reached_component_moved"
             and y.get("component") == "dwin" and "test_dwin.py" in json.dumps(y, default=str)]
    assert moved, f"the Windows green stopped reading yellow: {report.get('yellow')}"
    assert orphan.is_file() and orphan.read_bytes() == before, "the orphan seal was moved or rewritten"
    assert not (root / "cairn" / "dorphan" / "proofs" / "test_dorphan.py").exists(), "the orphan grew a proof"
    for name in FOUR:
        seal = root / "cairn" / name / "validations" / f"test_{name}.json"
        assert seal.is_file(), f"{name}'s seal left the store"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
