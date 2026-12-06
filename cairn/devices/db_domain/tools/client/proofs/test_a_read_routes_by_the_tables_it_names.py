"""Proof for ticket 78a0424b63a9: a read routes by the tables it names (outline 4.3.1.5.1.5.2.1).

Measured 2026-12-03: under one test run, codemother's proof went 2/3. An earlier tooth's scratch leaf
made cairn_nodes this run's testing copy, and a join of a live keyed leaf to cairn_nodes then routed
to cairn_testing, where the leaf does not stand: UndefinedTable. store.query and store.read now take
``route_by``, the named tables that decide the route; the rest are read beside them. One tooth per
falsifier clause:

  1. under a run that created cairn_nodes, store.query joining a live keyed leaf to cairn_nodes with
     route_by={the leaf} returns the leaf's live rows;
  2. a route_by naming a table the read does not name (or none) raises RouteNotNamed naming it, for
     store.query and for store.read, and no connection is opened;
  3. with route_by absent the route is unchanged: the same join routes to testing as before (not the
     live answer), and store.read of the leaf alone reads live.

The proof borrows a live keyed leaf the librarian owns (found through the live registry, never a
hard-coded row) and only reads it. Its testing copy of cairn_nodes is made through the store door
under the proof's own run id; a copy the proof made is dropped at the end, and a copy that already
stood keeps its rows and only loses the proof's run id.

    PYTHONPATH=. python3 cairn/devices/db_domain/tools/client/proofs/test_a_read_routes_by_the_tables_it_names.py
"""
from __future__ import annotations

import contextlib
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import psycopg2  # noqa: E402 - db_domain's own proof: the store's driver, never a dial of its own

from cairn.devices.db_domain.tools.client import store  # noqa: E402

PROVES = {"78a0424b63a9": {
    "1": "test_a_join_routed_by_its_leaf_reads_the_live_leaf",
    "2": "test_a_route_by_the_read_does_not_name_is_refused_before_any_read",
    "3": "test_with_no_route_by_the_route_is_unchanged",
}}

_VAR = "CAIRN_TESTER_TEST_ID"
_NODES = "cairn_nodes"
_RUN = uuid.uuid4().hex[:8]
_A = f"test-78a0{_RUN}a"
_JOIN = "SELECT l.node_id, n.content FROM {leaf} l JOIN {node} n ON l.node_id = n.node_id"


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


def _live():
    with _as(None):
        return store.connect()


def _a_live_keyed_leaf() -> str:
    """A live table the librarian owns with a key and a node_id and no embedding_id (a keyed leaf),
    holding at least one row whose node stands in live cairn_nodes."""
    live = _live()
    try:
        for r in store.query("SELECT table_name FROM {r} WHERE owner = 'librarian' ORDER BY created",
                             tables={"r": "cairn_owned"}, conn=live):
            name = r["table_name"]
            cols = {c["column_name"] for c in store.query(
                "SELECT column_name FROM information_schema.columns WHERE table_name = %s",
                tables={}, params=(name,), conn=live)}
            if not ({"key", "node_id"} <= cols) or "embedding_id" in cols:
                continue
            if store.query(_JOIN + " LIMIT 1", tables={"leaf": name, "node": _NODES}, conn=live):
                return name
    finally:
        live.close()
    raise AssertionError("live holds no librarian keyed leaf with a row whose node is in cairn_nodes")


def _testing_nodes() -> bool:
    """Make this run's testing copy of cairn_nodes through the store door; True if it did not stand."""
    with _as(_A):
        conn = store.connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database()")
                assert cur.fetchone()[0] == store.TESTING_DB_NAME
                cur.execute("SELECT 1 FROM pg_tables WHERE tablename = %s AND schemaname = current_schema()",
                            (_NODES,))
                fresh = cur.fetchone() is None
            owner = store.owner_of(_NODES, conn=conn) or "librarian"
            store.create_owned_table(_NODES, owner, {"node_id": "text", "content": "text"}, conn=conn)
        finally:
            conn.close()
    return fresh


