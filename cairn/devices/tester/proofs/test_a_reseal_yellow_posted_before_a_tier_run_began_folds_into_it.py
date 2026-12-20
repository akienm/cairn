"""Proof for ticket 91a3a77c7eeb — a reseal-yellow that a tier run already covers folds into it
and runs nothing.

Measured 2026-12-19: four hourly reseal-yellow asks stacked in the bus behind a 4 h run, each to
run a full tier back-to-back once it ended. Nothing withdraws a queued envelope, and a bus
restart kills the running tier, so the tester folds what a run already covers: every tier reads
its set at its own start, so a run that began after an ask was posted covers that ask.

One tooth per outcome:

  1. a reseal-yellow whose envelope was posted before the last tier run began answers
     {folded: <run>} and runs no tier;
  2. a reseal-yellow posted after a running tier run began is never folded into it, even while
     that run holds the lock (it read its set before the post); what a busy ask answers
     instead is ticket 6b37edfde910's;
  3. a reseal-yellow posted after the last tier run began runs as it does today.

THE WORLD: the tier home (tiers._home) points at a temp dir, so the live tier lock is never
taken; a tier run is tiers._locked with a stub run, so no proof is resealed. The handler is the
real TesterDevice._handle_reseal_yellow, driven with envelopes carrying a post 'date' in the
shape bus.post stamps (local time, to the second).

    python3 cairn/devices/tester/proofs/test_a_reseal_yellow_posted_before_a_tier_run_began_folds_into_it.py
"""
from __future__ import annotations

import sys
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"91a3a77c7eeb": {
    "1": "test_an_ask_posted_before_the_last_run_began_folds_into_it",
    "2": "test_an_ask_posted_after_a_running_run_began_is_not_folded_into_it",
    "3": "test_an_ask_posted_after_the_last_run_began_runs",
}}


def _stamp(when: datetime) -> str:
    return when.isoformat(timespec="seconds")      # bus.post's envelope 'date'


@contextmanager
def _world():
    """A temp tier home, and reseal_yellow replaced by a recorder that still takes the lock."""
    from cairn.devices.tester import tiers
    saved_home, saved_reseal = tiers._home, tiers.reseal_yellow
    ran: list[str] = []
    with tempfile.TemporaryDirectory(prefix="proof-91a3-") as d:
        home = Path(d)

        def recorded(root=None, **_kw):
            def run():
                ran.append("reseal-yellow")
                return {"proofs": [], "ran": "stub"}
            return tiers._locked("reseal-yellow", None, run)

        tiers._home = lambda: home
        tiers.reseal_yellow = recorded
        try:
            yield tiers, home, ran
        finally:
            tiers._home, tiers.reseal_yellow = saved_home, saved_reseal


def _handler():
    from cairn.devices.tester.device import TesterDevice
    return TesterDevice()._handle_reseal_yellow


def _a_run_now(tiers) -> None:
    """One finished tier run, taken through the one tier lock as every tier takes it."""
    tiers._locked("reseal-yellow", None, lambda: {"ran": "earlier"})


def test_an_ask_posted_before_the_last_run_began_folds_into_it():
    with _world() as (tiers, _home, ran):
        posted = _stamp(datetime.now() - timedelta(minutes=5))
        _a_run_now(tiers)
        answer = _handler()({"verb": "reseal-yellow", "date": posted, "body": {}})
        assert answer.get("folded"), f"want a fold into the run that began after the post: {answer}"
        assert answer.get("posted") == posted, answer
        assert ran == [], f"a folded ask ran a tier: {ran}"


def test_an_ask_posted_after_a_running_run_began_is_not_folded_into_it():
    """The running run read its set at its start, before this post, so it cannot cover it.
    What a busy ask answers instead is ticket 6b37edfde910's; this tooth asserts only that it
    never answers folded."""
    with _world() as (tiers, _home, ran):
        holding, release = threading.Event(), threading.Event()

        def long_run():
            holding.set()
            release.wait(20)
            return {"ran": "the long one"}

        t = threading.Thread(target=lambda: tiers._locked("reseal-yellow", None, long_run))
        t.start()
        try:
            assert holding.wait(10), "the long run never took the lock"
            posted = _stamp(datetime.now() + timedelta(seconds=2))   # after it began
            answer = _handler()({"verb": "reseal-yellow", "date": posted, "body": {}})
            assert not answer.get("folded"), f"an ask the running run cannot cover was folded: {answer}"
            assert ran == [], f"a tier ran under a held lock: {ran}"
        finally:
            release.set()
            t.join(20)


def test_an_ask_posted_after_the_last_run_began_runs():
    with _world() as (tiers, _home, ran):
        _a_run_now(tiers)
        posted = _stamp(datetime.now() + timedelta(seconds=2))
        answer = _handler()({"verb": "reseal-yellow", "date": posted, "body": {}})
        assert not answer.get("folded"), f"an ask the last run cannot cover was folded: {answer}"
        assert ran == ["reseal-yellow"], f"want one tier run: {ran}"


def main() -> int:
    failed = 0
    for name in PROVES["91a3a77c7eeb"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['91a3a77c7eeb']) - failed}/{len(PROVES['91a3a77c7eeb'])} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
