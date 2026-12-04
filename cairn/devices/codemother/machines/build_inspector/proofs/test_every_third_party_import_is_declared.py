"""Proof for the build_inspector sieve that holds one component's third-party imports to what
pyproject.toml declares.

Ticket 03a17226540c. ``cairn/devices/recovery/proofs/test_bootstrap.py`` held this rule (its tooth
``test_every_third_party_import_is_declared``) by reading every .py in the repo, 1387 files
measured 2026-12-03, so its seal staled on any edit anywhere. The rule moves to
``every_third_party_import_is_declared``, which reads only the component it inspects: a top-level
imported name that is not cairn, not the standard library, not declared in the repo's pyproject
(core or any optional group) and not a module of this repo reds, naming file, line and module.

Hermetic: every tooth reads a fixture tree under scratch, with its own pyproject.toml beside it,
never the live tree.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_every_third_party_import_is_declared.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"03a17226540c": {"1": "test_an_undeclared_import_reds_naming_file_line_and_module",
                           "2": "test_the_same_import_declared_reads_green",
                           "3": "test_a_nested_or_sibling_components_import_is_not_this_ones"}}

PROOF_TIMEOUT_S = 300

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

SIEVE = "every_third_party_import_is_declared"

_PYPROJECT = '[project]\nname = "fixture"\ndependencies = ["psycopg2-binary>=2.9"]\n'
_DECLARED = ('[project]\nname = "fixture"\ndependencies = ["psycopg2-binary>=2.9"]\n'
             '[project.optional-dependencies]\nweb = ["zz-undeclared-pkg"]\n')
_OFFENDER = "import json\n\nimport psycopg2\nfrom zz_undeclared_pkg.sub import thing\n"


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
    (d / "proofs" / "test_x.py").write_text("import code\nassert True\n")
    return d


def _found(root: Path, component: str) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert SIEVE in r["sieves_run"], f"{SIEVE} did not run against {component}: {r['sieves_run']}"
    return [f for f in r["findings"] if f["method"] == SIEVE]


def _tree(pyproject: str | None = _PYPROJECT) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    import subprocess
    top = scratch_dir("third-party-proof-")
    # A real repo: an initialised .git with a HEAD, beside a cairn/ package. A bare .git dir is
    # not enough: sieves that read the repo (no_iou_stands' git grep, repo_truth's HEAD) refuse
    # a .git git cannot open or a repo with no commit (measured 2026-12-04, the worktree run).
    for args in (["init", "-q"], ["config", "user.email", "test@test"],
                 ["config", "user.name", "test"], ["commit", "-q", "--allow-empty", "-m", "fixture"]):
        subprocess.run(["git", "-C", str(top), *args], check=True, capture_output=True)
    (top / "cairn").mkdir()
    if pyproject is not None:
        (top / "pyproject.toml").write_text(pyproject)
    return top / "cairn"


def test_the_sieve_is_registered_with_a_seed():
    from cairn.devices.codemother.machines.build_inspector import inspector
    assert SIEVE in inspector.SIEVES, f"{SIEVE} is not in SIEVES, so it judges nothing"
    seed = inspector.sieve_seeds().get(SIEVE)
    assert seed and seed.get("name") == SIEVE, f"{SIEVE} has no readable seed: {seed}"
    dial = (seed.get("dials") or {}).get("pkg_to_import")
    assert isinstance(dial, dict) and dial.get("psycopg2-binary") == "psycopg2", (
        f"the seed carries no pkg_to_import dial naming psycopg2: {seed}")


def test_an_undeclared_import_reds_naming_file_line_and_module():
    root = _tree()
    bad = _component(root, "tools/bad")
    (bad / "uses.py").write_text(_OFFENDER)
    (bad / "proofs" / "test_uses.py").write_text("def t():\n    import zz_other_pkg\n")
    found = _found(root, "bad")
    abouts = sorted(f["about"] for f in found)
    assert len(found) == 2, f"two offending files, one finding each: {abouts}"
    assert any("tools/bad/uses.py:4" in a and "zz_undeclared_pkg" in a for a in abouts), abouts
    assert any("tools/bad/proofs/test_uses.py:2" in a and "zz_other_pkg" in a for a in abouts), abouts
    assert not any("psycopg2" in a or "json" in a for a in abouts), (
        f"a declared (dialled) or stdlib import was counted: {abouts}")
    # In a real repo, a pyproject that is unparseable or absent is the finding itself (Law 7),
    # never a green: a live repo that lost its pyproject must not go silent.
    (root.parent / "pyproject.toml").write_text("[project\nname = \n")
    found = _found(root, "bad")
    assert [f["about"] for f in found] == ["pyproject readable"], (
        f"an unparseable pyproject should be the one finding: {found}")
    (root.parent / "pyproject.toml").unlink()
    found = _found(root, "bad")
    assert [f["about"] for f in found] == ["pyproject readable"], (
        f"a real repo with no pyproject should be the one finding: {found}")


def test_the_same_import_declared_reads_green():
    root = _tree(_DECLARED)
    good = _component(root, "tools/good")
    (good / "uses.py").write_text(_OFFENDER)
    (good / "local_mod.py").write_text("X = 1\n")
    (good / "more.py").write_text("import local_mod\nimport code\n")
    _component(root, "tools/none")
    assert _found(root, "good") == []
    assert _found(root, "none") == []
    # Non-vacuity: the same component reds once it imports a name the fixture does not declare.
    (good / "late.py").write_text("import zz_late_pkg\n")
    assert len(_found(root, "good")) == 1
    # A fixture tree (no .git beside a cairn/ package above it) is not a repo and has no
    # declaration surface, so nothing reds: every other build_inspector proof builds such a
    # tree and expects its healthy component CLEAN.
    from cairn.tools.scratch.scratch import scratch_dir
    bare = scratch_dir("third-party-bare-") / "cairn"
    plain = _component(bare, "tools/plain")
    (plain / "uses.py").write_text("import zz_unjudged_pkg\n")
    assert _found(bare, "plain") == [], "a fixture tree with no repo above it redded"


def test_a_repo_file_named_like_an_installed_package_does_not_mask_it():
    """A module elsewhere in the repo makes a bare name local, unless the name also resolves to an
    installed package: then the repo file is a collision, and the undeclared import still reds.
    psycopg2 is the floor's own dependency (test_bootstrap proves it is installed in the venv)."""
    root = _tree('[project]\nname = "fixture"\ndependencies = []\n')
    user = _component(root, "tools/user")
    other = _component(root, "tools/other")
    (other / "psycopg2.py").write_text("X = 1\n")
    (other / "zz_reached.py").write_text("X = 1\n")
    (user / "proofs" / "test_reach.py").write_text("import zz_reached\n")
    assert _found(root, "user") == [], "a repo-only module reached through sys.path redded"
    (user / "db.py").write_text("import psycopg2\n")
    abouts = [f["about"] for f in _found(root, "user")]
    assert len(abouts) == 1 and "tools/user/db.py:1" in abouts[0] and "psycopg2" in abouts[0], (
        f"a repo file named psycopg2.py masked the installed, undeclared psycopg2: {abouts}")


