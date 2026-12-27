"""Proof for the tester's runner: a seal carries a closure only for a proof inside the repo, and
a real run reports one.

RE-HOMED, NOT NEW (2026-12-27, ticket 452d4e2eb479). These two teeth stood in
cairn/devices/tester/proofs/test_validation_store.py. When the store's contract teeth moved to the
store's own address, these stayed with the tester: they assert the tester's runner
(``_read_closure`` and ``run_proof``), not the store. Their bodies and the two helpers they use
are moved byte for byte; only the imports around them are new.

    bin/cairn test cairn/devices/tester/proofs/test_the_runner_seals_its_closure.py     # exit 0 = green
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.validation_store import validation_store as vs  # noqa: E402
from cairn.devices.tester.device import TesterDevice  # noqa: E402

_GREEN_FIXTURE = _REPO_ROOT / "cairn" / "devices" / "tester" / "proofs" / "fixtures" / "green_proof.py"


@contextlib.contextmanager
def _repo_root_is(root):
    """Point the store's notion of "the repo" at a fixture tree, for the length of a tooth.

    Closure entries are repo-relative BY DESIGN — a seal must survive the repo being checked
    out at a different path — so a closure tooth cannot run on files outside the repo without
    either writing into the real tree (which a proof may not do) or moving the root. Moving
    the root is the honest one: it is the module's own constant, and pointing it at a
    throwaway tree is what makes the files editable without touching anything real.
    """
    was = vs._REPO_ROOT
    vs._REPO_ROOT = str(root)
    try:
        yield
    finally:
        vs._REPO_ROOT = was


def _closure_fixture(tmp):
    """A component with a file the proof imports and one it does not — the whole question."""
    root = Path(tmp)
    comp = root / "comp"
    (comp / "proofs").mkdir(parents=True)
    (comp / "used.py").write_text("X = 1\n", encoding="utf-8")
    (comp / "unused.py").write_text("Y = 1\n", encoding="utf-8")
    proof = comp / "proofs" / "test_thing.py"
    proof.write_text("import comp.used\n", encoding="utf-8")
    return root, comp, proof, ["comp/proofs/test_thing.py", "comp/used.py"]


def test_a_proof_OUTSIDE_the_repo_SEALS_no_closure_rather_than_an_EMPTY_one():
    """THE TWO ENDS MUST AGREE ABOUT THE RECIPE, and for one afternoon they did not.

    The re-check discards a closure that does not name its own proof (the tooth above). The
    seal-taking end had no such guard, on the reasoning that ``repo_relative_closure`` unions
    the proof in unconditionally — it does, and then drops it again, because the filter keeps
    only files under this repo and a proof run from a fixture directory is not one. So a
    stand-in proof under ``/tmp`` sealed a closure of ZERO files, whose sha256 is the sha256
    of no input at all, and the re-check then answered under the DIRECTORY recipe and read a
    mismatch. Measured 2026-09-08 by ``test_tester.py``'s sink tooth: a green proof that had
    just been sealed read expired, against code that had not moved.

    A false red is the same defect as a false green pointed the other way — worse here,
    because it is unattributable: nothing in the record says which recipe produced which
    number. The guard is the same predicate at both ends, which is the only way two ends
    cannot drift apart (Law 1).
    """
    from cairn.devices.tester.device import _read_closure
    with tempfile.TemporaryDirectory() as tmp:
        outside = Path(tmp) / "somecomp" / "proofs" / "test_thing.py"
        outside.parent.mkdir(parents=True)
        outside.write_text("# a proof the repo has never heard of\n", encoding="utf-8")
        report = Path(tmp) / "closure.json"
        report.write_text(json.dumps([str(outside)]), encoding="utf-8")

        assert _read_closure(str(report), str(outside)) is None, (
            "a proof outside the repo sealed a closure — and an empty closure digests to the "
            "hash of nothing, which no re-check can ever reproduce")

    # ...and the inside case is unharmed: a real proof still reports a real closure naming
    # itself. Asserting only the None would pass on a guard that returned None for everything.
    with tempfile.TemporaryDirectory() as tmp:
        root, comp, proof, _ = _closure_fixture(tmp)
        with _repo_root_is(root):
            report = Path(tmp) / "closure.json"
            report.write_text(json.dumps([str(proof), str(comp / "used.py")]),
                              encoding="utf-8")
            got = _read_closure(str(report), str(proof))
            assert got and vs.repo_relative_closure([], str(proof))[0] in got, (
                f"a real closure must survive the guard and name its own proof: {got}")


def test_the_RUNNER_actually_REPORTS_a_closure_end_to_end():
    """The instrument, fired for real — the half no unit tooth can reach.

    Everything above measures the recipe over a closure handed to it. This measures that a
    closure ARRIVES at all: the wrapper runs the subject the way ``python <proof>`` does,
    reads ``sys.modules`` at exit, and the seal carries the result. The named risk is that
    the wrapper changes the reading — so the fixture's verdict is asserted too, because an
    instrument that turns a green proof red has not measured the proof.
    """
    record = TesterDevice().run_proof(_GREEN_FIXTURE, sink="none", isolation="none")
    assert record["verdict"] == "green", (
        f"the closure wrapper changed a green fixture's verdict: {record['evidence']}")
    closure = record["evidence"].get("fingerprint_closure")
    assert isinstance(closure, list) and closure, (
        f"no closure came back from a real run: {record['evidence'].get('fingerprint_closure_absent')}")
    mine = os.path.relpath(str(_GREEN_FIXTURE), str(_REPO_ROOT)).replace(os.sep, "/")
    assert mine in closure, f"the closure does not name the proof it is about: {closure}"
    assert all(not c.startswith("..") and c.endswith(".py") for c in closure), closure
    assert record["evidence"]["source_fingerprint"] == vs.source_fingerprint(
        str(_GREEN_FIXTURE), closure=closure), (
        "the sealed fingerprint is not the hash of the closure the seal records — the two "
        "halves of the pair disagree at the moment they are written")


def _main() -> int:
    checks = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    assert len(checks) >= 2, f"the derived roster collapsed: {len(checks)}"
    for check in checks:
        check()
        print(f"  PASS  {check.__name__}")
    print("green — the runner seals a closure only for a proof inside the repo, and a real run reports one")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
