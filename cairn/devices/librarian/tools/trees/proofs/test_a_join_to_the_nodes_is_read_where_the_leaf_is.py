"""Proof for ticket cf1536959653: a join to the nodes is read where the leaf is (outline 4.3.1.5.1.5.2.2).

Measured 2026-12-03: under one test run, codemother's proof went 2/3. An earlier tooth's scratch_leaf
called ensure_trees, which made cairn_nodes and cairn_embeddings this run's testing copies; trees.find
then routed its join of a live leaf to those tables into cairn_testing, where the leaf does not stand,
and raised UndefinedTable. A leaf and its nodes are written in one act, so the leaf decides: find and
_leaf_rows pass route_by={the leaf} to store.query (78a0424b63a9). One tooth per falsifier clause, in
one process and in the measured order:

  1. after a scratch_leaf has made this run's copies of the shared tables, trees.find over a live keyed
     leaf this run did not create returns that leaf's live rows, node content included;
  2. in the same run, trees.nearest over a live vectored leaf (a read through _leaf_rows) returns live rows;
  3. a leaf this run created reads its own testing rows through find and nearest, as before;
  4. every store.query in trees.py whose tables name a leaf and the nodes passes route_by naming the
     leaf, and there are exactly two (find, _leaf_rows).

Live leaves are found through the live registry, never a hard-coded row, and only read; a proof over
live data asserts invariants (the run's answer equals live's answer), never a snapshot. Every testing
row is made through the trees doors under this proof's own run id and forgotten before its scratch
leaf drops.

    PYTHONPATH=. python3 cairn/devices/librarian/tools/trees/proofs/test_a_join_to_the_nodes_is_read_where_the_leaf_is.py
"""
from __future__ import annotations

import ast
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

PROVES = {"cf1536959653": {
    "1": "test_find_over_a_live_leaf_reads_live_after_a_scratch_leaf",
    "2": "test_nearest_over_a_live_leaf_reads_live_after_a_scratch_leaf",
    "3": "test_a_leaf_this_run_created_reads_its_own_rows",
    "4": "test_every_leaf_and_node_join_routes_by_its_leaf",
}}
SCANS = ["cairn/devices/librarian/tools/trees/trees.py"]

_VAR = "CAIRN_TESTER_TEST_ID"
_RUN = uuid.uuid4().hex[:8]
_A = f"test-cf15{_RUN}a"
_TREES = Path(trees.__file__)
PROV = {"source": "testing: cf1536959653 proof"}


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


def _held_in_testing() -> set:
    """The tables cairn_testing's registry knows. A live leaf that also stands there is no witness:
    measured 2026-12-06, inferenceproxy_answers_nodes stood in cairn_testing with an earlier run's
    row under the same key, so a join routed to testing returned live's answer and tooth 1 read
    green on unfixed code."""
    with _as(_A):
        return {r["table_name"] for r in store.query("SELECT table_name FROM {r}", tables={"r": "cairn_owned"})}


def _live_leaves(keyed: bool):
    """Live leaves the registry knows that cairn_testing does not, keyed or vectored, read with no
    test run."""
    held = _held_in_testing()
    with _as(None):
        live = store.connect()
        try:
            for r in store.query("SELECT table_name FROM {r} ORDER BY created",
                                 tables={"r": "cairn_owned"}, conn=live):
                name = r["table_name"]
                if name in held:
                    continue
                cols = {c["column_name"] for c in store.query(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = %s",
                    tables={}, params=(name,), conn=live)}
                if not {"leaf_id", "node_id"} <= cols:
                    continue
                if keyed and "key" in cols and "embedding_id" not in cols:
                    yield name, live
                elif not keyed and "embedding_id" in cols:
                    yield name, live
        finally:
            live.close()


def _a_live_keyed_leaf() -> tuple[str, str]:
    """(table, key) of a live keyed leaf whose key finds at least one node."""
    for name, live in _live_leaves(keyed=True):
        got = store.query("SELECT l.key FROM {leaf} l JOIN {node} n ON l.node_id = n.node_id LIMIT 1",
                          tables={"leaf": name, "node": trees.NODES_TABLE}, conn=live)
        if got:
            return name, got[0]["key"]
    raise AssertionError("live holds no keyed leaf with a node in cairn_nodes")


def _a_live_vectored_leaf() -> tuple[str, list[float]]:
    """(table, a vector of its dimension) of a live vectored leaf with joined rows."""
    for name, live in _live_leaves(keyed=False):
        got = store.query("SELECT e.vector FROM {leaf} l JOIN {embed} e ON l.embedding_id = e.embedding_id "
                          "JOIN {node} n ON l.node_id = n.node_id LIMIT 1",
                          tables={"leaf": name, "embed": trees.EMBEDDINGS_TABLE, "node": trees.NODES_TABLE},
                          conn=live)
        if got:
            return name, [float(x) for x in got[0]["vector"]]
    raise AssertionError("live holds no vectored leaf with an embedded node")