def _untesting_nodes(fresh: bool) -> None:
    """Drop the copy this proof made; or, if it already stood, take only this run's id off it."""
    with _as(_A):
        conn = store.connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database()")
                assert cur.fetchone()[0] == store.TESTING_DB_NAME
                if fresh:
                    store.drop_table(_NODES, store.owner_of(_NODES, conn=conn), conn=conn)
                else:
                    cur.execute("UPDATE cairn_owned SET test_ids = array_remove(test_ids, %s) "
                                "WHERE table_name = %s", (_A, _NODES))
        finally:
            conn.close()


def _ids(rows) -> set:
    return {r["node_id"] for r in rows}


def test_a_join_routed_by_its_leaf_reads_the_live_leaf():
    leaf = _a_live_keyed_leaf()
    live = _live()
    try:
        want = store.query(_JOIN, tables={"leaf": leaf, "node": _NODES}, conn=live)
    finally:
        live.close()
    fresh = _testing_nodes()
    try:
        with _as(_A):
            got = store.query(_JOIN, tables={"leaf": leaf, "node": _NODES}, route_by={leaf})
        assert got, f"the join of live {leaf} to {_NODES} routed by the leaf returned no rows; live has {len(want)}"
        assert _ids(got) == _ids(want), \
            f"routed by {leaf}, the join returned {len(got)} rows, not live's {len(want)}"
        assert {r["node_id"]: r["content"] for r in got} == {r["node_id"]: r["content"] for r in want}, \
            "routed by the leaf, the node content is not live's"
    finally:
        _untesting_nodes(fresh)


def test_a_route_by_the_read_does_not_name_is_refused_before_any_read():
    stray = f"not_named_{_RUN}"
    opened = []
    real_read, real_connect = store._read_connection, store.connect
    store._read_connection = lambda tables: opened.append(("read", list(tables))) or real_read(tables)
    store.connect = lambda: opened.append(("connect",)) or real_connect()
    try:
        calls = {
            "query, a stray table": lambda: store.query("SELECT 1 FROM {a}", tables={"a": "cairn_owned"},
                                                        route_by={stray}),
            "query, route_by empty": lambda: store.query("SELECT 1 FROM {a}", tables={"a": "cairn_owned"},
                                                         route_by=set()),
            "read, a stray table": lambda: store.read("cairn_owned", route_by=[stray]),
        }
        for what, call in calls.items():
            try:
                call()
            except store.RouteNotNamed as exc:
                if "stray" in what:
                    assert stray in str(exc), f"{what}: RouteNotNamed does not name {stray}: {exc}"
            else:
                raise AssertionError(f"{what}: the read was not refused")
        assert not opened, f"a refused route_by still opened a connection: {opened}"
    finally:
        store._read_connection, store.connect = real_read, real_connect


def test_with_no_route_by_the_route_is_unchanged():
    leaf = _a_live_keyed_leaf()
    live = _live()
    try:
        want = store.query(_JOIN, tables={"leaf": leaf, "node": _NODES}, conn=live)
        bare = store.query("SELECT count(*) AS n FROM {leaf}", tables={"leaf": leaf}, conn=live)[0]["n"]
    finally:
        live.close()
    fresh = _testing_nodes()
    try:
        with _as(_A):
            try:
                got = store.query(_JOIN, tables={"leaf": leaf, "node": _NODES})
            except psycopg2.Error as exc:  # the measured behaviour: the leaf is not in cairn_testing
                got = exc
            alone = len(store.read(leaf))
        assert not (isinstance(got, list) and _ids(got) == _ids(want)), \
            "with no route_by the join read live, so the route changed: it routes by every named table"
        assert alone == bare, f"store.read of {leaf} alone read {alone} rows; live holds {bare}"
    finally:
        _untesting_nodes(fresh)


TEETH = [test_a_route_by_the_read_does_not_name_is_refused_before_any_read,
         test_a_join_routed_by_its_leaf_reads_the_live_leaf,
         test_with_no_route_by_the_route_is_unchanged]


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
