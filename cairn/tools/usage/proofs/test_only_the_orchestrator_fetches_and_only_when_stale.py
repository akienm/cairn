"""Proof for ticket 4c424f156e56: the usage hook fetches only for the orchestrator, and only when the
last fetch ATTEMPT is older than 15 minutes; --fresh is the same rule for a hand; --fetch stays forced.

Measured 2026-11-28 (akiendelllinux_cc_orchestrator): the usage endpoint rate-limited the account.
.claude/settings.json registers `python3 -m cairn.tools.usage --hook` for every session in the repo
on every box, and --hook fetched unconditionally, so every turn end of every session hit it.
Akien: "a new fetch if the data is > 15 mins old, but not on every single call ... That we can do
in deterministic code" and "nobody else but you [the orchestrator] should be running that hook!"

Every fetch is the injected `fetch=` stand-in; urlopen is patched to raise, so the endpoint is
never reached. The store and credentials are scratch files, marked testing.

  1. a hook in any session but the orchestrator's never calls fetch and writes nothing;
  2. an orchestrator hook within 15 min of the last attempt does not call fetch, a failed attempt
     included (a 429 is not retried on the next Stop);
  3. an orchestrator hook past 15 min, or with no store yet, calls fetch once;
  4. --fresh prints the stored reading without fetching while it is fresh and fetches once it is
     stale; --fetch fetches every time.

    bin/cairn test cairn/tools/usage/proofs/test_only_the_orchestrator_fetches_and_only_when_stale.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"4c424f156e56": {
    "1": "test_a_session_not_the_orchestrator_never_fetches",
    "2": "test_the_orchestrator_does_not_refetch_within_fifteen_minutes_of_an_attempt",
    "3": "test_the_orchestrator_fetches_once_the_attempt_is_stale",
    "4": "test_fresh_fetches_only_when_stale_and_fetch_always_fetches"}}

TOKEN = "testing-token-4c424f156e56"
RAW = {"seven_day": {"utilization": 46.0, "resets_at": "testing"},
       "five_hour": {"utilization": 12.5, "resets_at": "testing"}}
ORCH = "ccorchestrator"


def _usage():
    from cairn.tools.usage import usage
    return usage


@contextlib.contextmanager
def _world(user: str | None = ORCH):
    real = urllib.request.urlopen

    def _no_network(*a, **k):
        raise AssertionError("the proof reached the network")

    urllib.request.urlopen = _no_network
    try:
        with tempfile.TemporaryDirectory(prefix="testing-4c424f156e56-") as d:
            d = Path(d)
            creds = d / "creds.json"
            creds.write_text(json.dumps({"claudeAiOauth": {"accessToken": TOKEN}}), encoding="utf-8")
            env = {"CAIRN_USAGE_FILE": str(d / "usage" / "usage.json"), "CAIRN_USAGE_CREDS": str(creds)}
            if user is not None:
                env["CAIRN_USER"] = user
            yield env, d / "usage" / "usage.json"
    finally:
        urllib.request.urlopen = real


class _Counter:
    def __init__(self, fail: bool = False):
        self.calls, self.fail = 0, fail

    def __call__(self, token, endpoint, timeout):
        self.calls += 1
        if self.fail:
            raise RuntimeError("testing: HTTP Error 429: Too Many Requests")
        return RAW


def _quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def test_a_session_not_the_orchestrator_never_fetches():
    u = _usage()
    for user in ("cc0", "ccweather", None):
        with _world(user) as (env, path):
            f = _Counter()
            assert u.main(["--hook"], environ=env, now=10_000.0, fetch=f) == 0
            assert f.calls == 0, f"a {user!r} hook fetched"
            assert not path.exists(), f"a {user!r} hook wrote the store"


def test_the_orchestrator_does_not_refetch_within_fifteen_minutes_of_an_attempt():
    u = _usage()
    for fail in (False, True):
        with _world() as (env, path):
            first = _Counter(fail=fail)
            assert u.main(["--hook"], environ=env, now=10_000.0, fetch=first) == 0
            assert first.calls == 1, "the first orchestrator hook did not fetch"
            again = _Counter()
            for dt in (1.0, 60.0, 899.0):
                assert u.main(["--hook"], environ=env, now=10_000.0 + dt, fetch=again) == 0
            assert again.calls == 0, f"refetched within 15 min of a {'failed' if fail else 'good'} attempt"


def test_the_orchestrator_fetches_once_the_attempt_is_stale():
    u = _usage()
    for fail in (False, True):
        with _world() as (env, path):
            u.main(["--hook"], environ=env, now=10_000.0, fetch=_Counter(fail=fail))
            late = _Counter()
            assert u.main(["--hook"], environ=env, now=10_000.0 + 901.0, fetch=late) == 0
            assert late.calls == 1, f"no fetch past 15 min of a {'failed' if fail else 'good'} attempt"
            rec = json.loads(path.read_text(encoding="utf-8"))
            assert rec["fetched_at"] == 10_901.0, rec


def test_fresh_fetches_only_when_stale_and_fetch_always_fetches():
    u = _usage()
    with _world("cc0") as (env, path):
        f = _Counter()
        _quiet(u.main, ["--fresh"], environ=env, now=10_000.0, fetch=f)
        assert f.calls == 1, "--fresh with no store did not fetch"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = u.main(["--fresh"], environ=env, now=10_300.0, fetch=f)
        assert f.calls == 1, "--fresh refetched a reading 5 min old"
        assert rc == 0 and "46.0%" in out.getvalue(), out.getvalue()
        _quiet(u.main, ["--fresh"], environ=env, now=10_000.0 + 901.0, fetch=f)
        assert f.calls == 2, "--fresh did not fetch a reading past 15 min"
        _quiet(u.main, ["--fetch"], environ=env, now=10_902.0, fetch=f)
        assert f.calls == 3, "--fetch did not force a fetch"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
