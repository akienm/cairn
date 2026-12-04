"""Proof for the build_inspector sieve that holds one component's proofs off hand drops and hand
nonces.

Ticket d927ecb6f3c4. ``cairn/devices/db_domain/proofs/test_scratch_cannot_outlive_its_process.py``
held this rule (its tooth 4, ticket 201a37bf1613) by reading every ``proofs/*.py`` under
``cairn/``, 945 files measured 2026-12-04, so its seal staled on any edit anywhere. The rule moves
to ``no_proof_drops_a_table_by_hand``, which reads only the component it inspects and asks the
AST for the leak's two shapes: an ``.execute``/``.executemany`` whose first argument holds a
string saying DROP TABLE, and an assignment to ``_NONCE``. A string that only mentions them is
data. A proof that does not parse is itself a finding.

Hermetic: every tooth reads a fixture tree under scratch, never the live tree. The shapes this
file plants are string data, so its own component's scan does not read them as leaks.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_no_proof_drops_a_table_by_hand.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROVES = {"d927ecb6f3c4": {"1": "test_a_hand_drop_or_a_hand_nonce_reds_naming_file_and_line",
                           "2": "test_a_clean_proof_and_a_component_without_any_read_green",
                           "3": "test_a_nested_or_sibling_components_leak_is_not_this_ones"}}

PROOF_TIMEOUT_S = 300

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

SIEVE = "no_proof_drops_a_table_by_hand"

_DROP = "import store\n\ndef test_it(cur):\n    cur.execute('DROP TABLE IF EXISTS \"t\"')\n"
_HAND_NONCE = "import os\n\n_NONCE = os.getpid()\n"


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
    return scratch_dir("hand-drop-proof-") / "cairn"


def test_the_sieve_is_registered_with_a_seed():
    from cairn.devices.codemother.machines.build_inspector import inspector
    assert SIEVE in inspector.SIEVES, f"{SIEVE} is not in SIEVES, so it judges nothing"
    seed = inspector.sieve_seeds().get(SIEVE)
    assert seed and seed.get("name") == SIEVE, f"{SIEVE} has no readable seed: {seed}"


def test_a_hand_drop_or_a_hand_nonce_reds_naming_file_and_line():
    root = _tree()
    bad = _component(root, "tools/bad")
    (bad / "proofs" / "test_drop.py").write_text(_DROP)
    (bad / "proofs" / "test_nonce.py").write_text(_HAND_NONCE)
    (bad / "proofs" / "test_many.py").write_text(
        "def test_it(cur):\n    cur.executemany(f'drop table {x}', [])\n")
    (bad / "proofs" / "test_broken.py").write_text("def test_it(:\n    pass\n")
    abouts = sorted(f["about"] for f in _found(root, "bad"))
    assert len(abouts) == 4, f"four planted leaks, each caught once: {abouts}"
    for want in ("tools/bad/proofs/test_drop.py:4", "tools/bad/proofs/test_nonce.py:3",
                 "tools/bad/proofs/test_many.py:2", "tools/bad/proofs/test_broken.py:1"):
        assert any(want in a for a in abouts), f"{want} not named: {abouts}"
    assert any("unparseable" in a for a in abouts), abouts


def test_a_clean_proof_and_a_component_without_any_read_green():
    root = _tree()
    good = _component(root, "tools/good")
    (good / "proofs" / "test_mentions.py").write_text(
        '"""A docstring saying DROP TABLE and _NONCE = 1 is prose."""\n'
        "PAYLOAD = \"x'; DROP TABLE users; --\"\n"
        "def test_it(cur, store):\n"
        "    cur.execute('SELECT 1')\n"
        "    store.drop_scratch('t')\n"
        "    nonce = 5\n")
    _component(root, "tools/none")
    assert _found(root, "good") == []
    assert _found(root, "none") == []
    # Non-vacuity: the same component reds once a run drop is added.
    (good / "proofs" / "test_drop.py").write_text(_DROP)
    assert len(_found(root, "good")) == 1


def test_a_nested_or_sibling_components_leak_is_not_this_ones():
    root = _tree()
    _component(root, "devices/holder")
    nested = _component(root, "devices/holder/machines/nested")
    sibling = _component(root, "tools/sibling")
    (nested / "proofs" / "test_drop.py").write_text(_DROP)
    (sibling / "proofs" / "test_nonce.py").write_text(_HAND_NONCE)
    assert _found(root, "holder") == [], "the holder wore its machine's leak"
    assert len(_found(root, "nested")) == 1, "the machine's own leak went uncounted"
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
