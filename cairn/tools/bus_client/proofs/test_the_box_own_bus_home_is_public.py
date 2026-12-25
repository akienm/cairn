"""Proof: the bus client names the box's own bus home publicly (ticket 483c8f723d8b).

Measured 2026-12-24 on akienlivingroom: a scratch bus that cannot reach Postgres woke the database
proxy through CAIRN_BUS_HOME, which is the scratch bus still starting, so the wake never answered and
the bus respawned seven times. Waking through the box's own bus needs its address. remote.py already
reads it (``_live_home``, from the password database and never from HOME), but only privately, and
RULE 1 lets db_domain reach the bus client only through what it publishes. ``live_home()`` publishes
that reading unchanged.

Both teeth point HOME and CAIRN_BUS_HOME at scratch folders and restore them afterwards. The module
is imported inside each tooth, so a hollow build reds per tooth.

    python3 cairn/tools/bus_client/proofs/test_the_box_own_bus_home_is_public.py
"""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
assert (REPO / "bin" / "cairn").exists(), f"REPO {REPO} does not hold bin/cairn"
sys.path.insert(0, str(REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"483c8f723d8b": {
    "1": "test_live_home_is_the_accounts_own_bus_home_under_a_scratch_env",
    "2": "test_bus_home_still_answers_the_scratch_home",
}}


@contextmanager
def _scratch_env():
    home, bus = scratch_dir("live-home-HOME-"), scratch_dir("live-home-BUS-")
    saved = {k: os.environ.get(k) for k in ("HOME", "CAIRN_BUS_HOME")}
    os.environ["HOME"], os.environ["CAIRN_BUS_HOME"] = str(home), str(bus)
    try:
        yield home, bus
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _account_home() -> Path:
    try:
        import pwd
    except ImportError:  # Windows: the profile folder is the account's home
        return Path(os.environ.get("USERPROFILE") or os.path.expanduser("~"))
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def test_live_home_is_the_accounts_own_bus_home_under_a_scratch_env() -> None:
    from cairn.tools.bus_client import remote
    with _scratch_env() as (home, bus):
        got = Path(remote.live_home())
        if sys.platform != "win32":
            want = _account_home() / ".cairn/devices/cairn/machines/bus/0"
            assert got == want, f"live_home() = {got}, want the account's own {want}"
        for scratch in (home, bus):
            assert scratch != got and scratch not in got.parents, (
                f"live_home() = {got} follows the scratch env ({scratch})")
        assert got == remote._live_home(), "live_home() is not _live_home()'s reading"


def test_bus_home_still_answers_the_scratch_home() -> None:
    from cairn.tools.bus_client import remote
    assert hasattr(remote, "live_home"), "remote publishes no live_home"
    with _scratch_env() as (_home, bus):
        assert Path(remote.bus_home()) == bus, f"bus_home() = {remote.bus_home()}, want {bus}"


def _main() -> int:
    failed = []
    for name in [n for keys in PROVES.values() for n in keys.values()]:
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, none aborts the run
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
            failed.append(name)
    print(f"\n{'RED — ' + str(len(failed)) + ' failed' if failed else 'GREEN — all 2 teeth pass'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
