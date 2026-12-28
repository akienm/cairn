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

BASE'S OWN RECORDS, AND THE WRITERS (ticket 077f8de19262). The walk above still named
``**/history.json``, so every crossing in the repo staled this seal: measured 2026-12-17,
e4b145028ce4's PROVED was refused on it with nothing but 68327f31404b's crossing records
changed. Outline 9.4.2.3.3: a seal holds while the CODE it measured is unchanged, and a
crossing record is data the door writes. The invariant is made at the writers (``render``
stamps a phase only on a summons; ``set_phase`` refuses a rest cursor and a word outside
``_WRITABLE_PHASES``), so it is proved there, over base's own records (599 strings), and
over a planted corpus that shows the checker refuses what it guards against.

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
    "077f8de19262": {
        "1": "test_it_scans_no_other_components_history",
        "2": "test_every_string_the_writers_emit_conforms",
        "3": "test_the_checker_refuses_a_corrupt_planted_corpus",
        "4": "test_the_standing_corpus_parses_and_any_phase_sits_on_a_summons",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/tools/base/history.json", "cairn/tools/base/proofs/test_transitions.py"]

# The one live corpus this proof reads: base's own records (ticket 077f8de19262).
_BASE_HISTORY = _REPO_ROOT / "cairn" / "tools" / "base" / "history.json"

# Planted workflows, one per path shape base's own records carry (read 2026-12-17: the
# shapes below cover 527 of its 599 strings, plus an object-carrying watch and a v1 learn step).
_PLANTED = (
    "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED",
    "code-seam@v2: THINKME -> [TICKETME] -> FIXME -> BUILDME -> PROVEME -> PROVED",
    "bug@v1: [THINKME] -> TICKETME -> BUILDME -> PROVEME -> PROVED",
    "code-seam@v1: THINKME -> TICKETME -> BUILDME -> [PROVEME:waiting] -> LEARNME -> PROVED",
    "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [WATCHME(a-pickup-is-witnessed)] -> PROVED",
)


def _fault(w: str) -> str | None:
    """Why ``w`` breaks the corpus invariant, or None. The one checker every tooth calls."""
    from cairn.tools.base import transitions
    try:
        wf = transitions.parse_workflow(w)
    except Exception as exc:  # noqa: BLE001 — an unparseable string is the fault, named
        return f"does not parse ({type(exc).__name__}: {exc})"
    if wf.phase not in (None,) + transitions._PHASES:
        return f"a phase outside the vocabulary: {wf.phase!r}"
    if wf.phase is not None and not transitions.is_summons(wf.here):
        return f"a phase on a rest/terminal cursor: {wf.here!r}:{wf.phase}"
    return None


def _walk(hist: Path) -> tuple[int, list[str]]:
    """(strings seen, faults) over one history.json."""
    records = json.loads(hist.read_text(encoding="utf-8"))
    seen, faults = 0, []
    for rec in records if isinstance(records, list) else []:
        w = rec.get("workflow") if isinstance(rec, dict) else None
        if not w:
            continue
        seen += 1
        why = _fault(w)
        if why:
            faults.append(f"{hist}: {w} — {why}")
    return seen, faults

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
    claiming a pickup phase is the corruption this row actually guards against.

    Since 077f8de19262 it walks base's own records only; the rest of the corpus is written
    by the same doors, proved below at the writers."""
    seen, faults = _walk(_BASE_HISTORY)
    assert not faults, f"{len(faults)} journaled strings break the invariant: {faults[:5]}"
    assert seen >= 100, f"the corpus walk found only {seen} strings — a vacuous green"


def test_it_scans_no_other_components_history():
    """SCANS, read by AST and expanded by the validation store's own matcher, names base's
    history.json and no other, so a crossing elsewhere cannot move this seal's fingerprint;
    and no repo-wide walk is left in this module."""
    from cairn.tools.validation_store.validation_store import scan_matches
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    scans = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "SCANS" for t in n.targets))
    matches, refused = scan_matches(scans)
    hist = [m for m in matches if m.endswith("history.json")]
    assert hist == ["cairn/tools/base/history.json"], \
        f"SCANS reaches history beyond base's own: {hist[:5]} ({len(hist)} files)"
    assert not refused, f"a SCANS glob is refused: {refused}"
    walks = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("rglob", "glob")]
    assert not walks, f"a directory walk is still in this proof at line {walks[0].lineno}"


def test_every_string_the_writers_emit_conforms():
    """Every string the two writers can put in a record conforms: ``render`` to every state on
    each planted path (and to a disposition past it), and ``_render_at`` at every summons with
    every writable phase, and bare. And every phase ``set_phase`` may write is one the reader takes."""
    from cairn.tools.base import transitions
    emitted, faults, summonses, rests = 0, [], 0, 0
    for w in _PLANTED:
        wf = transitions.parse_workflow(w)
        for target in list(wf.path) + ["DROPPED"]:
            out = transitions.render(wf, target)
            emitted += 1
            why = _fault(out)
            if why:
                faults.append(f"render({w!r}, {target}) -> {out} — {why}")
        for i, state in enumerate(wf.path):
            if not transitions.is_summons(state):
                rests += 1
                continue
            summonses += 1
            for phase in transitions._WRITABLE_PHASES + (None,):
                out = transitions._render_at(wf, i, phase)
                emitted += 1
                why = _fault(out)
                if why:
                    faults.append(f"_render_at({w!r}, {i}, {phase}) -> {out} — {why}")
    assert not faults, f"a writer emits a string that breaks the invariant: {faults[:5]}"
    assert summonses and rests and emitted >= 50, \
        f"vacuous: {emitted} strings over {summonses} summonses and {rests} rests"
    assert set(transitions._WRITABLE_PHASES) <= set(transitions._PHASES), \
        "set_phase may write a phase the reader refuses"


def test_the_checker_refuses_a_corrupt_planted_corpus():
    """The walk the live tooth runs, over a scratch history.json: valid strings pass, and a
    phase on a rest cursor, a phase outside the vocabulary and an unparseable string are each
    named. Without this the live walk could look at nothing and read green."""
    from cairn.tools.scratch.scratch import scratch_dir
    good = [{"workflow": w} for w in _PLANTED] + [{"note": "a record with no workflow"}]
    bad = [
        {"workflow": "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED:waiting]"},
        {"workflow": "code-seam@v2: THINKME -> [TICKETME:pondering] -> BUILDME -> PROVEME -> PROVED"},
        {"workflow": "not a workflow at all"},
    ]
    hist = Path(scratch_dir("standing-corpus-planted")) / "history.json"
    hist.write_text(json.dumps(good + bad, indent=2) + "\n", encoding="utf-8")
    seen, faults = _walk(hist)
    assert seen == len(_PLANTED) + len(bad), f"saw {seen} strings"
    assert len(faults) == len(bad), f"want {len(bad)} faults, got {faults}"
    for rec in bad:
        assert any(rec["workflow"] in f for f in faults), f"not refused: {rec['workflow']}"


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
