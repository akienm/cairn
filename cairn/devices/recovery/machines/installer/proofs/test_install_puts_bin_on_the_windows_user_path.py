"""Proof: on Windows, cairn install puts <checkout>\\bin on the user Path once (ticket ad8e5ed24426).

Measured 2026-12-25 on akienyoga9i: bare `cairn` did not resolve in powershell.exe, with or without
a profile, though bin\\cairn.cmd and the venv existed. The checkout's bin was on no Path (machine,
user, process); the installer setx's CAIRN_HOME_HOST but puts nothing on Path. livingroom's Path
was set by hand too. setx is not the fix: it truncates at 1024 characters, and yoga9i's user
Path was 1107.

Every tooth drives the step through its user-Path seam, a fixture store, so no proof touches a
real registry and the proof runs on any box (os_name is passed, never read from the host).

    bin/cairn test cairn/devices/recovery/machines/installer/proofs/test_install_puts_bin_on_the_windows_user_path.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
assert (REPO / "bin" / "cairn").exists(), f"REPO {REPO} does not hold bin/cairn"
sys.path.insert(0, str(REPO))

PROVES = {"ad8e5ed24426": {
    "1": "test_a_path_lacking_bin_gets_it_appended_once",
    "2": "test_a_path_already_carrying_bin_is_left_byte_identical",
    "3": "test_a_path_past_1024_characters_is_kept_whole",
    "4": "test_dry_run_and_off_windows_write_nothing",
}}

# Measured on akienyoga9i 2026-12-25: the four teeth 0.5 s; 12 s through bin/cairn test (48 s cold). x1.5 floored at 30 s.
PROOF_TIMEOUT_S = 30

BIN = r"C:\automation\local\cairn\bin"


class _Store:
    """A fixture user Path: what the step reads, and every write it makes."""

    def __init__(self, value):
        self.value = value
        self.writes = []

    def read(self):
        return self.value

    def write(self, value):
        self.writes.append(value)
        self.value = value


class _Untouchable:
    """A store the step must not reach at all."""

    def read(self):
        raise AssertionError("the step read the user Path")

    def write(self, value):
        raise AssertionError(f"the step wrote the user Path: {value!r}")


def _step():
    from cairn.devices.recovery.machines.installer.installer import ensure_bin_on_path
    return ensure_bin_on_path


def test_a_path_lacking_bin_gets_it_appended_once():
    before = r"C:\Windows;%USERPROFILE%\AppData\Local\Microsoft\WindowsApps"
    store = _Store(before)
    r = _step()(bin_dir=BIN, user_path=store, os_name="nt")
    assert r["status"] == "applied", r
    assert store.writes == [before + ";" + BIN], store.writes
    again = _step()(bin_dir=BIN, user_path=store, os_name="nt")
    assert again["status"] == "already_applied", again
    assert len(store.writes) == 1, store.writes
    empty = _Store(None)                                   # no user Path at all yet
    assert _step()(bin_dir=BIN, user_path=empty, os_name="nt")["status"] == "applied"
    assert empty.writes == [BIN], empty.writes
    from cairn.devices.recovery.machines.installer.installer import _checks
    assert any(c is _step() for c in _checks()), "the step does not ride cairn install"


def test_a_path_already_carrying_bin_is_left_byte_identical():
    for spelled in (BIN, BIN.upper(), BIN + "\\", BIN.lower() + "\\"):
        before = r"C:\Windows;" + spelled + r";C:\tools"
        store = _Store(before)
        r = _step()(bin_dir=BIN, user_path=store, os_name="nt")
        assert r["status"] == "already_applied", (spelled, r)
        assert store.writes == [] and store.value == before, (spelled, store.writes)


def test_a_path_past_1024_characters_is_kept_whole():
    before = ";".join(rf"C:\some\long\tool\directory_{i:03d}" for i in range(40))
    assert len(before) > 1024
    store = _Store(before)
    r = _step()(bin_dir=BIN, user_path=store, os_name="nt")
    assert r["status"] == "applied", r
    assert store.writes == [before + ";" + BIN], len(store.writes[0]) if store.writes else store.writes


def test_dry_run_and_off_windows_write_nothing():
    store = _Store(r"C:\Windows")
    r = _step()(bin_dir=BIN, user_path=store, os_name="nt", dry_run=True)
    assert r["status"] == "offered", r
    assert store.writes == [], store.writes
    r = _step()(bin_dir=BIN, user_path=_Untouchable(), os_name="posix")
    assert r["status"] == "not_applicable", r


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