@contextlib.contextmanager
def _scratch(prefix: str, keyed: bool = False):
    """A scratch leaf under this proof's run id; its nodes leave the testing corpus before it drops."""
    with _as(_A):
        with trees.scratch_leaf(f"cf15{prefix}{_RUN}", keyed=keyed) as table:
            try:
                yield table
            finally:
                trees.forget_leaf(table)


def _by_id(rows) -> dict:
    return {r["node_id"]: r["content"] for r in rows}


def test_find_over_a_live_leaf_reads_live_after_a_scratch_leaf():
    name, key = _a_live_keyed_leaf()
    with _as(None):
        live = _by_id(trees.find(key, table=name))
    with _scratch("k"):
        with _as(_A):
            got = _by_id(trees.find(key, table=name))
    assert live, f"live's {name} finds nothing under {key!r}; the tooth has nothing to compare"
    assert got == live, (f"after a scratch_leaf, find over live {name} under {key!r} returned "
                         f"{sorted(got)}; live holds {sorted(live)}")
    assert all(c for c in got.values()), "a found node came back without its content"


def test_nearest_over_a_live_leaf_reads_live_after_a_scratch_leaf():
    name, vector = _a_live_vectored_leaf()
    with _as(None):
        live = [r["node_id"] for r in trees.nearest(vector, k=5, table=name)]
    with _scratch("v"):
        with _as(_A):
            got = [r["node_id"] for r in trees.nearest(vector, k=5, table=name)]
    assert live, f"live's {name} returns no nearest node; the tooth has nothing to compare"
    assert got == live, f"after a scratch_leaf, nearest over live {name} returned {got}; live returns {live}"


def test_a_leaf_this_run_created_reads_its_own_rows():
    words = f"cf1536959653 proof node {_RUN}: a leaf this run created reads its own testing rows"
    with _scratch("own", keyed=True) as keyed_leaf:
        with _as(_A):
            nid = trees.deposit_keyed(words, f"cf15key{_RUN}", PROV, table=keyed_leaf)
            nid = nid if isinstance(nid, str) else nid["node_id"]
            found = [r["node_id"] for r in trees.find(f"cf15key{_RUN}", table=keyed_leaf)]
    assert found == [nid], f"find over this run's keyed leaf returned {found}; it deposited {nid}"
    vector = [1.0] + [0.0] * 7
    with _scratch("ownv") as leaf:
        with _as(_A):
            node = trees.deposit(words + " (vectored)", vector, PROV, table=leaf)
            vid = node if isinstance(node, str) else node["node_id"]
            near = [r["node_id"] for r in trees.nearest(vector, k=5, table=leaf)]
    assert near == [vid], f"nearest over this run's vectored leaf returned {near}; it deposited {vid}"


def _joins_of_a_leaf_to_the_nodes(source: str):
    """(function name, call) for each store.query whose tables dict names a leaf and the nodes."""
    tree = ast.parse(source)
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for call in ast.walk(fn):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == "query" and isinstance(call.func.value, ast.Name)
                    and call.func.value.id == "store"):
                continue
            kw = {k.arg: k.value for k in call.keywords}
            tables = kw.get("tables")
            if not isinstance(tables, ast.Dict):
                continue
            keys = {k.value for k in tables.keys if isinstance(k, ast.Constant)}
            nodes = any(isinstance(v, ast.Name) and v.id == "NODES_TABLE" for v in tables.values)
            if "leaf" in keys and nodes:
                yield fn.name, call, tables, kw.get("route_by")


def test_every_leaf_and_node_join_routes_by_its_leaf():
    joins = list(_joins_of_a_leaf_to_the_nodes(_TREES.read_text(encoding="utf-8")))
    names = sorted(name for name, *_ in joins)
    assert names == ["_leaf_rows", "find"], f"the leaf-and-node joins in trees.py are {names}; want find and _leaf_rows"
    for name, _call, tables, route_by in joins:
        leaf = ast.dump(tables.values[[k.value for k in tables.keys].index("leaf")])
        assert isinstance(route_by, ast.Set), f"{name}: its join to the nodes passes no route_by set"
        assert [ast.dump(e) for e in route_by.elts] == [leaf], \
            f"{name}: route_by does not name the leaf alone ({ast.unparse(route_by)})"


TEETH = [test_find_over_a_live_leaf_reads_live_after_a_scratch_leaf,
         test_nearest_over_a_live_leaf_reads_live_after_a_scratch_leaf,
         test_a_leaf_this_run_created_reads_its_own_rows,
         test_every_leaf_and_node_join_routes_by_its_leaf]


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
