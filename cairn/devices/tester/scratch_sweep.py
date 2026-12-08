"""The scratch sweep the tester runs before every seal (ticket 201a37bf1613).

Every proof passes through the tester, so a seal is the one event on which a table that
outlived its process is dropped — no clock, no daemon (memory reaching-for-daemons-is-drift).
``store.sweep_scratch`` drops only what carries a ``cairn_scratch`` row whose minter is dead;
the count and the names ride the seal's evidence so a leaker is named, not counted.

BOTH DATABASES (ticket 198ce98c5998). A seal runs in the tester process, which carries no test id, so
``store.connect()`` there opens the live database only; every proof's scratch tables live in
``cairn_testing`` (a test run's database), and before this ticket nothing reaped them: measured
2026-12-07, six dead-minter tables stood in ``cairn_testing`` across a seal that swept live. So a
sweep with no test id sweeps the live database AND ``cairn_testing``; under a test run (a proof
calling ``sweep()``) it sweeps ``cairn_testing`` alone, as before, and never reaches live. The
testing connection is opened through the store's own route, ``database_name()`` read at call
time, by setting this device's own test-id variable (``runs.ENV``) around that one
``store.connect()`` call and restoring it in the same act. The evidence names each database
swept and what it dropped there.

THIS LIVES IN ITS OWN MODULE, NOT IN ``device.py``, BECAUSE THE INSPECTOR'S FIRE PATH REACHES
``device.py``: ``inspector.py -> cairn.tools.base.validation -> cairn.devices.tester.device``,
and nothing on that path may reach a database by import (``test_inspector_nexus``, the
``import_sieve`` over ``inspector._FIRE_PATH``). So the module that touches db_domain sits
one address aside, the two seal writers (``cli.py``, ``reseal.py``) call it and hand the
result to ``run_proof(scratch_sweep=...)``, and ``run_proof`` refuses to seal without one.
db_domain is the one cross-device import the ruling allows.
"""
from __future__ import annotations

import os


def _connect(store, name: str):
    """A connection to ``name`` through ``store.connect()``: the store routes by the test id
    at call time, so the id is set (or cleared) around the one call and restored after."""
    from cairn.devices.tester.runs import ENV
    want = name == store.TESTING_DB_NAME
    saved = os.environ.get(ENV)
    if bool(saved) == want:
        return store.connect()
    if want:
        os.environ[ENV] = "scratch-sweep"
    else:
        os.environ.pop(ENV, None)
    try:
        return store.connect()
    finally:
        if saved is None:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = saved


def sweep() -> dict:
    """``{"dropped": n, "tables": [...], "databases": {<name>: {"dropped": n, "tables": [...]}}}``.
    With no test id the databases are the live one and ``cairn_testing``; under a test run,
    ``cairn_testing`` alone. A database the store could not reach is ``{"error": ...}`` in its
    entry and in a top-level ``"error"`` naming it — a stated failure, because a seal that says
    'swept 0' over a store it never opened would be the hollow green Law 8 forbids."""
    try:
        from cairn.devices.db_domain.tools.client import store
        names = [store.database_name()]
        if names[0] != store.TESTING_DB_NAME:
            names.append(store.TESTING_DB_NAME)
    except Exception as exc:  # noqa: BLE001 — recorded verbatim on the evidence
        return {"error": f"{type(exc).__name__}: {exc}"}
    out: dict = {"dropped": 0, "tables": [], "databases": {}}
    errors: list[str] = []
    for name in names:
        try:
            conn = _connect(store, name)
            try:
                tables: list[str] = []
                n = store.sweep_scratch(conn=conn, report=tables)
            finally:
                conn.close()
            out["databases"][name] = {"dropped": n, "tables": tables}
            out["dropped"] += n
            out["tables"] += tables
        except Exception as exc:  # noqa: BLE001 — recorded verbatim on the evidence
            msg = f"{name}: {type(exc).__name__}: {exc}"
            out["databases"][name] = {"error": msg}
            errors.append(msg)
    if errors:
        out["error"] = "; ".join(errors)
    return out
