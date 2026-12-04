"""Proof for ticket a6b76e4621d9: under a test run, the trees tool reads a tree where its rows are.

Measured 2026-12-03: with CAIRN_TESTER_TEST_ID set, trees.find('Q-cog-001') returned 0 rows
while store.query on the read route returned 1. trees.py opened store.connect() for its reads,
and under a test run that is cairn_testing whoever created the table. Now its reads leave conn
unset and take db_domain's read route: cairn_testing for a table the run created, else live,
read-only. A read also creates nothing, because creating a table stamps it as this run's and
the run would then read its own empty copy. One tooth per outcome:

  1. under a test run, trees.find over a live keyed table this run did not create returns its
     live rows;
  2. a tree this run created reads its own testing rows, not live's: the run that made a
     testing copy of that table and deposited under a live key finds only its own node, and
     another run finds live's.

It borrows a live keyed table that cairn_testing does not hold and only reads it. Nothing is
written live. Tooth 2's testing copy, its node and its registry row are dropped at the end.

    bin/cairn test cairn/devices/librarian/tools/trees/proofs/test_a_test_run_reads_a_tree_where_its_rows_are.py
"""
from __future__ import annotations

import contextlib
import os
import sys
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.db_domain.tools.client import store  # noqa: E402
from cairn.devices.librarian.tools.trees import trees  # noqa: E402

PROVES = {"a6b76e4621d9": {
    "1": "test_a_run_finds_the_live_rows_of_a_tree_it_did_not_create",
    "2": "test_a_run_finds_its_own_testing_rows_in_a_tree_it_created",
},
    "56de9244c0df": {"1": "test_the_cleanup_drops_through_the_owner_gate"}}

_VAR = "CAIRN_TESTER_TEST_ID"
_RUN = uuid.uuid4().hex[:8]
_OWNER = "tester"
_A, _B, _C = (f"test-tree{_RUN}{x}" for x in "abc")
PROV = {"source": "testing: a6b76e4621d9 proof"}


@contextlib.contextmanager
def _as(test_id: str | None):
    """This process carries ``test_id`` for the body (None: no test run at all)."""
    was = os.environ.get(_VAR)
    if test_id is None:
        os.environ.pop(_VAR, None)
    else:
        os.environ[_VAR] = test_id
    try:
        yield
    finally:
        if was is None:
            os.environ.pop(_VAR, None)
        else:
            os.environ[_VAR] = was


def _ids(rows) -> list[str]:
    return sorted(r["node_id"] for r in rows)


def _a_live_keyed_tree() -> tuple[str, str, str]:
    """(table, owner, key) of a live keyed leaf with rows that cairn_testing does not hold."""
    with _as(_A):
        held = {r["table_name"] for r in store.query("SELECT table_name FROM {r}", tables={"r": "cairn_owned"})}
    with _as(None):
        for r in store.query(
                "SELECT o.table_name, o.owner FROM {r} o JOIN information_schema.columns c "
                "ON c.table_name = o.table_name AND c.table_schema = 'public' AND c.column_name = 'key' "
                "ORDER BY o.created", tables={"r": "cairn_owned"}):
            name = r["table_name"]
            if name in held or not trees._is_keyed(name, conn=None):
                continue
            got = store.query("SELECT key FROM {t} ORDER BY created LIMIT 1", tables={"t": name})
            if got:
                return name, r["owner"], got[0]["key"]
    raise AssertionError("live holds no keyed leaf with rows outside cairn_testing")


def _drop_testing(name: str, owner: str) -> None:
    """Forget the copy's nodes from cairn_testing's shared tables, then drop the copy and its
    registry row. Live is never touched."""
    with _as(_A):
        trees.forget_leaf(name)
        conn = store.connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database()")
                assert cur.fetchone()[0] == store.TESTING_DB_NAME
            store.drop_table(name, owner, conn=conn)
        finally:
            conn.close()
    trees._KEYED.discard(name)


def test_a_run_finds_the_live_rows_of_a_tree_it_did_not_create():
    name, _owner, key = _a_live_keyed_tree()
    with _as(None):
        live = _ids(trees.find(key, table=name))
    with _as(_C):
        got = _ids(trees.find(key, table=name))
    assert live, f"live's {name} holds no node under {key!r}; the tooth has nothing to compare"
    assert got == live, f"run C, which created nothing, found {got} under {key!r} in {name}; live holds {live}"


def test_a_run_finds_its_own_testing_rows_in_a_tree_it_created():
    name, owner, key = _a_live_keyed_tree()
    with _as(None):
        live = _ids(trees.find(key, table=name))
    try:
        with _as(_A):
            nid = trees.deposit_keyed(f"a6b76e4621d9 proof node {_RUN}", key, PROV, table=name, owner=owner)
            mine = _ids(trees.find(key, table=name))
        with _as(_B):
            other = _ids(trees.find(key, table=name))
        want = [nid if isinstance(nid, str) else nid["node_id"]]
        assert mine == want, f"run A created a testing {name} and deposited {want} under {key!r}; it found {mine}"
        assert other == live, f"run B, which created nothing, found {other} under {key!r}; live holds {live}"
    finally:
        _drop_testing(name, owner)


def test_the_cleanup_drops_through_the_owner_gate():
    """56de9244c0df: the cleanup drops a testing copy through the client's owner-gated door
    (``store.drop_table``), never by hand: a wrong owner is refused and the copy stands; its owner
    drops it, and the run's registry no longer knows it."""
    name = f"treegate{_RUN}"
    with _as(_A):
        store.create_owned_table(name, _OWNER, {"k": "text"})
    refused = False
    try:
        try:
            _drop_testing(name, f"not-an-owner-{_RUN}")
        except store.OwnershipError:
            refused = True
        with _as(_A):
            stands = store.owner_of(name)
        assert refused, f"a wrong owner dropped the testing copy {name}: the cleanup is not owner-gated"
        assert stands == _OWNER, f"the refused drop left {name} owned by {stands!r}"
    finally:
        _drop_testing(name, _OWNER)
    with _as(_A):
        gone = store.owner_of(name)
    assert gone is None, f"{name} still has an owner ({gone!r}) after its owner dropped it"


TEETH = [test_the_cleanup_drops_through_the_owner_gate,
         test_a_run_finds_the_live_rows_of_a_tree_it_did_not_create,
         test_a_run_finds_its_own_testing_rows_in_a_tree_it_created]


def main() -> int:
    failed = 0
    for t in TEETH:
        try:
            t()
            print(f"  ok   {t.__name__}")
        except BaseException as e:  # noqa: BLE001 - a proof reports, never hides
            failed += 1
            print(f"  RED  {t.__name__}: {type(e).__name__}: {str(e)[:400]}")
    print(f"{'GREEN' if not failed else 'RED'} - {len(TEETH) - failed}/{len(TEETH)} teeth")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
