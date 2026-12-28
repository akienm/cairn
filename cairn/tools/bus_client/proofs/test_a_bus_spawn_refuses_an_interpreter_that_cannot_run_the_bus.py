"""Proof for ticket 5b93a8460c33: ensure_bus starts no bus on an interpreter that cannot import it.

MEASURED 2026-12-28 on akienlivingroom: on a python without psycopg2 the bus package and its
``__main__`` import, and its ``.server`` does not. A bus spawned there dies at import, the caller
waits out ``_START_WAIT_S``, and the cause stands only in bus.log. Ticket 337dcf060614 sends a
caller outside any venv to Cairn's venv; a caller in some other venv, or on a box with no Cairn
venv, keeps its own interpreter, and that is the one asked here.

  1. With a venv that has no psycopg2 as the interpreter, each of the three ways to spawn (a
     systemd unit, the Windows detached spawn, setsid) refuses: BusStale names the interpreter
     and the import error, the trouble is raised, and nothing is started.
  2. With an interpreter that can import the server the spawn goes ahead, asked once and through
     the interpreter that has a stderr; when the asking itself times out the spawn goes ahead too,
     and the log says so.

The bare venv is real and the import really runs. The spawns, the wire, the manager check, the
trouble lane and the log are replaced for the call, so no bus and no unit is started.

    bin/cairn test cairn/tools/bus_client/proofs/test_a_bus_spawn_refuses_an_interpreter_that_cannot_run_the_bus.py
"""
from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import venv
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"5b93a8460c33": {
    "1": "test_an_interpreter_that_cannot_import_the_bus_starts_nothing",
    "2": "test_an_interpreter_that_can_or_a_check_that_times_out_spawns",
}}

# path name -> (os.name the client sees, whether it is beside the systemd manager)
_PATHS = {"unit": ("posix", True), "detached": ("nt", True), "setsid": ("posix", False)}


def _scratch() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return Path(scratch_dir("testing-5b93-"))


def _bare_python(base: Path) -> str:
    """A real interpreter with no third-party package: a venv made without pip."""
    venv.create(base / "bare", with_pip=False)
    return str(base / "bare" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))


class _Os:
    def __init__(self, name):
        self.name = name

    def __getattr__(self, key):
        return getattr(os, key)


class _Subprocess:
    """remote.py's ``subprocess``: a spawn is recorded and not run; anything else is an asking,
    recorded and run for real (or timed out, when ``times_out``)."""

    def __init__(self, times_out=False):
        self.spawned, self.asked, self.times_out = [], [], times_out

    def __getattr__(self, key):
        return getattr(subprocess, key)

    def Popen(self, argv, **kwargs):  # noqa: N802
        self.spawned.append(list(argv))

    def run(self, argv, **kwargs):
        if argv[0] in ("systemd-run", "systemctl"):
            self.spawned.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")
        self.asked.append(list(argv))
        if self.times_out:
            raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))
        return subprocess.run(argv, **kwargs)


@contextlib.contextmanager
def _world(base: Path, path: str, *, python: str | None = None, times_out=False):
    from cairn.tools.bus_client import remote
    from cairn.tools.windowless_spawn import windowless_spawn
    os_name, beside = _PATHS[path]
    sub, troubles = _Subprocess(times_out), []
    with contextlib.ExitStack() as stack:
        put = lambda obj, name, new: stack.enter_context(mock.patch.object(obj, name, new))  # noqa: E731
        put(remote, "subprocess", sub)
        put(remote, "os", _Os(os_name))
        put(remote, "_LOG", base / f"{path}.log")
        put(remote, "_beside_the_manager", lambda: beside)
        put(remote, "_answers", lambda home: {"ok": True, "json": {"up": True}} if sub.spawned else None)
        put(remote, "_trouble", lambda identity, why, detail: troubles.append((identity, why, detail)))
        if python:
            put(windowless_spawn, "background_python", lambda *a, **k: python)
        yield remote, sub, troubles


def test_an_interpreter_that_cannot_import_the_bus_starts_nothing():
    base = _scratch()
    python = _bare_python(base)
    for path in _PATHS:
        with _world(base, path, python=python) as (remote, sub, troubles):
            try:
                remote.ensure_bus(base / "home", scratch=True)
            except remote.BusStale as exc:
                said = str(exc)
            else:
                raise AssertionError(f"{path}: no refusal; started {sub.spawned}")
        assert python in said and "No module named 'psycopg2'" in said, f"{path}: {said}"
        assert not sub.spawned, f"{path}: refused after starting {sub.spawned}"
        assert [t[0] for t in troubles] == ["bus-client-interpreter-cannot-run-the-bus"], (path, troubles)


def test_an_interpreter_that_can_or_a_check_that_times_out_spawns():
    from cairn.tools.windowless_spawn.windowless_spawn import background_python
    base = _scratch()
    for path in _PATHS:
        for times_out in (False, True):
            with _world(base, path, times_out=times_out) as (remote, sub, troubles):
                assert remote.ensure_bus(base / "home", scratch=True) == {"up": True}
                log = (base / f"{path}.log").read_text(encoding="utf-8")
            where = f"{path}, times_out={times_out}"
            assert [a[0] for a in sub.asked] == [background_python()], f"{where}: asked {sub.asked}"
            assert len(sub.spawned) == 1 and remote._BUS_MODULE in sub.spawned[0], f"{where}: {sub.spawned}"
            assert not troubles, f"{where}: {troubles}"
            assert ("no answer about imports" in log) is times_out, f"{where}: {log}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
