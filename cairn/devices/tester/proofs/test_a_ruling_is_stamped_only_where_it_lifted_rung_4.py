"""Proof for ticket 26f844105380: a reseal stamps a ruling only on a proof whose ladder it lifted.

Measured 2026-12-27 on 1515f3b2ee29's land 6ef51a7d1: CAIRN_RESEAL_RULING was admitted, and the
reseal printed 'RESEAL (rung 4)' on four proofs and stamped reseal_ruling on all four validations,
though no ladder was open on any of them, so rung 4 gated nothing. A validation is a record of
truth (Law 7): a ruling stamp has to mean the ruling lifted something.

1. a green under a ruling over a proof with no open ladder lands at rung 1, and over an open
   ladder whose bound the proof's bytes did not move past lands at rung 2 (the plain seal's
   carry_ladder alike); none stamps reseal_ruling, and the result's ruling is None;
2. a green under an admitted ruling over an open ladder whose bound the proof's bytes moved past
   lands at rung 4 with reseal_ruling stamped.

Every tooth runs over a scratch component with a faked tester and raiser, as test_reseal_door.py does.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester.device import GREEN, RED  # noqa: E402
from cairn.devices.tester.reseal import (  # noqa: E402
    carry_ladder, proof_sha256, read_ladder, reseal, trouble_identity,
)
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.validation_store.validation_store import (  # noqa: E402
    persist_validation, read_validations, source_fingerprint,
)
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {
    "26f844105380": {
        "1": "test_a_ruling_over_a_ladder_it_did_not_lift_is_not_stamped",
        "2": "test_a_ruling_that_lifted_rung_4_is_stamped_at_rung_4",
    },
}

# the confirmed ruling test_reseal_door.py leans on: rung 4 admits it, so tooth 2 is a real lift
_RULING = "2026-09-06-a-seal-that-cannot-be-reproven-is-red-then-repaired-then-a-trouble-then-design"


def _component() -> tuple[Path, Path]:
    root = scratch_dir("cairn-rulingstamp-") / "widget"
    (root / "proofs").mkdir(parents=True)
    (root / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    proof = root / "proofs" / "test_widget.py"
    proof.write_text("assert 2 == 2\n", encoding="utf-8")
    return root, proof


def _record(proof: Path, verdict: str, *, evidence=None) -> dict:
    ev = {"source_fingerprint": source_fingerprint(str(proof)),
          "returncode": 0 if verdict == GREEN else 1}
    ev.update(evidence or {})
    return {"claim": f"{proof.name} passes", "caller": "ruling-stamp fixture",
            "date": datetime.now().isoformat(timespec="seconds"),
            "method": "ran the proof as a subprocess and read its exit code",
            "verdict": verdict, "evidence": ev,
            "falsifier": "the proof exits non-zero, or the fingerprint of the code it proves moves",
            "horizon": "valid until the proof file or the code it proves changes"}


def _open_ladder(proof: Path) -> str:
    bound = proof_sha256(proof)
    persist_validation(_record(proof, RED, evidence={"reseal_ladder": {
        "proof_sha256": bound, "opened": "2026-12-27T09:00:00", "last_red": "2026-12-27T09:00:00",
        "passes": 1, "rung": 3, "trouble": trouble_identity(proof), "ruling": None}}),
        proof_path=str(proof))
    assert read_ladder(proof) is not None
    return bound


class _FakeTester:
    def __init__(self, verdict: str):
        self.verdict, self.runs = verdict, 0

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        self.runs += 1
        return _record(Path(proof_path), self.verdict)


class _FakeRaiser:
    def __init__(self):
        self.raised, self.cleared = [], []

    def raise_trouble(self, identity, *, why, detail=None):
        self.raised.append(identity)

    def clear_trouble(self, identity, *, by, what_changed):
        self.cleared.append(identity)


def test_a_ruling_over_a_ladder_it_did_not_lift_is_not_stamped():
    # (a) no ladder: a stale green seal, the code moved, a ruling rides along
    root, proof = _component()
    persist_validation(_record(proof, GREEN), proof_path=str(proof))
    (root / "code.py").write_text("VALUE = 3\n", encoding="utf-8")
    out = reseal(proof, ruling_id=_RULING, tester=_FakeTester(GREEN), raiser=_FakeRaiser())
    seal = read_validations(str(proof))[-1]
    assert out["outcome"] == "resealed" and out["rung"] == 1, out
    assert out.get("ruling") is None, out
    assert "reseal_ruling" not in seal["evidence"], seal["evidence"]

    # (b) an open ladder, the proof's bytes unmoved, the code repaired: rung 2 closes it, unruled
    root, proof = _component()
    bound = _open_ladder(proof)
    (root / "code.py").write_text("VALUE = 2  # repaired\n", encoding="utf-8")
    out = reseal(proof, ruling_id=_RULING, tester=_FakeTester(GREEN), raiser=_FakeRaiser())
    seal = read_validations(str(proof))[-1]
    assert out["outcome"] == "resealed" and out["rung"] == 2 and out["ladder_closed"], out
    assert out.get("ruling") is None, out
    assert "reseal_ruling" not in seal["evidence"], seal["evidence"]
    assert seal["evidence"]["reseal_closed"]["closed_proof_sha256"] == bound, seal["evidence"]

    # (c) the plain seal's carry_ladder over the same unmoved ladder
    root, proof = _component()
    _open_ladder(proof)
    ladder = read_ladder(proof)
    (root / "code.py").write_text("VALUE = 2  # repaired\n", encoding="utf-8")
    sealed = carry_ladder(_record(proof, GREEN), proof, ladder, ruling_id=_RULING)
    assert "reseal_ruling" not in sealed["evidence"], sealed["evidence"]
    assert "reseal_closed" in sealed["evidence"], sealed["evidence"]


def test_a_ruling_that_lifted_rung_4_is_stamped_at_rung_4():
    root, proof = _component()
    bound = _open_ladder(proof)
    proof.write_text("assert 3 == 3   # the claim itself moved\n", encoding="utf-8")
    moved = proof_sha256(proof)
    assert moved != bound
    out = reseal(proof, ruling_id=_RULING, tester=_FakeTester(GREEN), raiser=_FakeRaiser())
    seal = read_validations(str(proof))[-1]
    assert out["outcome"] == "resealed" and out["rung"] == 4 and out["ruling"] == _RULING, out
    assert seal["evidence"]["reseal_ruling"] == _RULING, seal["evidence"]
    assert seal["evidence"]["reseal_closed"]["closed_proof_sha256"] == moved, seal["evidence"]

    # carry_ladder over a moved ladder under the same ruling stamps it too
    root, proof = _component()
    _open_ladder(proof)
    ladder = read_ladder(proof)
    proof.write_text("assert 4 == 4   # moved again\n", encoding="utf-8")
    sealed = carry_ladder(_record(proof, GREEN), proof, ladder, ruling_id=_RULING)
    assert sealed["evidence"]["reseal_ruling"] == _RULING, sealed["evidence"]


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
