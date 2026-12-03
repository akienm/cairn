"""Teeth for ticket b7abd2a74b5b — a fresh bus creates its tables once when two first requests arrive together.

MEASURED 2026-12-03: red ticket 06116b679dd4's proof redded two house runs in three with
UniqueViolation on pg_type_typname_nsp_index while creating a scratch bus's ``_delivery`` table,
and ran green alone. ``BusDevice._ensure`` checked ``self._ensured`` and called
``store.create_owned_table`` with no lock, from four request paths, so two first requests on one
bus both ran CREATE TABLE IF NOT EXISTS — which Postgres does not make atomic against a
concurrent create of the same name.

The race is forced, not waited for: the bus module's ``store.create_owned_table`` is wrapped by
a function that counts the callers inside it and holds each at a ``threading.Barrier(2)``.
Without a lock in ``_ensure`` both threads meet at the barrier and the count reads 2 — every
run, under any load. With the lock, the lone entrant's barrier times out (``BrokenBarrierError``,
the expected path) and it proceeds; the second thread finds ``_ensured`` set. The bus is
``BusDevice.scratch()``, a test-marked transit table that drops at exit.

    python3 cairn/devices/cairn/machines/bus/proofs/test_a_fresh_bus_creates_its_tables_once_under_two_first_requests.py   # exit 0 = green
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.cairn.machines.bus import bus as bus_mod  # noqa: E402
from cairn.devices.cairn.machines.bus.bus import BusDevice  # noqa: E402

PROVES = {
    "b7abd2a74b5b": {
        "1": "two_first_requests_never_have_two_callers_inside_create_owned_table",
        "2": "both_first_requests_return_and_both_tables_exist",
    },
}

BARRIER_TIMEOUT_S = 2.0
FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        print(f"        {detail}")
        FAILURES.append(f"{name}: {detail}")


def _race(bus: BusDevice) -> dict:
    """Two threads enter ``_ensure`` on one fresh bus together; report what the wrapper saw."""
    real = bus_mod.store.create_owned_table
    barrier = threading.Barrier(2, timeout=BARRIER_TIMEOUT_S)
    guard = threading.Lock()
    seen = {"inside": 0, "max_inside": 0, "calls": 0}

    def wrapped(*args, **kwargs):
        with guard:
            seen["inside"] += 1
            seen["calls"] += 1
            seen["max_inside"] = max(seen["max_inside"], seen["inside"])
        try:
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass   # the lone entrant: nobody else got in, which is the fixed bus's shape
            return real(*args, **kwargs)
        finally:
            with guard:
                seen["inside"] -= 1

    errors: list[str] = []

    def first_request() -> None:
        try:
            bus._ensure()
        except Exception as exc:  # noqa: BLE001 — a raise is the clause-2 verdict
            errors.append(f"{type(exc).__name__}: {exc}")

    start = threading.Barrier(2)
    threads = [threading.Thread(target=lambda: (start.wait(), first_request())) for _ in range(2)]
    bus_mod.store.create_owned_table = wrapped
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
    finally:
        bus_mod.store.create_owned_table = real
    seen["errors"] = errors
    seen["hung"] = [t.name for t in threads if t.is_alive()]
    return seen


def _exists(table: str) -> bool:
    # The read names the table so a sealed run routes it to the database that run writes to
    # (store._read_connection); a table that is not there raises.
    try:
        bus_mod.store.query("SELECT count(*) AS n FROM {t}", tables={"t": table})
        return True
    except Exception:  # noqa: BLE001 — absent is the answer, not an error
        return False


def tooth_1(seen: dict) -> None:
    name = PROVES["b7abd2a74b5b"]["1"]
    check(name, seen["max_inside"] <= 1 and not seen["hung"],
          f"at most {seen['max_inside']} caller(s) inside create_owned_table at once "
          f"(want 1); {seen['calls']} call(s); hung threads: {seen['hung']}")


def tooth_2(bus: BusDevice, seen: dict) -> None:
    name = PROVES["b7abd2a74b5b"]["2"]
    try:
        both = _exists(bus.table) and _exists(bus.delivery_table)
        check(name, not seen["errors"] and not seen["hung"] and both,
              f"errors: {seen['errors']}; hung: {seen['hung']}; "
              f"{bus.table} and {bus.delivery_table} both exist: {both}")
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    with BusDevice.scratch(prefix="bus_ensure_race") as bus:
        seen = _race(bus)
        tooth_1(seen)
        tooth_2(bus, seen)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
