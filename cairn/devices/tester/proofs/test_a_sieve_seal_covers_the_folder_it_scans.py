"""Proof: a proof's SCANS globs are in its seal, so an edit to a file it reads as text, or a new
file its globs match, moves the fingerprint and the reseal re-runs it.

Ticket 76a5e369f7b6. Measured 2026-11-20: two tester sieves read files as text, a repair to
those files could not move their fingerprints, and the build commits' reseals kept them as
settled red while diagnostic runs read them green. Measured again 2026-12-02:
test_a_proof_declares_its_own_time_limit read the two hollow proofs' time limits as text,
its 12-file closure named neither, and it stayed sealed green for a day after both changed.

The fixture is THIS FILE run with ``CAIRN_SCANS_FIXTURE`` set: it reads test_hollow.py as
text, imports nothing of it, and exits green (today's case in miniature). Its SCANS glob is
below. The tester seals it through ``TesterDevice().run_proof``, the door every seal takes.
The edit and add teeth never touch a repo file: they copy the seal's closure into a scratch
mirror and point the store's repo root at the mirror for the re-check.

  1. The seal records evidence.scans and a closure naming every file the glob matches.
  2. An edit to a matched file moves sealed_fingerprint_now off the recorded fingerprint.
  3. A new file the glob matches moves it too.
  4. reseal with skip_settled over a red seal re-runs the proof once a scanned file moved,
     and keeps it settled-red while nothing did.
  (constraint) closure_of unions the glob's matches; a seal without a closure still reads None.
  5. read_scans names a glob that matches nothing, reaches outside the repo, or a SCANS that
     is no literal, and records none of them.
  6. The two tester sieves declare the folders they scan.
  (constraint) The path-load proof (ticket 6e50ed204abc) still holds.
  7. test_a_proof_declares_its_own_time_limit declares exactly the tester proofs it reads as
     text: derived from its source, never a hand list (ticket facc427a5070 moved the instance:
     the hollow pair was read only by the at-rest tooth facc retired, and a list naming them
     went stale the way the hollow pair's closure once did; the why stands, the tooth changed,
     not the code it measures). It replaces the removed tooth
     test_the_time_limit_proof_declares_the_hollow_proofs_it_reads, which named that pair.

    python3 cairn/devices/tester/proofs/test_a_sieve_seal_covers_the_folder_it_scans.py
"""

from __future__ import annotations

import os
import sys

_FIXTURE_ENV = "CAIRN_SCANS_FIXTURE"

# What the fixture reads as text. Also this proof's own declaration: its seal covers them.
SCANS = ["cairn/devices/tester/proofs/test_hollow*.py"]

if os.environ.get(_FIXTURE_ENV) == "1":
    # The fixture: stdlib only, and one read as text. Nothing here imports the file it reads.
    from pathlib import Path
    _text = (Path(__file__).resolve().parent / "test_hollow.py").read_text(encoding="utf-8")
    assert "PROOF_TIMEOUT_S" in _text
    print("  ok   test_the_fixture_read_a_sibling_as_text")
    raise SystemExit(0)

import contextlib  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 300

PROVES = {
    "76a5e369f7b6": {
        "1": "test_the_seal_records_its_scans_and_their_matches",
        "2": "test_an_edit_to_a_scanned_file_stales_the_seal",
        "3": "test_a_new_matching_file_stales_the_seal",
        "4": "test_reseal_reruns_a_red_whose_scanned_file_moved",
        "5": "test_a_scan_that_reads_nothing_is_named_not_recorded",
        "6": "test_the_tester_sieves_declare_what_they_scan",
        "7": "test_the_time_limit_proof_declares_the_tester_proofs_it_reads",
    },
    "03b4391f809b": {
        "1": "test_the_time_limit_proof_declares_the_tester_proofs_it_reads",
    },
}
# The plan's two constraints have teeth too, unkeyed: test_closure_of_unions_the_scans (closure_of
# returns None exactly where it did) and test_the_path_load_proof_still_holds.

_SELF = Path(__file__).resolve()
_REL = _SELF.relative_to(_REPO_ROOT).as_posix()
_HOLLOW = "cairn/devices/tester/proofs/test_hollow.py"
_SEAL: dict = {}


