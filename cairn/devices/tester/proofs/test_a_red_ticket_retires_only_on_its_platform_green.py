"""Proof: a red ticket retires only on a green from the platform that measured it red
(ticket aeba375b8f64).

Measured 2026-12-27: ``retire_healed`` superseded f6ec4176bad3 (commons 02e1fec83) on
test_the_beat_calls_nothing's Linux green of 13:37:48, but its red was measured on Windows
(akienlivingroom, record C:/automation/local/cairn/...), and the Windows fix was not on main.
``healed`` checked the verdict, ``standing``, the cast time and the named teeth, never the
platform, and a red ticket did not record the platform that measured it. 61 tickets retired that
way since 12-22; 60 had no Windows verdict at all.

Three teeth, one per outcome:

  1. ``_cast`` stamps the platform: a red whose item says ``platform`` windows is cast with
     ``measured[0].platform == "windows"``; a linux one carries ``"linux"``. CHANGED 2026-12-28
     (ticket 8a56a45b5460): the item carries the measuring run's platform, which red_keys
     takes from the run's own evidence.platform or this box; it was read from the record, and a
     record that was a proof's standing seal named an earlier run's OS. The tooth tests the same
     stamp and still hands _cast a run record, now only for the how. The sorted
     door and the cast door are replaced by recorders, so nothing is fired or written; each
     recorded doc then passes the cast door's own field and shape checks over the store charter
     (a read), so a stamp the door would refuse reds here. WHY THE STAMP MOVED (rung 4,
     2026-12-27): the first build stamped a top-level ``measured_on``, this tooth passed over the
     stubbed door, and the real door refused every tester red cast at the land's reseal
     ("measured_on is not a plan, state or log field"); the land was taken back unpushed.
  2. ``healed`` over a ticket measured on windows and a seal whose
     ``evidence.platforms`` holds only a linux green returns False, its why naming windows; the
     same ticket over a seal that also holds a windows green at the seal's fingerprint returns
     True.
  3. A legacy ticket (no stamped platform) whose ``measured[].how`` names a ``C:/`` record is held
     exactly as in 2, and retires on the windows green; one whose record path names no platform
     is not retired, its why saying the red's platform is not on record.

The seal and ``standing`` are patched readers (as in test_a_healed_red_ticket_retires_itself's
_not_proven): healed reads them through the validation store module at call time, so each tooth
isolates the platform clause against a seal that passes every other clause.

    python3 cairn/devices/tester/proofs/test_a_red_ticket_retires_only_on_its_platform_green.py
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "aeba375b8f64": {
        "1": "test_a_cast_red_ticket_carries_the_platform_that_measured_it",
        "2": "test_a_windows_red_holds_on_a_linux_only_green",
        "3": "test_a_legacy_ticket_derives_its_platform_or_holds",
    },
}

PROOF_TIMEOUT_S = 120

_REL = "cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop.py"
_TOOTH = "test_a_reader_never_sees_a_torn_record"
_FP = "fixture-fingerprint-aeba375b8f64"


def _record(platform: str) -> Path:
    """A scratch run record whose one red entry names ``platform`` as the OS it ran on."""
    p = scratch_dir("platform_red_record_") / "record.json"
    p.write_text(json.dumps([{"claim": "fixture", "date": "2026-12-27T12:00:00",
                              "verdict": "red", "evidence": {"platform": platform,
                                                             "teeth_red": [_TOOTH]}}]))
    return p


@contextlib.contextmanager
def _recorded_cast():
    """The sorted door and the cast door replaced by recorders; yields the cast docs."""
    from cairn.devices.tester import red_tickets
    from cairn.tools.base import transitions
    docs, real_door, real_cast = [], red_tickets._sorted_door, transitions.cast_ticket

    class _Door:
        def fire(self, packet, **kw):
            return {"berth": "/fixture/berth.json"}

    def cast(doc, **kw):
        docs.append(doc)
        return Path("/fixture/ticket.json")

    red_tickets._sorted_door = lambda: _Door()
    transitions.cast_ticket = cast
    try:
        yield docs
    finally:
        red_tickets._sorted_door = real_door
        transitions.cast_ticket = real_cast


def test_a_cast_red_ticket_carries_the_platform_that_measured_it():
    from cairn.devices.tester import red_tickets
    with _recorded_cast() as docs:
        for plat in ("windows", "linux"):
            item = {"path": _REL, "keys": [f"red:{_REL}::{_TOOTH}"], "kind": "red",
                    "platform": plat}
            red_tickets._cast(item, _REPO_ROOT, str(_record(plat)), None)
    assert [d["measured"][0].get("platform") for d in docs] == ["windows", "linux"], \
        [d["measured"][0].get("platform") for d in docs]
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import log_fields, plan_fields, state_fields
    charter = Path(red_tickets.open_index()["tickets"]) / "_charter+why.json"
    declared = set(plan_fields(charter)) | set(state_fields(charter)) | set(log_fields(charter))
    for d in docs:
        assert not [k for k in d if k not in declared], [k for k in d if k not in declared]
        assert not transitions._shape_lacks(d, charter), transitions._shape_lacks(d, charter)


def _seal(platforms: dict) -> list[dict]:
    return [{"claim": "fixture", "date": "2026-12-27T13:36:25", "verdict": "green",
             "evidence": {"teeth_green": [_TOOTH], "source_fingerprint": _FP,
                          "platform": "linux", "platforms": platforms}}]


def _entry(verdict: str = "green") -> dict:
    return {"verdict": verdict, "source_fingerprint": _FP, "date": "2026-12-27T13:36:25"}


@contextlib.contextmanager
def _sealed(platforms: dict):
    """validation_store's readers answering a green, proven seal of _REL holding ``platforms``."""
    from cairn.tools.validation_store import validation_store as vs
    real_rv, real_st = vs.read_validations, vs.standing

    def rv(path, *a, **kw):
        if Path(path).as_posix().endswith(_REL):
            return _seal(platforms)
        return real_rv(path, *a, **kw)

    def st(path, *a, **kw):
        if Path(path).as_posix().endswith(_REL):
            return {"proven": True, "why": "fixture", "seal": _seal(platforms)[-1]}
        return real_st(path, *a, **kw)

    vs.read_validations, vs.standing = rv, st
    try:
        yield
    finally:
        vs.read_validations, vs.standing = real_rv, real_st


