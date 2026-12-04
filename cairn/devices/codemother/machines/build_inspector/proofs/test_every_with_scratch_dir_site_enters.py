"""Proof for two build_inspector sieves that hold the scratch door's rules per component.

Ticket 0f970c223920. ``cairn/tools/scratch/proofs/test_scratch.py`` enforced two live rules
by reading every ``proofs/test_*.py`` in the repo (1009 files, measured 2026-12-03), so its
seal staled on any edit anywhere. The rules move to two sieves, each reading only the
component it inspects:

  - every_with_scratch_dir_site_enters: each ``with scratch_dir(<constant args>)`` site in a
    component's proofs is entered through the scratch door, in one subprocess, and a site
    the door cannot enter reds naming file and line.
  - no_proof_reaches_temp_bare: a component's proofs reach the system temp directory only
    through the door, read by the scratch tool's public ``bare_temp_reach``.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree (the ticket's
constraint: this proof must not become a whole-tree reader itself). The temp-directory words
this file plants are spelled apart, so its own component's scan does not read them as reaches.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_every_with_scratch_dir_site_enters.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"0f970c223920": {"1": "test_a_site_the_door_cannot_enter_reds_naming_file_and_line",
                           "2": "test_sites_that_all_enter_and_a_component_without_any_read_green",
                           "3": "test_a_nested_or_sibling_components_site_is_not_this_ones",
                           "4": "test_a_bare_temp_reach_reds_and_a_data_string_does_not"}}

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

ENTERS = "every_with_scratch_dir_site_enters"
BARE = "no_proof_reaches_temp_bare"

# Spelled apart so this file's own lines are not a bare reach (see the module docstring).
_MK = "tempfile.mk" + "dtemp"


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
    (d / "proofs" / "test_x.py").write_text("assert True\n")
    return d


def _found(root: Path, component: str, sieve: str) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert sieve in r["sieves_run"], f"{sieve} did not run against {component}: {r['sieves_run']}"
    return [f for f in r["findings"] if f["method"] == sieve]


def _tree() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir("every-with-site-proof-") / "cairn"


def test_both_sieves_are_registered_with_seeds():
    from cairn.devices.codemother.machines.build_inspector import inspector
    for name in (ENTERS, BARE):
        assert name in inspector.SIEVES, f"{name} is not in SIEVES, so it judges nothing"
        seed = inspector.sieve_seeds().get(name)
        assert seed and seed.get("name") == name, f"{name} has no readable seed: {seed}"


def test_a_site_the_door_cannot_enter_reds_naming_file_and_line():
    root = _tree()
    bad = _component(root, "tools/bad")
    (bad / "proofs" / "test_with.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "\n"
        "def test_it():\n"
        "    with scratch_dir('ok-') as d:\n"
        "        pass\n"
        "    with scratch_dir('a-', 'b-') as d:\n"
        "        pass\n")
    f = _found(root, "bad", ENTERS)
    assert len(f) == 1, f"one unenterable site, caught once: {f}"
    assert "tools/bad/proofs/test_with.py:6" in f[0]["about"], f[0]
    assert f[0]["values"]["call"] == "scratch_dir('a-', 'b-')", f[0]["values"]


def test_sites_that_all_enter_and_a_component_without_any_read_green():
    root = _tree()
    good = _component(root, "tools/good")
    (good / "proofs" / "test_with.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "\n"
        "def test_it():\n"
        "    with scratch_dir('one-') as d:\n"
        "        pass\n"
        "    with scratch_dir('two-') as e:\n"
        "        pass\n")
    _component(root, "tools/none")
    assert _found(root, "good", ENTERS) == []
    assert _found(root, "none", ENTERS) == []
    # Non-vacuity: the same tree reds once one site stops entering.
    (good / "proofs" / "test_with.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "with scratch_dir('one-', 'x') as d:\n"
        "    pass\n")
    assert len(_found(root, "good", ENTERS)) == 1


def test_a_nested_or_sibling_components_site_is_not_this_ones():
    root = _tree()
    holder = _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")
    _component(root, "tools/sibling")
    (nested / "proofs" / "test_with.py").write_text(
        "from cairn.tools.scratch.scratch import scratch_dir\n"
        "with scratch_dir('a-', 'b-') as d:\n"
        "    pass\n")
    (root / "tools" / "sibling" / "proofs" / "test_bare.py").write_text(
        f"import tempfile\nD = {_MK}()\n")
    (nested / "proofs" / "test_bare.py").write_text(f"import tempfile\nD = {_MK}()\n")
    assert _found(root, "holder", ENTERS) == [], "the holder wore its machine's site"
    assert len(_found(root, "nested", ENTERS)) == 1, "the machine's own site went uncounted"
    assert _found(root, "holder", BARE) == [], "the holder wore its machine's reach"
    assert len(_found(root, "nested", BARE)) == 1
    assert _found(root, "sibling", ENTERS) == []
    for comp in ("holder", "nested"):
        assert not [f for f in _found(root, comp, BARE) if "sibling" in f["about"]]


def test_a_bare_temp_reach_reds_and_a_data_string_does_not():
    root = _tree()
    bare = _component(root, "tools/bare")
    (bare / "proofs" / "test_bare.py").write_text(
        "import tempfile\n"
        f"CMD = 'probe = {_MK}()'\n"          # a string nothing runs: data
        "\n"
        f"D = {_MK}()\n")                     # a run reach
    f = _found(root, "bare", BARE)
    assert len(f) == 1, f"one run reach, the data string not counted: {f}"
    assert "tools/bare/proofs/test_bare.py:4" in f[0]["about"], f[0]
    gettemp = _component(root, "tools/gettemp")
    (gettemp / "proofs" / "test_g.py").write_text("import tempfile\nT = tempfile.gettemp" + "dir()\n")
    assert len(_found(root, "gettemp", BARE)) == 1, "gettempdir is a reach too"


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
