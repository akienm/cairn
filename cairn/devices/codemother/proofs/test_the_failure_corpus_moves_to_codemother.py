"""Proof for ticket b47708649ef3 — build_inspector's failure corpus becomes codemother's.

Measured 2026-12-16: build_inspector/nexus.py's three tree calls named owner 'build_inspector', so
the failure corpus sat in build_inspector_failures_nodes (6 rows), the one leaf under codemother's
device that 2b3d842bc118's migration (from 'chart') never reached. The generalized migration moves
it into codemother_failures_nodes, owned by codemother.

1. test_the_migration_moves_a_build_inspector_corpus: over a scratch build_inspector-owned leaf of
   3 rows, migrate([n], from_owner='build_inspector') leaves codemother_<n>_nodes owned by
   codemother with the same node-id set and drops the source; a second run changes nothing; a
   destination whose leaf_id already names a different node drops nothing and reports not ok, the
   source standing with its row; migrate and _move_one default from_owner to 'chart';
2. test_the_live_corpus_is_codemothers: live, read-only — build_inspector_failures_nodes does not
   exist, and codemother_failures_nodes is owned by codemother and holds at least the 6 rows the
   inspector's table held (green only after the one live migration; the backup taken first is
   named in the ticket's constraints).

Subjects are bound at tooth time. The teeth are named tooth_n, never test_*, so a pytest
collector finds nothing to pass vacuously; the PROVES names are the printed verdict lines.

Run bare:  PYTHONPATH=. python3 cairn/devices/codemother/proofs/test_the_failure_corpus_moves_to_codemother.py
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "b47708649ef3": {
        "2": "test_the_migration_moves_a_build_inspector_corpus",
        "3": "test_the_live_corpus_is_codemothers",
    },
}

FAILURES: list[str] = []
_LIVE_FLOOR = 6


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:900]}")
    if not ok:
        FAILURES.append(name)


def _prov() -> dict:
    from cairn.tools.scratch.scratch import scratch_dir
    p = scratch_dir("testing-b47708649ef3-") / "berth.json"
    p.write_text("{}", encoding="utf-8")
    return {"source": str(p), "ground": "fixture"}


def _node_ids(table: str) -> set[str]:
    from cairn.devices.db_domain.tools.client import store
    return {r["node_id"] for r in store.read(table)}


def tooth_2() -> None:
    name = PROVES["b47708649ef3"]["2"]
    from cairn.tools.tree.tree import scratch_nexus, nexus_table, deposit_learning
    from cairn.devices.db_domain.tools.client import store
    minted: list[str] = []
    try:
        from cairn.devices.codemother import migrate_learning_to_own_tables as mig
        prov, notes = _prov(), []
        with scratch_nexus("testing_b477_move", owner="build_inspector") as n:
            src, dst = nexus_table(n, owner="build_inspector"), nexus_table(n, owner="codemother")
            minted.append(dst)
            for i in range(3):
                deposit_learning(n, f"a moved failure {i} [{n}]", [1.0, float(i + 1), 0.0],
                                 prov, owner="build_inspector")
            want = _node_ids(src)
            first = mig.migrate([n], from_owner="build_inspector")
            moved = (first["ok"] and store.owner_of(dst) == "codemother"
                     and _node_ids(dst) == want and len(want) == 3
                     and store.owner_of(src) is None)
            notes.append(f"first={first}")
            snap = sorted(r["leaf_id"] for r in store.read(dst))
            second = mig.migrate([n], from_owner="build_inspector")
            idem = second["ok"] and sorted(r["leaf_id"] for r in store.read(dst)) == snap
            notes.append(f"second={second}")
        with scratch_nexus("testing_b477_clash", owner="build_inspector") as m:
            src, dst = nexus_table(m, owner="build_inspector"), nexus_table(m, owner="codemother")
            minted.append(dst)
            deposit_learning(m, f"a clashing failure [{m}]", [1.0, 0.0, 0.0], prov,
                             owner="build_inspector")
            row = store.read(src)[0]
            other = deposit_learning(m, f"a different node [{m}]", [0.0, 1.0, 0.0], prov,
                                     owner="codemother")["node_id"]
            store.write(dst, "codemother", dict(row, node_id=other))
            third = mig.migrate([m], from_owner="build_inspector")
            refused = (not third["ok"] and store.owner_of(src) == "build_inspector"
                       and len(store.read(src)) == 1)
            notes.append(f"clash={third}")
        defaults = (inspect.signature(mig.migrate).parameters["from_owner"].default == "chart"
                    and inspect.signature(mig._move_one).parameters["from_owner"].default == "chart")
        check(name, moved and idem and refused and defaults,
              f"moved={moved} idempotent={idem} refused={refused} defaults={defaults}; "
              + " | ".join(notes))
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")
    finally:
        for t in minted:
            if store.owner_of(t) == "codemother":
                store.drop_table(t, "codemother")


def tooth_3() -> None:
    name = PROVES["b47708649ef3"]["3"]
    try:
        from cairn.devices.db_domain.tools.client import store
        old, new = "build_inspector_failures_nodes", "codemother_failures_nodes"
        old_owner, new_owner = store.owner_of(old), store.owner_of(new)
        rows = len(store.read(new)) if new_owner else 0
        check(name, old_owner is None and new_owner == "codemother" and rows >= _LIVE_FLOOR,
              f"{old} owner={old_owner!r}; {new} owner={new_owner!r} rows={rows}/{_LIVE_FLOOR}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    tooth_2()
    tooth_3()
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
