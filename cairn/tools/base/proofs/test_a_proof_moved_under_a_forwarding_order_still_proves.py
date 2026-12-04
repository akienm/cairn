"""A proof named by a crossing and later moved is read at the address its forwarding order names.

Ticket: CairnCommons/tickets/f2e25a7663a5-*.json

Measured 2026-12-03: ee4e874a2d61's crossings name
cairn/machines/build_inspector/proofs/test_a_component_reads_yellow_until_its_dependents_reseal.py,
the berth before 93fa3e3a6199 moved build_inspector under codemother. Clearance read that path
through ``proven_by_since_buildme`` and refused "no VALIDATION has ever sealed" it, while the
moved proof stands sealed at its new berth. Every tooth runs on a fixture world.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path


class _TheDerivation:
    """Bound at call time, so the hollow reader's removal of crossings.py reds a tooth by name
    instead of failing collection (the reason test_crossings_are_derived.py binds the same way)."""

    def __getattr__(self, name):
        from cairn.tools.base import crossings
        return getattr(crossings, name)


X = _TheDerivation()

OLD = "cairn/machines/m/proofs/test_old.py"
NEW = "cairn/devices/d/machines/m/proofs/test_old.py"

PROVES = {
    "f2e25a7663a5": {
        "1": "test_a_proof_moved_under_a_valid_order_is_read_at_its_new_address",
        "2": "test_a_proof_moved_with_no_order_is_read_as_named",
        "3": "test_an_order_that_does_not_resolve_maps_nothing",
        "4": "test_an_address_two_orders_disagree_about_is_read_as_named",
    },
}


def _world(tmp: str) -> dict[str, Path]:
    repo = Path(tmp) / "cairn"
    commons = Path(tmp) / "CairnCommons"
    (commons / "tickets").mkdir(parents=True)
    j = repo / "cairn" / "devices" / "d" / "history.json"
    j.parent.mkdir(parents=True)
    j.write_text(json.dumps([
        {"to": "BUILDME", "from": None, "at": "2026-01-01T10:00:00", "ticket": "t1",
         "direction": "forward"},
        {"to": "PROVEME", "from": "BUILDME", "at": "2026-01-02T10:00:00", "ticket": "t1",
         "direction": "forward", "proven_by": OLD},
    ]), encoding="utf-8")
    new = repo / NEW
    new.parent.mkdir(parents=True)
    new.write_text("PROVES = {}\n", encoding="utf-8")
    return {"repo": repo, "commons": commons, "instance": Path(tmp) / ".cairn"}


def _order(w: dict, tid: str, forwarding: dict) -> None:
    (w["commons"] / "tickets" / f"{tid}-mover.json").write_text(
        json.dumps({"id": tid, "title": "mover", "forwarding": forwarding}), encoding="utf-8")


def test_a_proof_moved_under_a_valid_order_is_read_at_its_new_address():
    with tempfile.TemporaryDirectory() as tmp:
        w = _world(tmp)
        _order(w, "aaaaaaaaaaaa", {OLD: {"to": NEW, "why": "the machine moved"}})
        got = X.proven_by_since_buildme("t1", roots=w)
        assert got == [NEW], f"the forwarding order was not followed: {got}"


def test_a_proof_moved_with_no_order_is_read_as_named():
    with tempfile.TemporaryDirectory() as tmp:
        w = _world(tmp)
        got = X.proven_by_since_buildme("t1", roots=w)
        assert got == [OLD], f"a proof with no order moved anyway: {got}"


def test_an_order_that_does_not_resolve_maps_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        w = _world(tmp)
        _order(w, "bbbbbbbbbbbb", {OLD: {"to": "cairn/nowhere/test_old.py", "why": "x"}})
        _order(w, "cccccccccccc", {OLD: {"to": NEW, "why": ""}})
        got = X.proven_by_since_buildme("t1", roots=w)
        assert got == [OLD], f"an order whose to is missing, or with no why, was followed: {got}"
        (w["repo"] / OLD).parent.mkdir(parents=True)
        (w["repo"] / OLD).write_text("PROVES = {}\n", encoding="utf-8")
        _order(w, "dddddddddddd", {OLD: {"to": NEW, "why": "the machine moved"}})
        got = X.proven_by_since_buildme("t1", roots=w)
        assert got == [OLD], f"a proof that still stands was forwarded away: {got}"


def test_an_address_two_orders_disagree_about_is_read_as_named():
    with tempfile.TemporaryDirectory() as tmp:
        w = _world(tmp)
        other = w["repo"] / "cairn" / "devices" / "e" / "test_old.py"
        other.parent.mkdir(parents=True)
        other.write_text("PROVES = {}\n", encoding="utf-8")
        _order(w, "aaaaaaaaaaaa", {OLD: {"to": NEW, "why": "the machine moved"}})
        _order(w, "eeeeeeeeeeee", {OLD: {"to": "cairn/devices/e/test_old.py", "why": "elsewhere"}})
        got = X.proven_by_since_buildme("t1", roots=w)
        assert got == [OLD], f"an address two orders disagree about was given a successor: {got}"


if __name__ == "__main__":
    import sys
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:  # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {e}")
    sys.exit(1 if fails else 0)
