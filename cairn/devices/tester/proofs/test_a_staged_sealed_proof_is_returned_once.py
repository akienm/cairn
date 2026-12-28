"""Proof for ticket 3213aed6b00c: a staged proof that already holds a seal is returned once.

``proofs_touching`` (cairn/devices/tester/reseal.py) picks what a commit's reseal runs: the
census rows of the component owning a staged file, plus (ticket a76fac6b650a) a staged
proofs/test_*.py that has no seal yet. a76f's tooth a_new_staged_proof_is_sealed holds the
second half; no tooth stages a proof that IS sealed, so nothing held that such a proof joins the
run once rather than once as a row and again as a "fresh" proof. A proof run twice in one reseal
writes its seal twice and doubles the commit's wall time.

This proof measures only cairn/devices/tester (RULE 1), over a scratch component outside the repo.

  1. A STAGED SEALED PROOF IS RETURNED EXACTLY ONCE. With the proof staged and its seal standing
     (a census row and a validations file on disk), ``proofs_touching`` returns it once.

    python3 cairn/devices/tester/proofs/test_a_staged_sealed_proof_is_returned_once.py
"""
import json
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"3213aed6b00c": {"1": "a_staged_sealed_proof_is_returned_once"}}


def a_staged_sealed_proof_is_returned_once():
    from cairn.devices.tester.reseal import proofs_touching
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        comp = root / "cairn" / "devices" / "demo"
        (comp / "proofs").mkdir(parents=True)
        (comp / "validations").mkdir()
        sealed = comp / "proofs" / "test_sealed.py"
        sealed.write_text("print('ok')\n")
        (comp / "validations" / "test_sealed.json").write_text(json.dumps([{"verdict": "pass"}]))
        rows = [{"proof": sealed, "component": comp, "seal": {}}]
        got = proofs_touching([sealed.relative_to(root).as_posix()], root=root, rows=rows)
        hits = [p for p in got if Path(p).resolve() == sealed.resolve()]
        assert len(hits) == 1, f"the staged sealed proof should be returned once, got {len(hits)}: {got}"


def _main() -> int:
    from cairn.tools.proof_coverage.proof_coverage import run_teeth
    return run_teeth([a_staged_sealed_proof_is_returned_once])


if __name__ == "__main__":
    raise SystemExit(_main())
