"""Proof: a dropped scratch name cannot be reborn, and its tombstone is reaped once its minter is dead.

Measured 2026-12-16 (ticket d575633a4bc3): cairn_testing held bus_proc_1766394_1713453607 with no
cairn_owned row and no cairn_scratch row. sweep_scratch reads only the registry, so nothing could
ever drop it. Its shape is a create racing the family drop: drop_table DROPs, a late
create_owned_table re-creates the table (its owner INSERT does nothing, the old row still stands),
then drop_table deletes the owner row. A name-based sweep is forbidden (201a37bf1613 tooth 6), so
the registry remembers the dropped name instead:

  1. scratch() writes its cairn_scratch row before it creates its table, and a create that raises
     leaves no row.
  2. a dropped family leaves one tombstone per name, written before the drop; is_scratch,
     scratch_rows and register_scratch_companion do not see it, scratch_tombstones() does.
  3. create_owned_table under a tombstoned name raises OwnershipError naming the table and its
     minter pid, and creates nothing: a create arriving after the family's drop leaves no table
     and no owner row.
  4. one sweep after a minter dies drops a table standing under its tombstone (owner row or none)
     and removes the tombstone.
  5. one sweep after a minter dies removes its tombstone when no table stands; a live minter's
     tombstone survives the sweep.

    bin/cairn test cairn/devices/db_domain/tools/client/proofs/test_a_dropped_scratch_name_cannot_be_reborn.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"d575633a4bc3": {
    "1": "test_the_scratch_row_is_written_before_the_table",
    "2": "test_a_dropped_family_leaves_tombstones_the_live_readers_do_not_see",
    "3": "test_a_create_after_the_drop_is_refused_and_leaves_nothing",
    "4": "test_a_table_standing_under_a_dead_minters_tombstone_is_swept",
    "5": "test_a_dead_minters_bare_tombstone_is_reaped_and_a_live_ones_survives",
}}

_OWNER = "db_domain"
_COLS = {"x": "text"}


def _store():
    from cairn.devices.db_domain.tools.client import store
    return store


def _pg_tables() -> set[str]:
    store = _store()
    with store.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        return {r[0] for r in cur.fetchall()}


def _is_scratch(table: str) -> bool:
    """is_scratch on a fresh connection to this run's database: with no conn it routes by the
    tables it names, and a name not yet created routes to live."""
    store = _store()
    with store.connect() as conn:
        return store.is_scratch(table, conn=conn)


def _tombstoned() -> set[str]:
    return {r["table_name"] for r in _store().scratch_tombstones()}


def _leave_nothing(names) -> None:
    """A red tooth must not leave its tables behind: on a build without tombstones they stand with
    no scratch row (and one with no owner row), which every later run's registry check would red.
    Re-own an ownerless one and drop each through the store's own door, never by hand."""
    store = _store()
    with store.connect() as conn:
        for name in names:
            if name not in _pg_tables():
                continue
            owner = store.owner_of(name, conn=conn)
            if owner is None:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO cairn_owned (table_name, owner) VALUES (%s, %s) "
                                "ON CONFLICT DO NOTHING", (name, _OWNER))
                owner = _OWNER
            store.drop_table(name, owner, conn=conn)


def _child(src: str) -> tuple[int, list[str]]:
    """Run ``src`` in a child that exits before this returns: a dead minter. It prints
    '<pid> <name>...' on its last line."""
    out = subprocess.run([sys.executable, "-c", src], cwd=str(REPO), capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(REPO)}, timeout=120)
    assert out.returncode == 0, f"the child failed: {out.stderr[-600:]}"
    said = out.stdout.strip().splitlines()[-1].split()
    return int(said[0]), said[1:]


def test_the_scratch_row_is_written_before_the_table():
    store = _store()
    seen: dict[str, bool] = {}
    real = store.create_owned_table

    def watching(table, owner, columns, **kw):
        seen[table] = _is_scratch(table)
        return real(table, owner, columns, **kw)

    store.create_owned_table = watching
    try:
        with store.scratch(_OWNER, "tomb_rowfirst", _COLS) as table:
            pass
    finally:
        store.create_owned_table = real
    assert seen.get(table) is True, f"scratch() created {table!r} before its cairn_scratch row stood: {seen}"

    minted: list[str] = []

    def refusing(table, owner, columns, **kw):
        minted.append(table)
        raise RuntimeError("planted create failure")

    store.create_owned_table = refusing
    try:
        try:
            with store.scratch(_OWNER, "tomb_rowfail", _COLS):
                raise AssertionError("scratch() yielded after its create raised")
        except RuntimeError:
            pass
    finally:
        store.create_owned_table = real
    assert minted, "the planted create was never called"
    assert not _is_scratch(minted[0]), f"a create that raised left a cairn_scratch row for {minted[0]!r}"