def test_the_gate_shape_finds_the_repo_pyproject():
    """The PROVEME gate inspects with root=comp_dir.parent (transitions.inspect_build), so the
    census row's dir is the bare component name and says nothing about where the repo is. The
    sieve still finds the repo's pyproject and judges the import, not its own refusal."""
    root = _tree()
    bad = _component(root, "devices/holder/machines/bad")
    (bad / "uses.py").write_text(_OFFENDER)
    found = _found(bad.parent, "bad")
    abouts = [f["about"] for f in found]
    assert len(found) == 1 and "zz_undeclared_pkg" in abouts[0], (
        f"under the gate's root the sieve should name the undeclared import, not refuse: {found}")


def test_a_nested_or_sibling_components_import_is_not_this_ones():
    root = _tree()
    _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")
    sibling = _component(root, "tools/sibling")
    (nested / "uses.py").write_text(_OFFENDER)
    (sibling / "uses.py").write_text("import zz_sibling_pkg\n")
    assert _found(root, "holder") == [], "the holder wore its machine's import"
    assert len(_found(root, "nested")) == 1, "the machine's own import went uncounted"
    assert len(_found(root, "sibling")) == 1
    assert not [f for f in _found(root, "nested") if "sibling" in f["about"]]


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  ok    {name}")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"  FAIL  {name}\n        {type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
