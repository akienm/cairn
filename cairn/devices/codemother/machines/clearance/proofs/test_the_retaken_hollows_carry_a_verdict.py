"""Proof for ticket d83b0a3e4605 — the two PROVED tickets re-taken over the fixed gate carry a verdict.

Measured 2026-12-13 by the reach scan: c605d4e8fe69 and 0c2c3f53c2be crossed into PROVED over a build
file no tooth measured, and the gate read only the per-file map. Since af696cbaa7b8 the tester seals
the run's verdict and reasons beside the reading; since cc2aa2dbd259 ``hollow_lacks`` reads them. Both
tickets were re-taken (`cairn test --hollow <id> --seal`). This proof reads their STANDING seals, live:

  - every proof whose PROVES declares the ticket carries ``evidence.hollow_anchor[<id>]`` with a verdict;
  - ``hollow_lacks`` over the ticket never reads ``legacy: no verdict``;
  - a red verdict's lack names every file its reasons name, and a green one leaves no verdict lack.

A red re-take is not this proof failing: it kicks that ticket back with the file named, and the
tooth still holds (the lack must name the files). Invariants only, never a snapshot of which way
the run went. ``clearance`` is resolved at call time.

    python3 cairn/devices/codemother/machines/clearance/proofs/test_the_retaken_hollows_carry_a_verdict.py
"""
from __future__ import annotations

import ast
import importlib
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "d83b0a3e4605": {
        "1": "test_c605_carries_a_verdict_the_gate_reads",
        "2": "test_0c2c_carries_a_verdict_the_gate_reads",
    },
}


def _ticket(tid: str) -> dict:
    commons = _REPO_ROOT.parent / "CairnCommons" / "tickets"
    hits = [p for p in commons.glob(f"{tid}-*.json") if not p.name.endswith(".state.json")]
    assert len(hits) == 1, (tid, hits)
    return json.loads(hits[0].read_text(encoding="utf-8"))


def _seal(proof: str) -> dict:
    """The proof's standing seal, read by the same reader the gate reads it with."""
    from cairn.tools.base.validation import latest_seal
    seal = latest_seal(str(_REPO_ROOT / proof), artifact=False)
    assert isinstance(seal, dict), f"{proof} has no standing seal"
    return seal


def _proves(path: Path) -> set:
    """The ticket ids a proof module's literal PROVES dict declares (none when it has none)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if "PROVES" not in text:
        return set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "PROVES" for t in node.targets):
            try:
                return set(ast.literal_eval(node.value))
            except ValueError:
                return set()
    return set()


def _carries_a_verdict(tid: str) -> None:
    clearance = importlib.import_module("cairn.devices.codemother.machines.clearance.clearance")
    ticket = _ticket(tid)
    # The proofs the hollow READ for this ticket: those declaring PROVES for it whose standing seal
    # carries a hollow reading for it. A proof can declare PROVES and still sit outside the ticket's
    # crossings (0c2c's test_the_roots_bend_only_under_a_scratch_home), and the hollow never reads it.
    proofs = sorted(str(p.relative_to(_REPO_ROOT)) for p in (_REPO_ROOT / "cairn").rglob("proofs/test_*.py")
                    if tid in _proves(p) and tid in ((_seal(str(p.relative_to(_REPO_ROOT))).get("evidence") or {}).get("hollow") or {}))
    assert proofs, f"no standing seal carries a hollow reading for {tid}"
    reasons: list[str] = []
    verdicts = set()
    for proof in proofs:
        anchor = ((_seal(proof).get("evidence") or {}).get("hollow_anchor") or {}).get(tid)
        assert isinstance(anchor, dict) and anchor.get("verdict") in ("green", "red"), \
            f"{proof}'s standing reading for {tid} carries no verdict: {anchor!r}"
        verdicts.add(anchor["verdict"])
        reasons += [str(r) for r in anchor.get("reasons") or []]
    lacks = clearance.hollow_lacks({**ticket, "id": tid}, [str(_REPO_ROOT / p) for p in proofs],
                                   repo_root=_REPO_ROOT)
    kinds = [l["kind"] for l in lacks]
    assert "hollow_verdict_legacy" not in kinds, f"{tid} still reads legacy: {lacks}"
    named = sorted({r.split(": ", 1)[1].split(" ", 1)[0] for r in reasons
                    if r.startswith(("unwritten: ", "unplanned: "))})
    red = [l for l in lacks if l["kind"] == "hollow_verdict_red"]
    if verdicts == {"green"}:
        assert not red, f"{tid} is green yet the gate reds its verdict: {red}"
    else:
        assert red, f"{tid}'s sealed run is red and the gate did not red it: {lacks}"
        got = sorted({f for l in red for f in l["values"]["files"]})
        assert got == named, f"{tid}: the gate names {got}, the reasons name {named}"
    print(f"{tid}: verdict {sorted(verdicts)} on {len(proofs)} proof(s); gate names {named or 'nothing'}")


def test_c605_carries_a_verdict_the_gate_reads():
    _carries_a_verdict("c605d4e8fe69")


def test_0c2c_carries_a_verdict_the_gate_reads():
    _carries_a_verdict("0c2c3f53c2be")


def main() -> int:
    bad = 0
    for name in PROVES["d83b0a3e4605"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:500]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