def test_a_dropped_family_leaves_tombstones_the_live_readers_do_not_see():
    store = _store()
    at_drop: dict[str, bool] = {}
    real = store.drop_table

    def watching(table, owner, **kw):
        at_drop[table] = table in _tombstoned()
        return real(table, owner, **kw)

    store.drop_table = watching
    try:
        with store.scratch(_OWNER, "tomb_family", _COLS) as table:
            companion = f"{table}_delivery"
            store.create_owned_table(companion, _OWNER, _COLS)
            store.register_scratch_companion(table, companion)
    finally:
        store.drop_table = real
    assert at_drop == {table: True, companion: True}, f"a tombstone was not written before its drop: {at_drop}"
    tombs = _tombstoned()
    assert {table, companion} <= tombs, f"the dropped family left no tombstones: {sorted(tombs)[:10]}"
    live = {r["table_name"] for r in store.scratch_rows()}
    assert not ({table, companion} & live), "scratch_rows lists a tombstone"
    assert not _is_scratch(table) and not _is_scratch(companion), "is_scratch sees a tombstone"
    try:
        store.register_scratch_companion(table, f"{table}_late")
    except store.OwnershipError:
        pass
    else:
        raise AssertionError("register_scratch_companion accepted a tombstoned parent")


def test_a_create_after_the_drop_is_refused_and_leaves_nothing():
    store = _store()
    with store.scratch(_OWNER, "tomb_race", _COLS) as table:
        pass
    try:
        try:
            store.create_owned_table(table, _OWNER, _COLS)
        except store.OwnershipError as e:
            words = str(e)
            assert table in words and str(os.getpid()) in words, f"the refusal does not name the table and its minter: {words}"
        else:
            raise AssertionError(f"create_owned_table re-created the dropped scratch name {table!r}")
        assert table not in _pg_tables(), f"{table!r} stands after the refused create"
        assert store.owner_of(table) is None, f"{table!r} has an owner row after the refused create"
    finally:
        _leave_nothing([table])


_STANDING_CHILD = (
    "import os\n"
    "from cairn.devices.db_domain.tools.client import store\n"
    "cols = {'x': 'text'}\n"
    "real = store.drop_table\n"
    "store.drop_table = lambda *a, **k: False  # the drop never lands: the table stands under its tombstone\n"
    "with store.scratch('db_domain', 'tomb_owned', cols) as a:\n"
    "    pass\n"
    "with store.scratch('db_domain', 'tomb_ownerless', cols) as b:\n"
    "    pass\n"
    "store.drop_table = real\n"
    "with store.connect() as conn, conn.cursor() as cur:\n"
    "    cur.execute('DELETE FROM cairn_owned WHERE table_name = %s', (b,))\n"
    "print(os.getpid(), a, b, flush=True)\n"
)


def test_a_table_standing_under_a_dead_minters_tombstone_is_swept():
    store = _store()
    pid, (owned, ownerless) = _child(_STANDING_CHILD)
    try:
        standing = _pg_tables()
        assert {owned, ownerless} <= standing, f"the child's tables do not stand: {owned}, {ownerless}"
        assert store.owner_of(owned) is not None and store.owner_of(ownerless) is None
        report: list[str] = []
        store.sweep_scratch(report=report)
        after = _pg_tables()
        assert not ({owned, ownerless} & after), f"one sweep left a table standing under a dead minter's tombstone: {sorted({owned, ownerless} & after)}"
        assert {owned, ownerless} <= set(report), f"the sweep did not report the tables it dropped: {report}"
        assert not ({owned, ownerless} & _tombstoned()), "the sweep left the dead minter's tombstones"
        assert store.owner_of(owned) is None
    finally:
        _leave_nothing([owned, ownerless])


_BARE_CHILD = (
    "import os\n"
    "from cairn.devices.db_domain.tools.client import store\n"
    "with store.scratch('db_domain', 'tomb_bare', {'x': 'text'}) as t:\n"
    "    pass\n"
    "print(os.getpid(), t, flush=True)\n"
)


def test_a_dead_minters_bare_tombstone_is_reaped_and_a_live_ones_survives():
    store = _store()
    pid, (dead,) = _child(_BARE_CHILD)
    assert dead in _tombstoned(), f"the dead child's dropped name left no tombstone: {dead}"
    with store.scratch(_OWNER, "tomb_mine", _COLS) as mine:
        pass
    assert dead not in _pg_tables()
    store.sweep_scratch()
    tombs = _tombstoned()
    assert dead not in tombs, f"one sweep left the dead minter {pid}'s tombstone with no table: {dead}"
    assert mine in tombs, f"the sweep reaped a live minter's tombstone: {mine}"


TEETH = [test_the_scratch_row_is_written_before_the_table,
         test_a_dropped_family_leaves_tombstones_the_live_readers_do_not_see,
         test_a_create_after_the_drop_is_refused_and_leaves_nothing,
         test_a_table_standing_under_a_dead_minters_tombstone_is_swept,
         test_a_dead_minters_bare_tombstone_is_reaped_and_a_live_ones_survives]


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
