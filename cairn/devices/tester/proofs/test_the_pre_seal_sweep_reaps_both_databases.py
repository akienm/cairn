"""Proof (ticket 198ce98c5998): the tester's pre-seal sweep reaps both databases.

Measured 2026-12-07 on akiendelllinux: the seal of test_serve_returns_after_its_threads swept, and
six dead-minter scratch tables still stood in ``cairn_testing``. The seal runs in the tester
process with no test id, so ``store.connect()`` there opens the live database only, and nothing
reaped ``cairn_testing``, where every proof's scratch tables live.

  1. With no test id (the tester process), ``sweep()`` drops a dead minter's scratch table in
     ``cairn_testing`` and names it.
  2. The evidence names each database swept and what it dropped there: the live database and
     ``cairn_testing`` with no test id; ``cairn_testing`` alone under a test run.

The no-test-id tooth runs the sanctioned reaper on the live database too, exactly as every seal
does: it drops only scratch families whose minter is dead.

    bin/cairn test cairn/devices/tester/proofs/test_the_pre_seal_sweep_reaps_both_databases.py
"""
from __future__ import annotations

import contextlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cairn.devices.db_domain.tools.client import store  # noqa: E402
from cairn.devices.tester.runs import ENV  # noqa: E402

PROVES = {"198ce98c5998": {
    "1": "test_with_no_test_id_a_dead_minters_testing_table_is_reaped",
    "2": "test_the_evidence_names_each_database_swept",
}}

_MINTER = (
    "import sys, time\n"
    "from cairn.devices.db_domain.tools.client import store\n"
    "with store.scratch('tester', sys.argv[1], {'x': 'text'}) as table:\n"
    "    print(table, flush=True)\n"
    "    time.sleep(600)\n"
)


@contextlib.contextmanager
def _no_test_id():
    """The tester process's own condition: no test id in the environment."""
    saved = os.environ.pop(ENV, None)
    try:
        yield
    finally:
        if saved is not None:
            os.environ[ENV] = saved


def _testing_tables() -> set[str]:
    assert os.environ.get(ENV), "run this proof under bin/cairn test: it needs a test id"
    assert store.database_name() == store.TESTING_DB_NAME, store.database_name()
    with contextlib.closing(store.connect()) as conn, conn.cursor() as cur:
        cur.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        return {r[0] for r in cur.fetchall()}


def _dead_testing_table(prefix: str) -> str:
    """A child under this run's test id mints a scratch table in cairn_testing and is killed
    inside its ``with``: the table stands, its minter dead."""
    child = subprocess.Popen([sys.executable, "-c", _MINTER, prefix], cwd=str(ROOT),
                             env={**os.environ, "PYTHONPATH": str(ROOT)},
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    table = child.stdout.readline().strip()
    child.kill()
    _, err = child.communicate(timeout=60)
    assert table, f"the child minted nothing: {err[-400:]}"
    assert table in _testing_tables(), f"{table} does not stand in cairn_testing before the sweep"
    return table


def test_with_no_test_id_a_dead_minters_testing_table_is_reaped():
    from cairn.devices.tester.scratch_sweep import sweep
    table = _dead_testing_table("sweep_both_dead")
    with _no_test_id():
        swept = sweep()
    assert "error" not in swept, swept
    assert table not in _testing_tables(), (
        f"{table} still stands in cairn_testing after a sweep with no test id: {swept}")
    assert table in swept.get("tables", []), f"the sweep dropped {table} but did not name it: {swept}"


def test_the_evidence_names_each_database_swept():
    from cairn.devices.tester.scratch_sweep import sweep
    table = _dead_testing_table("sweep_both_named")
    with _no_test_id():
        swept = sweep()
    dbs = swept.get("databases")
    assert isinstance(dbs, dict), f"the evidence names no database: {swept}"
    assert set(dbs) == {store.DB_NAME, store.TESTING_DB_NAME}, f"with no test id it swept {sorted(dbs)}"
    assert table in dbs[store.TESTING_DB_NAME].get("tables", []), (
        f"{table} is not named under {store.TESTING_DB_NAME}: {dbs}")
    assert table not in dbs[store.DB_NAME].get("tables", []), f"{table} is named under live: {dbs}"
    under = sweep()
    assert set(under.get("databases") or {}) == {store.TESTING_DB_NAME}, (
        f"under a test run the sweep reached {sorted(under.get('databases') or {})}")


TEETH = [test_with_no_test_id_a_dead_minters_testing_table_is_reaped,
         test_the_evidence_names_each_database_swept]

if __name__ == "__main__":
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print(f"ok  {tooth.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth is reported, none stops the run
            failed += 1
            print(f"FAIL {tooth.__name__}: {type(exc).__name__}: {exc}")
    print(f"{len(TEETH) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
