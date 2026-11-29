#!/usr/bin/env python3
"""Proof that ownership in db_domain's store is a holder chain, asked at a level (ticket 95b786416584).

Outline 19.4.2: each record names only its immediate holder, a principal tops a chain, and ownership
is asked at a level. 4.3.1.4.1: each delegate stays co-owned by the one above, and an override passes
through the holder's gate. Measured 2026-11-29: cairn_owned held one owner per table and no holder of
any owner, and every gate compared `recorded != owner`.

The chain built here, with every name carrying this run's suffix:  P <- L <- C <- X, X owns table t.

Teeth, one per falsifier clause (PROVES below):
  (1) holder_chain and owner_of at levels 0..4 and 'principal' walk the stored chain;
  (2) the holders above X pass every owner-gated door on t; an outsider is refused naming X;
  (3) a cycle, a hijack, an attach by another, a principal given a holder, an unregistered holder: refused;
  (4) P re-parents C to itself; the bypassed L loses its write;
  (5) an owner with no chain reads exactly as before.

Runs only against the testing database (bin/cairn test sets the run id), never live:

    bin/cairn test cairn/devices/db_domain/tools/client/proofs/test_ownership_is_a_holder_chain.py
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cairn.devices.db_domain.tools.client import store
from cairn.devices.db_domain.tools.client.store import OwnershipError

PROVES = {"95b786416584": {
    "1": "test_ownership_is_asked_at_a_level",
    "2": "test_a_holder_above_writes_and_an_outsider_does_not",
    "3": "test_an_illegal_holding_is_refused_and_changes_nothing",
    "4": "test_a_holder_above_reparents_and_the_bypassed_loses_its_write",
    "5": "test_no_chain_reads_as_before",
}}

_RUN = uuid.uuid4().hex[:8]
P, L, C, X = (f"_hc_{n}_{_RUN}" for n in ("principal", "librarian", "codemother", "chart"))
OUT_P, OUT_U = f"_hc_outsider_{_RUN}", f"_hc_unregistered_{_RUN}"
_COLS = {"k": "text", "v": "integer"}
FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _build_chain() -> None:
    store.register_principal(P)
    store.register_principal(OUT_P)
    store.set_holder(L, P, by=L)
    store.set_holder(C, L, by=C)
    store.set_holder(X, C, by=X)


def _refused(fn) -> str | None:
    """None if fn raised OwnershipError; else what happened instead."""
    try:
        fn()
    except OwnershipError:
        return None
    except Exception as exc:  # noqa: BLE001 — a different error is a lack, named
        return f"raised {type(exc).__name__}: {exc}"
    return "passed"


def test_ownership_is_asked_at_a_level(t: str) -> None:
    got = {
        "chain": store.holder_chain(X),
        0: store.owner_of(t), 1: store.owner_of(t, level=1), 2: store.owner_of(t, level=2),
        3: store.owner_of(t, level=3), 4: store.owner_of(t, level=4),
        "principal": store.owner_of(t, level="principal"),
    }
    want = {"chain": [X, C, L, P], 0: X, 1: C, 2: L, 3: P, 4: None, "principal": P}
    check("test_ownership_is_asked_at_a_level", got == want, f"got {got}")


def test_a_holder_above_writes_and_an_outsider_does_not(t: str) -> None:
    lacks = []
    for who in (C, P):
        try:
            store.write(t, who, {"k": who, "v": 1})
            n = store.update(t, who, {"v": 2}, where="k = %s", params=(who,))
            store.add_owned_index(t, who, f"{t}_{who[-12:]}_ix"[:60], ["k"])
            store.add_owned_constraint(t, who, f"{t}_{who[-12:]}_ck"[:60], "v >= 0")
            d = store.delete(t, who, where="k = %s", params=(who,))
            if (n, d) != (1, 1):
                lacks.append(f"{who}: update/delete counted {(n, d)}, wanted (1, 1)")
        except Exception as exc:  # noqa: BLE001
            lacks.append(f"holder {who} refused: {type(exc).__name__}: {exc}")
    for who in (OUT_P, OUT_U):
        try:
            store.write(t, who, {"k": who, "v": 1})
            lacks.append(f"outsider {who} wrote")
        except OwnershipError as exc:
            if repr(X) not in str(exc):
                lacks.append(f"refusal for {who} does not name the recorded owner: {exc}")
        for label, fn in (("update", lambda w=who: store.update(t, w, {"v": 9}, where="true")),
                          ("delete", lambda w=who: store.delete(t, w)),
                          ("index", lambda w=who: store.add_owned_index(t, w, f"{t}_out_ix", ["k"]))):
            r = _refused(fn)
            if r:
                lacks.append(f"outsider {who} {label}: {r}")
    rows = store.read(t, where="k IN (%s, %s)", params=(OUT_P, OUT_U))
    if rows:
        lacks.append(f"the outsiders' rows landed: {rows}")
    check("test_a_holder_above_writes_and_an_outsider_does_not", not lacks, "; ".join(lacks))


def test_an_illegal_holding_is_refused_and_changes_nothing() -> None:
    before = {n: store.holder_chain(n) for n in (X, C, L, P)}
    stranger = f"_hc_stranger_{_RUN}"
    cases = {
        "a cycle (L under X)": lambda: store.set_holder(L, X, by=P),
        "an outsider re-parents a held name": lambda: store.set_holder(C, OUT_P, by=OUT_P),
        "a name attached by another": lambda: store.set_holder(stranger, P, by=P),
        "a principal given a holder": lambda: store.set_holder(P, OUT_P, by=P),
        "an unregistered holder": lambda: store.set_holder(stranger, OUT_U, by=stranger),
    }
    lacks = [f"{label}: {r}" for label, fn in cases.items() if (r := _refused(fn))]
    after = {n: store.holder_chain(n) for n in (X, C, L, P)}
    if after != before:
        lacks.append(f"a chain moved: {before} -> {after}")
    if store.holder_chain(stranger) != [stranger]:
        lacks.append(f"the stranger was attached: {store.holder_chain(stranger)}")
    check("test_an_illegal_holding_is_refused_and_changes_nothing", not lacks, "; ".join(lacks))


def test_a_holder_above_reparents_and_the_bypassed_loses_its_write(t: str) -> None:
    lacks = []
    try:
        store.set_holder(C, P, by=P)
    except Exception as exc:  # noqa: BLE001
        lacks.append(f"P's re-parent refused: {type(exc).__name__}: {exc}")
    chain = store.holder_chain(X)
    if chain != [X, C, P]:
        lacks.append(f"chain after the re-parent is {chain}")
    r = _refused(lambda: store.write(t, L, {"k": L, "v": 1}))
    if r:
        lacks.append(f"the bypassed L's write: {r}")
    check("test_a_holder_above_reparents_and_the_bypassed_loses_its_write", not lacks, "; ".join(lacks))


def test_no_chain_reads_as_before() -> None:
    lacks = []
    with store.scratch("tester", "hc_plain", _COLS) as t2:
        got = (store.owner_of(t2), store.owner_of(t2, level=1), store.owner_of(t2, level="principal"))
        if got != ("tester", None, None):
            lacks.append(f"owner_of at 0, 1, 'principal' read {got}")
        try:
            store.write(t2, "tester", {"k": "own", "v": 1})
        except Exception as exc:  # noqa: BLE001
            lacks.append(f"the owner was refused: {type(exc).__name__}: {exc}")
        for who in (P, OUT_U):
            r = _refused(lambda w=who: store.write(t2, w, {"k": w, "v": 1}))
            if r:
                lacks.append(f"{who} on an unchained table: {r}")
    check("test_no_chain_reads_as_before", not lacks, "; ".join(lacks))


def _cleanup() -> None:
    conn = store.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('cairn_holders') IS NOT NULL")
            if cur.fetchone()[0]:
                cur.execute("DELETE FROM cairn_holders WHERE name LIKE %s", (f"%{_RUN}",))
    finally:
        conn.close()


def main() -> int:
    if store.database_name() != store.TESTING_DB_NAME:
        print(f"  FAIL  refusing to build a chain in {store.database_name()!r}; run through bin/cairn test")
        return 1
    print(f"ownership is a holder chain (run {_RUN})")
    try:
        try:
            _build_chain()
        except Exception as exc:  # noqa: BLE001 — the build reds every tooth, each by name
            for tooth in PROVES["95b786416584"].values():
                check(tooth, False, f"the chain could not be built: {type(exc).__name__}: {exc}")
            return 1
        with store.scratch(X, "hc", _COLS) as t:
            test_ownership_is_asked_at_a_level(t)
            test_a_holder_above_writes_and_an_outsider_does_not(t)
            test_an_illegal_holding_is_refused_and_changes_nothing()
            test_a_holder_above_reparents_and_the_bypassed_loses_its_write(t)
        test_no_chain_reads_as_before()
    finally:
        _cleanup()
    print(f"{'RED' if FAILURES else 'GREEN'}: {len(FAILURES)} failing")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
