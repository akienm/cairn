"""Proof: every workflow string journaled in class-space still parses, and a phase sits only on a summons.

A LIVE-DATA PROOF, KEPT APART ON PURPOSE (ticket a6b1a4ef61c9). This tooth walked every
history.json in the repo from inside test_transitions.py, whose SCANS therefore named
``**/history.json``: 95 of the 124 files in that proof's sealed closure were other components'
history (measured 2026-12-12), so any crossing anywhere staled a 2500-line proof that the
owner-only reseal (cairn/devices/tester/reseal.py proofs_touching) never reruns. Its claim is
about the live corpus, never the transition logic, so it stays live and moves here, where the
reseal it costs is one tooth. A proof that reads every component's history is still staled by
every land; that class is the trouble
a-land-reds-another-components-proof-and-its-seal-stays-green, not this file's.

    bin/cairn test cairn/tools/base/proofs/test_the_standing_corpus_parses.py
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "a6b1a4ef61c9": {
        "1": "test_the_standing_corpus_parses_and_any_phase_sits_on_a_summons",
        "2": "test_the_transitions_proof_no_longer_scans_the_corpus",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["**/history.json", "cairn/tools/base/proofs/test_transitions.py"]

_TRANSITIONS_PROOF = _REPO_ROOT / "cairn" / "tools" / "base" / "proofs" / "test_transitions.py"
_CORPUS_TOOTH = "test_the_standing_corpus_parses_and_any_phase_sits_on_a_summons"


def test_the_standing_corpus_parses_and_any_phase_sits_on_a_summons():
    """Every workflow string already journaled in class-space still parses. The first
    cut of this row (2026-08-07, same day as the ruling) asserted phase=None corpus-wide
    — true for exactly as long as no post-ruling voyage had journaled, then red the
    moment the first :waiting record landed, which is a pinned-snapshot defect, not a
    catch. The INVARIANT is the grammar's, not the corpus's age: a phase, where present,
    is one of the vocabulary's words (two on 2026-08-07, five since 2026-09-08 — the tooth
    reads the tuple rather than pinning a count, so growing the vocabulary is not a red and
    inventing a word outside it still is), and it sits on a SUMMONS — a rest or terminal cursor
    claiming a pickup phase is the corruption this row actually guards against."""
    from cairn.tools.base import transitions
    seen = 0
    for hist in _REPO_ROOT.rglob("history.json"):
        if ".git" in hist.parts:
            continue
        try:
            records = json.loads(hist.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(records, list):
            continue
        for rec in records:
            w = rec.get("workflow") if isinstance(rec, dict) else None
            if not w:
                continue
            wf = transitions.parse_workflow(w)
            assert wf.phase in (None,) + transitions._PHASES, \
                f"a phase outside the vocabulary: {hist}: {w}"
            if wf.phase is not None:
                assert transitions.is_summons(wf.here), \
                    f"a phase on a rest/terminal cursor: {hist}: {w}"
            seen += 1
    assert seen >= 100, f"the corpus walk found only {seen} strings — a vacuous green"


def test_the_transitions_proof_no_longer_scans_the_corpus():
    """test_transitions.py neither declares a history.json scan nor carries the corpus walk,
    so its sealed closure stops naming other components' history. Read by AST, never by eye:
    the SCANS literal's elements and the module's function names."""
    tree = ast.parse(_TRANSITIONS_PROOF.read_text(encoding="utf-8"))
    scans, funcs = None, set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "SCANS" for t in node.targets):
            scans = ast.literal_eval(node.value)
        elif isinstance(node, ast.FunctionDef):
            funcs.add(node.name)
    assert scans is not None, "test_transitions.py declares no SCANS — the read was not found"
    corpus = [s for s in scans if s.endswith("history.json")]
    assert not corpus, f"test_transitions.py still scans the corpus: SCANS names {corpus}"
    assert _CORPUS_TOOTH not in funcs, \
        f"test_transitions.py still carries {_CORPUS_TOOTH}; it lives in {Path(__file__).name}"


def _main() -> int:
    checks = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = []
    for check in checks:
        try:
            check()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            print(f"  FAIL  {check.__name__}  — raised {type(exc).__name__}: {str(exc)[:300]}",
                  flush=True)
            failed.append(check.__name__)
            continue
        print(f"  PASS  {check.__name__}", flush=True)
    if failed:
        print(f"RED — {len(failed)} of {len(checks)} teeth failed: {failed}")
        return 1
    print("green — the journaled workflow corpus parses, every phase sits on a summons, and "
          "test_transitions.py no longer scans the corpus")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
