"""Proof for the build_inspector sieve that holds one component's production sources off a
hand-spelled home commons path.

Ticket ef43e8dd0657. ``cairn/devices/recovery/machines/installer/proofs/test_the_commons_root_has_one_resolver.py``
held this rule (its tooth ``no_production_source_spells_the_home_commons``, ticket c7dc2ccdd9ad)
by reading every .py under ``cairn/``, 1383 files measured 2026-12-03, so its seal staled on any
edit anywhere. The rule moves to ``no_source_spells_the_home_commons``, which reads only the
component it inspects: a line of a non-proof, non-probe .py that is not a comment, carries a
quote, and matches the seed's ``home_form`` dial.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree. This file is a
proof, so its own component's scan skips the spellings it plants.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_no_source_spells_the_home_commons.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"ef43e8dd0657": {"1": "test_a_home_commons_literal_reds_naming_file_and_line",
                           "2": "test_a_comment_a_proof_or_a_probe_reads_green",
                           "3": "test_a_nested_or_sibling_components_spelling_is_not_this_ones"}}

PROOF_TIMEOUT_S = 300

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

SIEVE = "no_source_spells_the_home_commons"

_SLASHED = 'from pathlib import Path\n\nROOT = Path.home() / "dev/src/CairnCommons"\n'
_JOINED = 'from pathlib import Path\n\nROOT = Path.home() / "dev" / "src" / "CairnCommons"\n'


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


def _found(root: Path, component: str) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect
    r = inspect(root=root, component=component)
    assert SIEVE in r["sieves_run"], f"{SIEVE} did not run against {component}: {r['sieves_run']}"
    return [f for f in r["findings"] if f["method"] == SIEVE]


def _tree() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir("home-commons-proof-") / "cairn"


def test_the_sieve_is_registered_with_a_seed():
    from cairn.devices.codemother.machines.build_inspector import inspector
    assert SIEVE in inspector.SIEVES, f"{SIEVE} is not in SIEVES, so it judges nothing"
    seed = inspector.sieve_seeds().get(SIEVE)
    assert seed and seed.get("name") == SIEVE, f"{SIEVE} has no readable seed: {seed}"
    assert (seed.get("dials") or {}).get("home_form"), f"the seed carries no home_form dial: {seed}"


def test_a_home_commons_literal_reds_naming_file_and_line():
    root = _tree()
    bad = _component(root, "tools/bad")
    (bad / "slashed.py").write_text(_SLASHED)
    (bad / "joined.py").write_text(_JOINED)
    (bad / "sub").mkdir()
    (bad / "sub" / "deep.py").write_text("X = 1\nY = 'see ~/dev/src/CairnCommons/tickets'\n")
    abouts = sorted(f["about"] for f in _found(root, "bad"))
    assert len(abouts) == 3, f"three planted spellings, each caught once: {abouts}"
    for want in ("tools/bad/slashed.py:3", "tools/bad/joined.py:3", "tools/bad/sub/deep.py:2"):
        assert any(want in a for a in abouts), f"{want} not named: {abouts}"


def test_a_comment_a_proof_or_a_probe_reads_green():
    root = _tree()
    good = _component(root, "tools/good")
    (good / "prose.py").write_text(
        "# ROOT = Path.home() / \"dev/src/CairnCommons\"\n"
        "def f():\n"
        "    # the old default was \"dev/src/CairnCommons\"\n"
        "    return 1\n"
        "DOC = 1  # no quote on the next line\n"
        "# which has never existed. The commons is at ``~/dev/src/CairnCommons``\n")
    (good / "proofs" / "test_spells.py").write_text(_SLASHED)
    (good / "probes").mkdir()
    (good / "probes" / "probe.py").write_text(_SLASHED)
    (good / "validations").mkdir()
    (good / "validations" / "v.py").write_text(_SLASHED)
    (good / "test_top.py").write_text(_SLASHED)
    _component(root, "tools/none")
    assert _found(root, "good") == []
    assert _found(root, "none") == []
    # Non-vacuity: the same component reds once a production module spells it.
    (good / "slashed.py").write_text(_SLASHED)
    assert len(_found(root, "good")) == 1


def test_a_nested_or_sibling_components_spelling_is_not_this_ones():
    root = _tree()
    _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")
    sibling = _component(root, "tools/sibling")
    (nested / "slashed.py").write_text(_SLASHED)
    (sibling / "joined.py").write_text(_JOINED)
    assert _found(root, "holder") == [], "the holder wore its machine's spelling"
    assert len(_found(root, "nested")) == 1, "the machine's own spelling went uncounted"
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
