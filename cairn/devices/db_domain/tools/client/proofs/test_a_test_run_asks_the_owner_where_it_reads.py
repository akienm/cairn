"""Proof for ticket 51a85a5c6f43: under a test run, owner_of and is_scratch route like the read path.

Measured 2026-12-03: a test run's owner_of on a live table it did not create read
cairn_testing's registry and answered None, while read() of the same table went live. A
reader that asks who owns a table and then reads it got two databases' answers. Now
owner_of and is_scratch, asked with no conn, take read()'s route: cairn_testing for a table
the run created, else live, read-only. The owner-gated writes still check the registry of
the database they write. One tooth per falsifier clause:

  1. a run that created nothing asks the owner of a live table and gets live's owner;
  2. the run that created a testing copy gets the copy's owner, another run gets live's;
  3. an owner-gated write by a run that did not create the testing copy is still judged by
     cairn_testing's owner: the copy's owner writes, live's owner is refused;
  4. a scratch table a run made is scratch to that run and not to another.

Nothing is written live. Every testing copy and its registry row are dropped at the end.

    PYTHONPATH=. python3 cairn/devices/db_domain/tools/client/proofs/test_a_test_run_asks_the_owner_where_it_reads.py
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

from cairn.devices.db_domain.tools.client import store  # noqa: E402

PROVES = {"51a85a5c6f43": {
    "1": "test_a_run_that_created_nothing_reads_the_live_owner",
    "2": "test_the_creator_reads_its_copys_owner_and_another_run_reads_live",
    "3": "test_the_write_gate_still_reads_the_database_it_writes",
    "4": "test_a_scratch_table_is_scratch_only_to_the_run_that_made_it",
},
    "3b3c3be53161": {"1": "test_the_cleanup_drops_through_the_owner_gate"}}

_VAR = "CAIRN_TESTER_TEST_ID"
_OWNER = "tester"
_RUN = uuid.uuid4().hex[:8]
_A, _B, _C = (f"test-own{_RUN}{x}" for x in "abc")


@contextlib.contextmanager
def _as(test_id: str | None):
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


def _a_live_table() -> tuple[str, str]:
    """(name, live owner) of a live owned table cairn_testing does not hold, owned by anyone
    but the tester, so the testing copy's owner and live's differ."""
    with _as(_A):
        held = {r["table_name"] for r in store.query("SELECT table_name FROM {r}", tables={"r": "cairn_owned"})}
    with _as(None):
        live = store.connect()
    try:
        for r in store.query("SELECT o.table_name, o.owner FROM {r} o JOIN pg_tables p ON p.tablename = o.table_name "
                             "WHERE p.schemaname = 'public' ORDER BY o.created",
                             tables={"r": "cairn_owned"}, conn=live):
            name = r["table_name"]
            if name in held or name.startswith("cairn_") or r["owner"] == _OWNER:
                continue
            return name, r["owner"]
    finally:
        live.close()
    raise AssertionError("live holds no owned table outside cairn_testing that the tester does not own")


def _testing_copy(name: str, creator: str) -> None:
    with _as(creator):
        store.create_owned_table(name, _OWNER, {"k": "text"})


def _drop_testing(name: str, owner: str = _OWNER) -> None:
    """Drop the testing copy and its testing registry row only; live is never touched."""
    with _as(_A):
        conn = store.connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database()")
                assert cur.fetchone()[0] == store.TESTING_DB_NAME
            store.drop_table(name, owner, conn=conn)
        finally:
            conn.close()


def test_a_run_that_created_nothing_reads_the_live_owner():
    name, live_owner = _a_live_table()
    with _as(_C):
        got = store.owner_of(name)
    assert got == live_owner, f"run C asked the owner of live {name} and got {got!r}; live records {live_owner!r}"


def test_the_creator_reads_its_copys_owner_and_another_run_reads_live():
    name, live_owner = _a_live_table()
    try:
        _testing_copy(name, _A)
        with _as(_A):
            mine = store.owner_of(name)
        with _as(_B):
            other = store.owner_of(name)
        assert mine == _OWNER, f"run A created {name} in testing owned by {_OWNER!r} and read {mine!r}"
        assert other == live_owner, f"run B, which created nothing, read {other!r}; live records {live_owner!r}"
    finally:
        _drop_testing(name)


def test_the_write_gate_still_reads_the_database_it_writes():
    name, live_owner = _a_live_table()
    try:
        _testing_copy(name, _A)
        with _as(_B):
            store.write(name, _OWNER, {"k": "x"})
            try:
                store.write(name, live_owner, {"k": "y"})
            except store.OwnershipError:
                refused = True
            else:
                refused = False
        assert refused, f"{live_owner!r}, live's owner, wrote the testing copy owned by {_OWNER!r}"
    finally:
        _drop_testing(name)


def test_a_scratch_table_is_scratch_only_to_the_run_that_made_it():
    with _as(_A):
        with store.scratch(_OWNER, "ownroute", {"k": "text"}) as name:
            mine = store.is_scratch(name)
            with _as(_B):
                other = store.is_scratch(name)
    assert mine, f"run A made scratch {name} and is_scratch read False"
    assert not other, f"run B, which made nothing, read run A's testing scratch {name} as scratch"


def test_the_cleanup_drops_through_the_owner_gate():
    """3b3c3be53161: the cleanup drops a testing copy through the client's owner-gated door
    (``store.drop_table``), never by hand: a wrong owner is refused and the copy stands; its owner
    drops it, and the run's registry no longer knows it."""
    name = f"owngate{_RUN}"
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
         test_a_run_that_created_nothing_reads_the_live_owner,
         test_the_creator_reads_its_copys_owner_and_another_run_reads_live,
         test_the_write_gate_still_reads_the_database_it_writes,
         test_a_scratch_table_is_scratch_only_to_the_run_that_made_it]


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