def _ticket(how_record: str, platform: str | None = None) -> dict:
    doc = {"id": "a0platform01", "cast": "2026-12-20", "date": "2026-12-20", "fixes": [_REL],
           "measured": [{"when": "2026-12-20", "saw": "fixture red",
                         "how": f"the tester's run, record {how_record}; keys red:{_REL}::{_TOOTH}"}]}
    if platform is not None:
        doc["measured"][0]["platform"] = platform
    return doc


def _healed(doc: dict, platforms: dict) -> tuple[bool, str]:
    from cairn.devices.tester import red_tickets
    with _sealed(platforms):
        return red_tickets.healed(doc, _REPO_ROOT, _REL)


_WIN_RECORD = "C:/automation/local/cairn/cairn/devices/cairn/machines/ground_loop/validations/test_ground_loop.json"


def test_a_windows_red_holds_on_a_linux_only_green():
    doc = _ticket(_WIN_RECORD, "windows")
    ok, why = _healed(doc, {"linux": _entry()})
    assert not ok and "windows" in why, (ok, why)
    ok, why = _healed(doc, {"linux": _entry(), "windows": _entry()})
    assert ok, why
    ok, why = _healed(doc, {"linux": _entry(), "windows": _entry("red")})
    assert not ok and "windows" in why, (ok, why)


def test_a_legacy_ticket_derives_its_platform_or_holds():
    legacy = _ticket(_WIN_RECORD)
    assert "platform" not in legacy["measured"][0]
    ok, why = _healed(legacy, {"linux": _entry()})
    assert not ok and "windows" in why, (ok, why)
    ok, why = _healed(legacy, {"linux": _entry(), "windows": _entry()})
    assert ok, why
    unknown = _ticket("validations/test_ground_loop.json")
    ok, why = _healed(unknown, {"linux": _entry(), "windows": _entry()})
    assert not ok and "not on record" in why, (ok, why)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
