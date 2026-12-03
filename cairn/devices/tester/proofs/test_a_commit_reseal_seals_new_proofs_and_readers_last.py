"""Proof for ticket a76fac6b650a: a commit's reseal seals a newly staged proof, and runs a
standing reader after the proofs whose seals it reads.

Measured (the ticket's rows n=1..10): a proof staged with no validations file was in no census
row, so ``proofs_touching`` never returned it and its commit sealed nothing for it; and
``reseal_all`` ran the list in sorted path order, so a reader (test_the_hollow_skips_only_the_
instrument, test_the_hollow_anchor_ignores_instrument_commits) ran before the proofs whose seals
it reads and sealed red over seals the same reseal was about to renew. n=9: two tester proofs
find every seal by LISTING (a corpus scan), and counting those as reads makes them a cycle by
construction, so a seal found by listing its validations directory is not an edge.

This proof measures only cairn/devices/tester (RULE 1); teeth 1 and 3 work over a scratch
component outside the repo, tooth 2 runs the real closure runner over a scratch proof.

  1. A NEW STAGED PROOF IS SEALED. ``proofs_touching`` returns a staged proofs/test_*.py of an
     owning component that has no validations file, beside that component's sealed proofs, in
     census order.
  2. A READER RUNS AFTER THE SEALS IT READS. The closure runner reports, as ``seals_read``, the
     repo seal a run opened by name, and not a seal it found by listing; ``order_by_seals_read``
     puts a reader whose standing seal read another proof's seal after that proof.
  3. A CYCLE IS REFUSED, NAMING BOTH; THE REST KEEP TODAY'S ORDER. Two proofs whose seals read
     each other raise ``ResealRefused`` naming both, ``reseal_all`` refuses both without running
     either, and proofs with no edge keep sorted order.

    python3 cairn/devices/tester/proofs/test_a_commit_reseal_seals_new_proofs_and_readers_last.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"a76fac6b650a": {"1": "a_new_staged_proof_is_sealed",
                          "2": "a_reader_runs_after_the_seals_it_reads",
                          "3": "a_cycle_is_refused_naming_both_and_the_rest_keep_order"},
          "37706818e1c2": {"1": "a_pathspec_that_cannot_name_a_seal_keeps_the_named_read",
                           "2": "an_unfiltered_listing_still_drops_the_named_read"}}

R = _REPO_ROOT
REAL_SEAL = "cairn/devices/tester/validations/test_hollow.json"
LISTED_DIR = "cairn/tools/base/validations"
PASS = 0
FAIL = 0


def _tooth(name, fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {name}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {name}")


def _component(root: Path, name: str) -> Path:
    comp = root / "cairn" / "devices" / name
    (comp / "proofs").mkdir(parents=True)
    (comp / "validations").mkdir()
    return comp


def _proof(comp: Path, stem: str, seals_read=None) -> Path:
    """A proof file, and — when ``seals_read`` is a list — a standing seal carrying it."""
    p = comp / "proofs" / f"{stem}.py"
    p.write_text("print('ok')\n")
    if seals_read is not None:
        (comp / "validations" / f"{stem}.json").write_text(json.dumps(
            [{"verdict": "pass", "evidence": {"seals_read": seals_read}}]))
    return p


def _seal(comp: Path, root: Path, stem: str) -> str:
    return (comp / "validations" / f"{stem}.json").relative_to(root).as_posix()


def a_new_staged_proof_is_sealed():
    from cairn.devices.tester.reseal import proofs_touching
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        comp = _component(root, "demo")
        old = _proof(comp, "test_b_old", seals_read=[])
        new_a = _proof(comp, "test_a_new")
        helper = comp / "proofs" / "fixture_helper.py"
        helper.write_text("x = 1\n")
        rows = [{"proof": old, "component": comp, "seal": {}}]
        staged = [p.relative_to(root).as_posix() for p in (new_a, helper)]
        got = proofs_touching(staged, root=root, rows=rows)
        assert got == [new_a, old], f"expected the new proof beside the sealed one, in census order: {got}"


def a_reader_runs_after_the_seals_it_reads():
    from cairn.devices.tester import device
    from cairn.devices.tester.reseal import order_by_seals_read
    # (a) the runner: one repo seal opened by name, and a repo validations directory read by
    # listing it (read-only); only the named one is a read, and a proof's own seal is none.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        comp = _component(root, "scan")
        proof = comp / "proofs" / "test_reader.py"
        proof.write_text(
            "from pathlib import Path\n"
            f"Path({str(R / REAL_SEAL)!r}).read_text()\n"
            f"for p in Path({str(R / LISTED_DIR)!r}).glob('*.json'):\n"
            "    p.read_text()\n")
        out = root / "closure.json"
        done = subprocess.run([sys.executable, "-c", device._CLOSURE_RUNNER, str(out), str(proof)],
                              capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, f"the runner failed: {done.stderr[-400:]}"
        raw = json.loads(Path(str(out) + ".seals").read_text())
        assert any(Path(d).resolve() == (R / LISTED_DIR).resolve() for d in raw["listed"]), \
            f"the runner did not see the listing — vacuous: {raw['listed']}"
        got = device._read_seals_read(str(out) + ".seals", str(proof))
        assert got == [REAL_SEAL], f"seals_read should be the named repo seal only: {got}"
        own = device._read_seals_read(str(out) + ".seals",
                                      str(R / "cairn/devices/tester/proofs/test_hollow.py"))
        assert own == [], f"a proof's own seal was counted as a read: {own}"
        # n=10: a seal found through ``git ls-files`` was found by listing too (test_hollow
        # hashes every tracked file), so the same named read under a listed tree is no edge.
        lister = comp / "proofs" / "test_lister.py"
        lister.write_text(
            "import subprocess\nfrom pathlib import Path\n"
            f"subprocess.run(['git', '-C', {str(R)!r}, 'ls-files'], capture_output=True)\n"
            f"Path({str(R / REAL_SEAL)!r}).read_text()\n")
        out2 = root / "closure2.json"
        done = subprocess.run([sys.executable, "-c", device._CLOSURE_RUNNER, str(out2), str(lister)],
                              capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, f"the runner failed: {done.stderr[-400:]}"
        raw2 = json.loads(Path(str(out2) + ".seals").read_text())
        assert REAL_SEAL in [Path(s).resolve().relative_to(R.resolve()).as_posix()
                             for s in raw2["opened"]], f"the seal was not opened — vacuous: {raw2}"
        got2 = device._read_seals_read(str(out2) + ".seals", str(lister))
        assert got2 == [], f"a seal under a tree git ls-files listed was counted as a read: {got2}"
    # (b) the order: a_reader sorts first and reads z_read's seal, so it runs after it.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        comp = _component(root, "order")
        z_read = _proof(comp, "test_z_read", seals_read=[])
        a_reader = _proof(comp, "test_a_reader", seals_read=[_seal(comp, root, "test_z_read")])
        m_free = _proof(comp, "test_m_free", seals_read=[])
        got = order_by_seals_read([a_reader, m_free, z_read], root=root)
        assert got.index(z_read) < got.index(a_reader), f"the reader ran before the seal it reads: {got}"
        assert got == [m_free, z_read, a_reader], f"ties should keep sorted order: {got}"


def a_cycle_is_refused_naming_both_and_the_rest_keep_order():
    from cairn.devices.tester.reseal import ResealRefused, order_by_seals_read, reseal_all
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        comp = _component(root, "cycle")
        a = _proof(comp, "test_a", seals_read=[_seal(comp, root, "test_b")])
        b = _proof(comp, "test_b", seals_read=[_seal(comp, root, "test_a")])
        c = _proof(comp, "test_c", seals_read=[])
        d = _proof(comp, "test_d", seals_read=[])
        try:
            order_by_seals_read([a, b, c, d], root=root)
        except ResealRefused as refusal:
            words = str(refusal)
            assert "test_a" in words and "test_b" in words, f"the refusal does not name both: {words}"
        else:
            raise AssertionError("a cycle was ordered instead of refused")
        assert order_by_seals_read([d, c], root=root) == [d, c], "proofs with no edge were reordered"
        out = reseal_all([a, b], order_root=root)
        assert out["results"] == [], f"a proof in the cycle ran: {out['results']}"
        named = sorted(Path(r["proof"]).name for r in out["refusals"])
        assert named == ["test_a.py", "test_b.py"], f"both cycle members should be refused: {out['refusals']}"


def _lister_seals(root: Path, stem: str, ls_args: list) -> list:
    """Run the real closure runner over a scratch proof that lists the repo with
    ``git -C R ls-files <ls_args>`` and then opens REAL_SEAL by name; return its seals_read."""
    from cairn.devices.tester import device
    comp = _component(root, stem)
    proof = comp / "proofs" / f"test_{stem}.py"
    proof.write_text(
        "import subprocess\nfrom pathlib import Path\n"
        f"subprocess.run(['git', '-C', {str(R)!r}, 'ls-files', *{ls_args!r}], capture_output=True)\n"
        f"Path({str(R / REAL_SEAL)!r}).read_text()\n")
    out = root / f"{stem}.json"
    done = subprocess.run([sys.executable, "-c", device._CLOSURE_RUNNER, str(out), str(proof)],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, f"the runner failed: {done.stderr[-400:]}"
    raw = json.loads(Path(str(out) + ".seals").read_text())
    assert REAL_SEAL in [Path(s).resolve().relative_to(R.resolve()).as_posix()
                         for s in raw["opened"]], f"the seal was not opened — vacuous: {raw}"
    assert raw["trees"], f"the runner did not see the listing — vacuous: {raw}"
    return device._read_seals_read(str(out) + ".seals", str(proof))


def a_pathspec_that_cannot_name_a_seal_keeps_the_named_read():
    # Ticket 37706818e1c2, measured at a76f's failure: test_no_outside_proof_imports_build_
    # inspector lists ``*proofs/*.py`` and opens eight seals by name; the whole repo was taken
    # as listed, so its seals_read was [] and it resealed before the proofs it reads.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        got = _lister_seals(root, "pyspec", ["--", "*proofs/*.py"])
        assert got == [REAL_SEAL], f"a '*proofs/*.py' listing erased a seal opened by name: {got}"
        got = _lister_seals(root, "jsonspec", ["--", "*.json"])
        assert got == [], f"a pathspec that does name the seal should still drop it: {got}"
        got = _lister_seals(root, "magic", ["--", ":(glob)**/*.py"])
        assert got == [], f"pathspec magic should fall back to the unfiltered drop: {got}"


def an_unfiltered_listing_still_drops_the_named_read():
    from cairn.devices.tester import device
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        got = _lister_seals(root, "bare", [])
        assert got == [], f"an unfiltered ls-files (n=10) must keep dropping: {got}"
        # a seals file written before this build: trees as plain strings, read as unfiltered
        old = root / "old.json.seals"
        old.write_text(json.dumps({"opened": [str(R / REAL_SEAL)], "listed": [], "trees": [str(R)]}))
        got = device._read_seals_read(str(old), str(root / "proofs" / "test_x.py"))
        assert got == [], f"a plain-string tree from an older run should read as unfiltered: {got}"


TEETH = [a_new_staged_proof_is_sealed,
         a_reader_runs_after_the_seals_it_reads,
         a_cycle_is_refused_naming_both_and_the_rest_keep_order,
         a_pathspec_that_cannot_name_a_seal_keeps_the_named_read,
         an_unfiltered_listing_still_drops_the_named_read]

if __name__ == "__main__":
    for fn in TEETH:
        _tooth(fn.__name__, fn)
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
