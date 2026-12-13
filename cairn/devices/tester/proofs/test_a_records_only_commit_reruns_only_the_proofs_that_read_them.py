"""Proof for ticket 98f63bf6667f — a commit that stages only records reruns only the proofs that read them.

WHAT IS BEING PROVED. A crossing commit (cairn/machines/ticket/ticket.py commit_crossing_records)
stages a component's history.json and state.json and nothing else. ``proofs_touching`` made that
commit rerun every proof the component owns: measured 2026-12-08 on akienlivingroom, a tools/base
crossing reached 131 proofs (75 with stale seals, which would run) and a bin crossing 48. Only 2 of
1075 sealed closures name any record file. A staged record (history.json, state.json, the journal)
now contributes only the owner's proofs whose latest sealed closure names it; any other staged file
keeps the owner rule (Akien, 2026-10-05).

READ-ONLY OVER THE LIVE CENSUS: each tooth asks ``proofs_touching`` a question and compares lists.
No proof runs, no seal is written, nothing is staged.
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import reseal as door  # noqa: E402

PROVES = {
    "98f63bf6667f": {
        "1": "test_a_records_only_crossing_reruns_only_the_closure_readers",
        "2": "test_a_code_file_still_reruns_every_proof_its_owner_holds",
    },
    "67518070dd8f": {
        "1": "test_a_records_only_crossing_reruns_only_the_closure_readers",
    },
}

FAILURES: list[str] = []
ROWS = door.census(_REPO_ROOT)
BASE = (_REPO_ROOT / "cairn" / "tools" / "base").resolve()


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}", flush=True)
    if detail:
        print(f"        {detail[:900]}", flush=True)
    if not ok:
        FAILURES.append(name)


def _names(paths) -> list[str]:
    return sorted(Path(p).name for p in paths)


def test_a_records_only_crossing_reruns_only_the_closure_readers() -> None:
    name = PROVES["98f63bf6667f"]["1"]
    base = door.proofs_touching(["cairn/tools/base/history.json", "cairn/tools/base/state.json"],
                                root=_REPO_ROOT, rows=ROWS)
    bin_ = door.proofs_touching(["bin/history.json", "bin/state.json"], root=_REPO_ROOT, rows=ROWS)
    journal = door.proofs_touching([".artifact-journal.jsonl"], root=_REPO_ROOT, rows=ROWS)
    # The one reader of tools/base's records is the live-corpus walk. a6b1a4ef61c9 (2026-12-12) moved it
    # out of test_transitions.py into its own proof, so that proof is the one closure that names them.
    ok = _names(base) == ["test_the_standing_corpus_parses.py"] and bin_ == [] and journal == []
    check(name, ok, f"tools/base records -> {len(base)} {_names(base)[:5]}; bin records -> {len(bin_)}; "
                    f"journal -> {len(journal)}")


def test_a_code_file_still_reruns_every_proof_its_owner_holds() -> None:
    name = PROVES["98f63bf6667f"]["2"]
    owned = [r["proof"] for r in ROWS if Path(r["component"]).resolve() == BASE]
    got = door.proofs_touching(["cairn/tools/base/transitions.py"], root=_REPO_ROOT, rows=ROWS)
    mixed = door.proofs_touching(["cairn/tools/base/history.json", "cairn/tools/base/transitions.py"],
                                 root=_REPO_ROOT, rows=ROWS)
    ok = (len(owned) > 1 and sorted(map(str, got)) == sorted(map(str, owned))
          and sorted(map(str, mixed)) == sorted(map(str, owned)))
    check(name, ok, f"owned={len(owned)} code={len(got)} code+record={len(mixed)}")


def main() -> int:
    teeth = (test_a_records_only_crossing_reruns_only_the_closure_readers,
             test_a_code_file_still_reruns_every_proof_its_owner_holds)
    for t in teeth:
        try:
            t()
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            check(t.__name__, False, f"{type(exc).__name__}: {exc}")
    print(f"{len(teeth) - len(FAILURES)} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
