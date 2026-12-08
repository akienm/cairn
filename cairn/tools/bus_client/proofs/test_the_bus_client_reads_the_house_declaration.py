"""Proof for ticket 08597a245068 "the bus client reads the house declaration".

MEASURED 2026-12-06/07: a client from a worktree started the live bus from its own root, so
every client on the box was served by a throwaway checkout's code; the house root was a guess
(env, else the editable install), and the install's ``file:///C:/...`` URL parsed by
``removeprefix`` gave ``/C:/...`` on Windows. Recovery's ``floor.py declare`` (ticket
9376fc60cdcf) now writes the house declaration; the client reads it through recovery's published
``house_root`` tool, and names no path of recovery's itself (RULE 1).

  1. test_a_standing_declaration_is_closed: a declaration names the house over the env, and an
     unreadable one is None, never the env or the install;
  2. test_with_no_declaration_the_env_then_the_install_name_it: as before the declaration;
  3. test_a_file_url_parses_through_url2pathname: ``file:///C:/automation/local/cairn`` reaches
     ``url2pathname`` as ``/C:/automation/local/cairn`` (a pure-string tooth on any host), and a
     ``%20`` decodes on posix; on nt the real parse is ``C:\\automation\\local\\cairn``;
  4. test_a_foreign_root_starts_no_bus_at_the_live_home: a declaration naming another checkout:
     ensure_bus raises BusStale naming both roots and CAIRN_BUS_HOME=, spawns nothing, raises
     the foreign-spawn trouble; an unreadable declaration refuses the same way;
  5. test_the_house_root_starts_the_live_bus: the declared house spawns once, no trouble;
  6. test_a_symlinked_checkout_counts_as_the_house: the declared clone, reached through a symlink
     to it, spawns;
  7. test_with_no_declaration_the_spawn_proceeds_and_says_so: the spawn proceeds, and the
     "no house root declared" trouble is raised;
  8. test_a_scratch_spawn_is_not_the_houses_to_refuse: a scratch home (or one not beside the
     manager) spawns from any root, with no trouble.

The wire (``_answers``), ``_spawn``, the manager check and the trouble lane are replaced for the
call, ``_live_home`` and ``_house_file`` point into a scratch directory, so nothing dials, starts
or writes outside it. The subject is bound inside each tooth.

    bin/cairn test cairn/tools/bus_client/proofs/test_the_bus_client_reads_the_house_declaration.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"08597a245068": {
    "1": "test_a_standing_declaration_is_closed",
    "2": "test_with_no_declaration_the_env_then_the_install_name_it",
    "3": "test_a_file_url_parses_through_url2pathname",
    "4": "test_a_foreign_root_starts_no_bus_at_the_live_home",
    "5": "test_the_house_root_starts_the_live_bus",
    "6": "test_a_symlinked_checkout_counts_as_the_house",
    "7": "test_with_no_declaration_the_spawn_proceeds_and_says_so",
    "8": "test_a_scratch_spawn_is_not_the_houses_to_refuse",
}}

_ENV = "CAIRN_BUS_CLIENT_HOUSE_ROOT"


def _scratch(prefix: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return Path(scratch_dir(prefix))


class _Dist:
    def __init__(self, url):
        self._doc = json.dumps({"url": url, "dir_info": {"editable": True}})

    def read_text(self, name):
        return self._doc if name == "direct_url.json" else None


def _wired(monkeypatch, *, client_root: Path, install_url: str | None = None):
    """A scratch world: the live home, the declaration file, the wire, the spawn and the trouble
    lane. Returns (remote, world) where world holds the base dir and what was spawned/raised."""
    from cairn.tools.bus_client import remote
    from cairn.devices.recovery.tools.house_root import house_root
    base = _scratch("testing-b2-")
    live = base / "acct/.cairn/devices/cairn/machines/bus/0"
    live.mkdir(parents=True)
    world = {"base": base, "live": live, "spawned": [], "troubles": [],
             "decl": house_root.house_file(base / "acct/.cairn")}
    monkeypatch.setattr(remote, "_live_home", lambda: live)
    monkeypatch.setattr(remote, "_CLASS_ROOT", client_root)
    monkeypatch.setattr(remote, "_beside_the_manager", lambda: True)
    monkeypatch.setattr(remote, "_answers",
                        lambda h: {"ok": True, "json": {"testing-b2": True}} if world["spawned"] else None)

    def spawn(home, scratch, **k):
        world["spawned"].append({"home": str(home), "scratch": scratch})
        return "unit"
    monkeypatch.setattr(remote, "_spawn", spawn)
    monkeypatch.setattr(remote.RemoteBus, "raise_trouble",
                        lambda self, identity, *, why, detail=None, now=None:
                        world["troubles"].append({"identity": identity, "why": why}) or {})
    monkeypatch.delenv(_ENV, raising=False)

    def distribution(name):
        if install_url is None:
            raise remote.importlib.metadata.PackageNotFoundError(name)
        return _Dist(install_url)
    monkeypatch.setattr(remote.importlib.metadata, "distribution", distribution)
    return remote, world


def _declare(world, root) -> None:
    world["decl"].parent.mkdir(parents=True, exist_ok=True)
    world["decl"].write_text(json.dumps({"root": str(root), "venv": "/nonexistent/testing-b2-venv",
                                         "at": "testing-b2"}) + "\n")


def _checkout(world, name) -> Path:
    p = world["base"] / name
    (p / "cairn").mkdir(parents=True)
    return p


def test_a_standing_declaration_is_closed(monkeypatch):
    from cairn.tools.bus_client import remote as r
    remote, world = _wired(monkeypatch, client_root=Path(r._CLASS_ROOT),
                           install_url="file:///nonexistent/testing-b2-install")
    house = _checkout(world, "house")
    other = _checkout(world, "other")
    _declare(world, house)
    monkeypatch.setenv(_ENV, str(other))
    assert remote._house_root() == house.resolve(), (
        f"the env outranked a standing declaration: {remote._house_root()} (declared {house})")
    world["decl"].write_text("{testing-b2: not json\n")
    got = remote._house_root()
    assert got is None, f"an unreadable declaration fell through to the env or the install: {got}"


def test_with_no_declaration_the_env_then_the_install_name_it(monkeypatch):
    from cairn.tools.bus_client import remote as r
    remote, world = _wired(monkeypatch, client_root=Path(r._CLASS_ROOT),
                           install_url=Path("/nonexistent/testing-b2-install").as_uri())
    other = _checkout(world, "other")
    monkeypatch.setenv(_ENV, str(other))
    assert remote._house_root() == other.resolve(), f"the env did not name the house: {remote._house_root()}"
    monkeypatch.delenv(_ENV)
    assert remote._house_root() == Path("/nonexistent/testing-b2-install").resolve(), (
        f"the install did not name the house: {remote._house_root()}")


def test_a_file_url_parses_through_url2pathname(monkeypatch):
    from cairn.tools.bus_client import remote as r
    remote, world = _wired(monkeypatch, client_root=Path(r._CLASS_ROOT),
                           install_url="file:///C:/automation/local/cairn")
    heard = []
    monkeypatch.setattr(remote, "url2pathname",
                        lambda p: heard.append(p) or "/nonexistent/testing-b2-nt-parsed")
    got = remote._house_root()
    assert heard == ["/C:/automation/local/cairn"], (
        f"the URL's path did not reach url2pathname (heard {heard}, got {got})")
    assert got == Path("/nonexistent/testing-b2-nt-parsed").resolve(), f"url2pathname's answer was not used: {got}"
    monkeypatch.undo()
    remote, world = _wired(monkeypatch, client_root=Path(r._CLASS_ROOT),
                           install_url="file:///C:/automation/local/cairn" if os.name == "nt"
                           else "file:///nonexistent/testing-b2%20space/cairn")
    got = str(remote._house_root())
    if os.name == "nt":
        assert got.lower().startswith("c:\\automation\\local\\cairn"), f"file:///C:/ parsed to {got}"
    else:
        assert got == "/nonexistent/testing-b2 space/cairn", f"%20 did not decode: {got}"


def _refused(remote, world) -> str:
    try:
        remote.ensure_bus(world["live"])
    except remote.BusStale as exc:
        return str(exc)
    raise AssertionError(f"a foreign root started the live bus: {world['spawned']}")


def test_a_foreign_root_starts_no_bus_at_the_live_home(monkeypatch):
    from cairn.tools.scratch.scratch import scratch_dir
    base = Path(scratch_dir("testing-b2-client-"))
    mine = base / "worktree"
    (mine / "cairn").mkdir(parents=True)
    remote, world = _wired(monkeypatch, client_root=mine)
    house = _checkout(world, "house")
    _declare(world, house)
    said = _refused(remote, world)
    assert world["spawned"] == [], f"a foreign root spawned at the live home: {world['spawned']}"
    assert str(house.resolve()) in said and str(mine) in said, f"the refusal does not name both roots: {said}"
    assert "CAIRN_BUS_HOME=" in said, f"the refusal does not say the way out: {said}"
    assert [t["identity"] for t in world["troubles"]] == ["bus-client-foreign-spawn-refused"], (
        f"the refusal raised no trouble: {world['troubles']}")
    world["decl"].write_text("testing-b2: unreadable\n")
    world["troubles"].clear()
    said = _refused(remote, world)
    assert world["spawned"] == [] and str(world["decl"]) in said, f"an unreadable declaration did not refuse: {said}"


def test_the_house_root_starts_the_live_bus(monkeypatch):
    from cairn.tools.scratch.scratch import scratch_dir
    house = Path(scratch_dir("testing-b2-house-")) / "house"
    (house / "cairn").mkdir(parents=True)
    remote, world = _wired(monkeypatch, client_root=house)
    _declare(world, house)
    remote.ensure_bus(world["live"])
    assert len(world["spawned"]) == 1 and not world["spawned"][0]["scratch"], (
        f"the house did not start its live bus once: {world['spawned']}")
    assert world["troubles"] == [], f"the house's own spawn raised a trouble: {world['troubles']}"


def test_a_symlinked_checkout_counts_as_the_house(monkeypatch):
    from cairn.tools.scratch.scratch import scratch_dir
    base = Path(scratch_dir("testing-b2-link-"))
    real = base / "cairn-real"
    (real / "cairn").mkdir(parents=True)
    link = base / "cairn-link"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f"UNMEASURED: this host lays no directory symlink ({e})")
    remote, world = _wired(monkeypatch, client_root=link)
    _declare(world, real)
    try:
        remote.ensure_bus(world["live"])
    except remote.BusStale as exc:
        raise AssertionError(f"launched through the symlink {link} to the declared house {real}, "
                             f"the client was refused as foreign: {exc}")
    assert len(world["spawned"]) == 1, f"the symlinked house did not spawn once: {world['spawned']}"


def test_with_no_declaration_the_spawn_proceeds_and_says_so(monkeypatch):
    from cairn.tools.scratch.scratch import scratch_dir
    mine = Path(scratch_dir("testing-b2-none-")) / "worktree"
    (mine / "cairn").mkdir(parents=True)
    remote, world = _wired(monkeypatch, client_root=mine)
    monkeypatch.setenv(_ENV, "/nonexistent/testing-b2-env-house")
    remote.ensure_bus(world["live"])
    assert len(world["spawned"]) == 1, f"with no declaration the spawn did not proceed: {world['spawned']}"
    assert [t["identity"] for t in world["troubles"]] == ["bus-client-no-house-root-declared"], (
        f"the undeclared spawn raised no trouble: {world['troubles']}")


def test_a_scratch_spawn_is_not_the_houses_to_refuse(monkeypatch):
    from cairn.tools.scratch.scratch import scratch_dir
    mine = Path(scratch_dir("testing-b2-scr-")) / "worktree"
    (mine / "cairn").mkdir(parents=True)
    remote, world = _wired(monkeypatch, client_root=mine)
    _declare(world, _checkout(world, "house"))
    remote.ensure_bus(world["live"], scratch=True)
    other = world["base"] / "scratch-home"
    other.mkdir()
    world["spawned"].clear()
    remote.ensure_bus(other)
    monkeypatch.setattr(remote, "_beside_the_manager", lambda: False)
    world["spawned"].clear()
    remote.ensure_bus(world["live"])
    assert len(world["spawned"]) == 1 and world["spawned"][0]["scratch"], (
        f"a spawn not beside the manager was refused or not scratch: {world['spawned']}")
    assert world["troubles"] == [], f"a scratch spawn raised a trouble: {world['troubles']}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