def _seal() -> dict:
    """Seal this file in fixture mode, once; the teeth read the same record."""
    if _SEAL:
        return _SEAL
    from cairn.devices.tester.device import TesterDevice
    prior = os.environ.get(_FIXTURE_ENV)
    os.environ[_FIXTURE_ENV] = "1"
    try:
        record = TesterDevice().run_proof(_SELF, sink="none", isolation="none")
    finally:
        if prior is None:
            os.environ.pop(_FIXTURE_ENV, None)
        else:
            os.environ[_FIXTURE_ENV] = prior
    assert record["verdict"] == "green", record["evidence"].get("stderr_tail")
    _SEAL.update(record)
    return _SEAL


def _mirror() -> Path:
    """A scratch copy of every file the seal's closure names, at the same relative paths."""
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.tools.validation_store.validation_store import closure_of
    root = scratch_dir("cairn-scans-")
    # The glob's matches are copied by this proof's own expansion, not only by the closure, so
    # a build that drops them reds on the assertion rather than on a missing mirror file.
    found = {p.relative_to(_REPO_ROOT).as_posix() for g in SCANS for p in _REPO_ROOT.glob(g)}
    for rel in sorted(set(closure_of(_seal()) or []) | found):
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_REPO_ROOT / rel, dst)
    return root


@contextlib.contextmanager
def _rooted_at(root: Path):
    """The store reads its repo root at call time; point it at ``root`` for the re-check."""
    from cairn.tools.validation_store import validation_store as vs
    prior = vs._REPO_ROOT
    vs._REPO_ROOT = str(root)
    try:
        yield
    finally:
        vs._REPO_ROOT = prior


def test_the_seal_records_its_scans_and_their_matches():
    from cairn.tools.validation_store.validation_store import scan_matches
    evidence = _seal()["evidence"]
    assert evidence.get("scans") == SCANS, f"the seal does not record the scans: {evidence.get('scans')}"
    closure = evidence.get("fingerprint_closure")
    assert isinstance(closure, list), evidence.get("fingerprint_closure_absent")
    matches = scan_matches(SCANS)[0]
    assert _HOLLOW in matches and len(matches) > 1, matches
    missing = [m for m in matches if m not in closure]
    assert not missing, f"matched but not in the closure: {missing}"


def test_an_edit_to_a_scanned_file_stales_the_seal():
    from cairn.tools.validation_store.validation_store import sealed_fingerprint_now
    seal, root = _seal(), _mirror()
    recorded = seal["evidence"]["source_fingerprint"]
    with _rooted_at(root):
        assert sealed_fingerprint_now(str(root / _REL), seal) == recorded, "the mirror re-takes another number"
        (root / _HOLLOW).write_text((root / _HOLLOW).read_text() + "\nPROOF_TIMEOUT_S = 1\n")
        assert sealed_fingerprint_now(str(root / _REL), seal) != recorded, (
            "an edit to a file the proof reads as text left its seal standing")


def test_a_new_matching_file_stales_the_seal():
    from cairn.tools.validation_store.validation_store import sealed_fingerprint_now
    seal, root = _seal(), _mirror()
    recorded = seal["evidence"]["source_fingerprint"]
    with _rooted_at(root):
        assert sealed_fingerprint_now(str(root / _REL), seal) == recorded, "the mirror re-takes another number"
        (root / "cairn/devices/tester/proofs/test_hollow_zz_new.py").write_text("x = 1\n")
        assert sealed_fingerprint_now(str(root / _REL), seal) != recorded, (
            "a new file the glob matches left the seal standing")


def test_reseal_reruns_a_red_whose_scanned_file_moved():
    from cairn.devices.tester import reseal as rs
    red = dict(_seal(), verdict="red")

    class _Tester:
        calls = 0

        def run_proof(self, proof, **kw):
            _Tester.calls += 1
            return {"verdict": rs.TIMEOUT, "evidence": {"conditions": {"timeout": 1}}}

    class _Raiser:
        def raise_trouble(self, *a, **kw):
            pass

        def clear_trouble(self, *a, **kw):
            pass

    root = _mirror()
    proof = root / _REL
    saved = (rs.standing, rs.rung4_refusal, rs.sweep_scratch)
    rs.standing = lambda p: {"proven": False, "seal": red, "why": "red"}
    rs.rung4_refusal = lambda p, r: None
    rs.sweep_scratch = lambda: None
    try:
        with _rooted_at(root):
            still = rs.reseal(proof, tester=_Tester(), raiser=_Raiser(), skip_settled=True)
            assert still["outcome"] == "settled-red" and _Tester.calls == 0, still
            (root / _HOLLOW).write_text((root / _HOLLOW).read_text() + "\n# moved\n")
            moved = rs.reseal(proof, tester=_Tester(), raiser=_Raiser(), skip_settled=True)
    finally:
        rs.standing, rs.rung4_refusal, rs.sweep_scratch = saved
    assert moved["outcome"] != "settled-red" and _Tester.calls == 1, (
        f"a red over a moved scanned file was kept as settled: {moved}")


def test_closure_of_unions_the_scans():
    from cairn.tools.validation_store.validation_store import closure_of, scan_matches
    bare = {"evidence": {"fingerprint_closure": [_REL]}}
    assert closure_of(bare) == [_REL]
    scanned = {"evidence": {"fingerprint_closure": [_REL], "scans": SCANS}}
    assert closure_of(scanned) == sorted({_REL, *scan_matches(SCANS)[0]})
    assert closure_of({"evidence": {"scans": SCANS}}) is None, "no closure must still read None"
    assert closure_of({"evidence": {}}) is None


def test_a_scan_that_reads_nothing_is_named_not_recorded():
    from cairn.devices.tester.device import read_scans
    from cairn.tools.scratch.scratch import scratch_dir
    d = scratch_dir("cairn-scans-read-")
    p = d / "test_fixture.py"
    p.write_text('SCANS = ["%s", "cairn/no/such/*.zz", "../outside/*.py", "/etc/*"]\n' % _HOLLOW)
    kept, refused = read_scans(p)
    assert kept == [_HOLLOW], kept
    named = {r["glob"] for r in refused}
    assert named == {"cairn/no/such/*.zz", "../outside/*.py", "/etc/*"}, refused
    p.write_text("import os\nSCANS = [os.sep]\n")
    kept, refused = read_scans(p)
    assert kept is None and refused and "literal" in refused[0]["why"], (kept, refused)
    p.write_text("x = 1\n")
    assert read_scans(p) == (None, [])


def test_the_tester_sieves_declare_what_they_scan():
    from cairn.devices.tester.device import read_scans
    want = {
        "test_the_testers_proofs_reach_temp_only_through_the_scratch_door.py":
            "cairn/devices/tester/**/proofs/test_*.py",
        "test_tester_proofs_measure_only_tester.py": "cairn/devices/tester/**/*.py",
    }
    for name, glob in want.items():
        kept, refused = read_scans(_SELF.parent / name)
        assert kept and glob in kept and not refused, (name, kept, refused)


def test_the_path_load_proof_still_holds():
    out = subprocess.run(
        [sys.executable, str(_SELF.parent / "test_a_module_loaded_by_path_is_in_the_seals_closure.py")],
        capture_output=True, text=True, cwd=str(_REPO_ROOT), timeout=240)
    assert out.returncode == 0, out.stdout[-1500:] + out.stderr[-1500:]


def _proof_names_read_as_text(path: Path, proof_names: set) -> set:
    """The tester proof file names the source at ``path`` spells in code: string constants
    outside docstrings and outside its own SCANS assignment, matched against ``proof_names``.
    A docstring that only mentions a sibling is not a read, and SCANS naming a file is the
    declaration under test, not a read of it."""
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip: set = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                skip.add(id(body[0].value))
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "SCANS" for t in node.targets):
            skip.update(id(n) for n in ast.walk(node.value))
    found: set = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in skip):
            found.update(n for n in proof_names if n in node.value)
    return found


def test_the_time_limit_proof_declares_the_tester_proofs_it_reads():
    from cairn.devices.tester.device import read_scans
    from cairn.tools.validation_store.validation_store import scan_matches
    target = _SELF.parent / "test_a_proof_declares_its_own_time_limit.py"
    kept, refused = read_scans(target)
    assert not refused, refused
    matches = {Path(m).name for m in scan_matches(kept or [])[0]
               if Path(m).parent.as_posix() == "cairn/devices/tester/proofs"}
    names = {p.name for p in _SELF.parent.glob("test_*.py")} - {target.name}
    read = _proof_names_read_as_text(target, names)
    assert read, f"{target.name} reads no tester proof as text: the derivation found nothing to check"
    assert read <= matches, f"read as text and not declared: {sorted(read - matches)} (SCANS {kept})"
    assert matches <= read, f"declared and never read: {sorted(matches - read)} (SCANS {kept})"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
