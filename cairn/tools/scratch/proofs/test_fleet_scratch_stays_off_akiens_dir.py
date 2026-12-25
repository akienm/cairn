"""Proof for ticket d87f262cbb99: fleet scratch berths outside Akien's scratch dir, and a stray
cairn/CairnCommons copy there is named and swept once its work is done.

MEASURED 2026-12-17 on akiendelllinux: ~/.akien held 453,869 files, 451,587 of them under
~/.akien/temp, almost all CC-made build and worktree copies. The census walks ~/.akien, so
test_a_census_names_every_outside_reader took 826 s against a 300 s budget. Nothing named it.

Every tooth runs over a fixture root made by scratch_dir; none reads or moves the live ~/.akien
(the ticket's constraint). The sweep's trash is an injected recorder, so nothing is deleted.
Names are read off the module at call time, so a missing function reds its own tooth, not the
import.
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from cairn.tools.scratch import scratch  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "d87f262cbb99": {
        "1": "test_stray_checkouts_names_each_container_outermost_only",
        "2": "test_sweep_strays_moves_only_the_quiet_unheld_unregistered_ones",
        "3": "test_fleet_scratch_berths_under_the_holders_tool_state",
        "4": "test_the_probe_carries_the_strays_and_moves_nothing",
        "5": "test_outline_17_21_names_the_fleet_sessions_and_the_quiet_sweep",
        "6": "test_the_fleet_berth_sweeps_every_quiet_unheld_dir_git_or_not",
        "7": "test_making_fleet_scratch_sweeps_its_berth_and_keeps_the_new_dir",
    },
}

SCANS = ["cairn/devices/cairn/requirements/17-tools.md"]

DAY = 24 * 3600


def _checkout(container: Path, name: str, *, git_file: bool = False) -> Path:
    """A fake checkout: <container>/<name>/.git (a dir, or a file as a linked worktree has)."""
    d = container / name
    d.mkdir(parents=True, exist_ok=True)
    if git_file:
        (d / ".git").write_text("gitdir: /nowhere/.git/worktrees/fixture\n")
    else:
        (d / ".git").mkdir(exist_ok=True)
    (d / "README").write_text("fixture checkout\n")
    return d


def _age(root: Path, when: float) -> None:
    for dirpath, dirnames, filenames in os.walk(root):
        for n in dirnames + filenames:
            os.utime(Path(dirpath) / n, (when, when), follow_symlinks=False)
    os.utime(root, (when, when))


def _fixture() -> tuple[Path, dict]:
    root = scratch_dir("fixture-d87f-akien-")
    named = {
        "plain": root / "fpx" / "aaaa",                 # holds cairn/.git
        "commons": root / "tmp.Ef8" / "x",              # holds CairnCommons/.git, two deep
        "worktree": root / "wt-a3ac",                   # holds cairn with a .git FILE
        "outer": root / "nest",                         # holds cairn/.git and, deeper, another
    }
    _checkout(named["plain"], "cairn")
    _checkout(named["commons"], "CairnCommons")
    _checkout(named["worktree"], "cairn", git_file=True)
    _checkout(named["outer"], "cairn")
    _checkout(named["outer"] / "cairn" / "inner", "CairnCommons")
    _checkout(root / "nogit", "cairn").joinpath(".git").rmdir()   # a cairn dir with no .git
    (root / "akiens_script.py").write_text("print('mine')\n")       # a loose file
    (root / "archive" / "photos").mkdir(parents=True)               # a dir with no checkout
    return root, named


def test_stray_checkouts_names_each_container_outermost_only():
    root, named = _fixture()
    fn = getattr(scratch, "stray_checkouts", None)
    assert fn is not None, "scratch.stray_checkouts does not exist"
    got = {Path(p).resolve() for p in fn(root)}
    want = {p.resolve() for p in named.values()}
    assert got == want, (f"stray_checkouts named {sorted(map(str, got))}, "
                         f"want exactly the containers {sorted(map(str, want))}")
    assert (root / "nogit").resolve() not in got and (root / "archive").resolve() not in got


def test_sweep_strays_moves_only_the_quiet_unheld_unregistered_ones():
    root, named = _fixture()
    fn = getattr(scratch, "sweep_strays", None)
    assert fn is not None, "scratch.sweep_strays does not exist"
    now = time.time()
    _age(root, now - 3 * DAY)
    busy = named["commons"] / "CairnCommons" / "README"
    os.utime(busy, (now - 3600, now - 3600))            # changed an hour ago: not quiet
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                              cwd=str(named["outer"]))
    moved: list[str] = []
    try:
        out = fn(root, worktrees=[str(named["worktree"] / "cairn")],
                 trash=lambda p: moved.append(str(Path(p).resolve())), now=now)
    finally:
        holder.kill()
        holder.wait(timeout=30)
    assert moved == [str(named["plain"].resolve())], f"the sweep moved {moved}, want only {named['plain']}"
    assert [str(Path(p).resolve()) for p in out["moved"]] == moved
    left = {str(Path(p).resolve()): why for p, why in out["left"]}
    for key, why in (("commons", "24h"), ("worktree", "registered worktree"), ("outer", "process holds")):
        assert str(named[key].resolve()) in left, f"{key} stray is not named among those left: {left}"
        assert why in left[str(named[key].resolve())], f"{key} stray is left for the wrong reason: {left}"
    assert named["plain"].is_dir(), "the sweep removed a dir itself: only the trash door may move one"
    assert (root / "akiens_script.py").is_file() and (root / "archive").is_dir()


def test_fleet_scratch_berths_under_the_holders_tool_state():
    fn = getattr(scratch, "fleet_scratch", None)
    assert fn is not None, "scratch.fleet_scratch does not exist"
    home = scratch_dir("fixture-d87f-home-")
    got = fn("fixture-job", home=home)
    want = home / ".cairn" / "devices" / "cc" / "0" / "tools" / "scratch" / "0" / "work" / "fixture-job"
    assert Path(got) == want and Path(got).is_dir(), f"fleet_scratch gave {got}, want a created {want}"
    assert ".akien" not in Path(got).parts
    root_fn = getattr(scratch, "fleet_scratch_root", None)
    assert root_fn is not None, "scratch.fleet_scratch_root does not exist"
    assert root_fn() == scratch.account_home() / ".cairn" / "devices" / "cc" / "0" / "tools" / "scratch" / "0" / "work"


def _probe():
    path = REPO / "cairn" / "tools" / "scratch" / "probes" / "fleet_scratch_stays_off_akiens_dir.py"
    assert path.is_file(), f"the probe {path} does not exist"
    spec = importlib.util.spec_from_file_location("fixture_d87f_probe", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_probe_carries_the_strays_and_moves_nothing():
    mod = _probe()
    root, named = _fixture()
    mod.AKIEN_DIR = lambda: root
    ctx: dict = {}
    assert mod._trigger(None, ctx), "a stray stands and the probe does not fire"
    carried = mod._carry(ctx)
    got = {Path(p).resolve() for p in carried["strays"]}
    assert got == {p.resolve() for p in named.values()}, f"the probe carried {carried}"
    assert all(p.is_dir() for p in named.values()), "the probe moved a stray: it has no authority"
    empty = scratch_dir("fixture-d87f-clean-")
    mod.AKIEN_DIR = lambda: empty
    ctx = {}
    assert not mod._trigger(None, ctx), "no stray stands and the probe fires"
    assert mod._carry(ctx)["strays"] == []
    assert mod.PROBE is not None


def test_outline_17_21_names_the_fleet_sessions_and_the_quiet_sweep():
    text = (REPO / "cairn" / "devices" / "cairn" / "requirements" / "17-tools.md").read_text()
    m = re.search(r"^- 17\.21 (.*?)(?=^- 17\.22 )", text, re.S | re.M)
    assert m, "outline 17.21 is not found"
    line = " ".join(m.group(1).split())
    assert "fleet sessions" in line, f"17.21 does not name the fleet sessions as users: {line!r}"
    assert re.search(r"24 ?h", line), f"17.21 does not say what the door leaves is swept after 24h quiet: {line!r}"


def _berth_fixture() -> tuple[Path, Path, dict]:
    """A scratch home whose fleet berth holds, aged three days: a bench tree with no .git (as the
    m00b9* trees of 12-22 were), a cairn checkout, a dir changed an hour ago, a dir a process holds,
    a dir holding a registered worktree, and a loose file."""
    home = scratch_dir("fixture-d87f-berth-")
    berth = home / ".cairn" / "devices" / "cc" / "0" / "tools" / "scratch" / "0" / "work"
    named = {k: berth / k for k in ("bench", "checkout", "busy", "held", "registered")}
    (named["bench"] / "c-trees" / "equal-now-1").mkdir(parents=True)
    (named["bench"] / "c-trees" / "equal-now-1" / "out.json").write_text("{}\n")
    _checkout(named["checkout"], "cairn")
    (named["busy"] / "planted-now-2").mkdir(parents=True)
    (named["held"] / "x").mkdir(parents=True)
    _checkout(named["registered"], "cairn", git_file=True)
    (berth / "loose.txt").write_text("a loose file\n")
    now = time.time()
    _age(berth, now - 3 * DAY)
    os.utime(named["busy"] / "planted-now-2", (now - 3600, now - 3600))
    return home, berth, named


def test_the_fleet_berth_sweeps_every_quiet_unheld_dir_git_or_not():
    fn = getattr(scratch, "sweep_fleet_scratch", None)
    assert fn is not None, "scratch.sweep_fleet_scratch does not exist"
    home, berth, named = _berth_fixture()
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                              cwd=str(named["held"] / "x"))
    moved: list[str] = []
    try:
        out = fn(home, worktrees=[str(named["registered"] / "cairn")],
                 trash=lambda p: moved.append(str(Path(p).resolve())), now=time.time())
    finally:
        holder.kill()
        holder.wait(timeout=30)
    want = sorted(str(named[k].resolve()) for k in ("bench", "checkout"))
    assert sorted(moved) == want, f"the fleet sweep moved {moved}, want exactly {want} (a bench tree with no .git is swept too)"
    assert sorted(str(Path(p).resolve()) for p in out["moved"]) == want
    left = {str(Path(p).resolve()): why for p, why in out["left"]}
    for key, why in (("busy", "24h"), ("held", "process holds"), ("registered", "registered worktree")):
        assert str(named[key].resolve()) in left, f"{key} is not named among those left: {left}"
        assert why in left[str(named[key].resolve())], f"{key} is left for the wrong reason: {left}"
    assert (berth / "loose.txt").is_file(), "a loose file in the berth was touched"
    assert all(named[k].is_dir() for k in named), "the sweep removed a dir itself: only the trash door may move one"


def test_making_fleet_scratch_sweeps_its_berth_and_keeps_the_new_dir():
    assert getattr(scratch, "sweep_fleet_scratch", None) is not None, "scratch.sweep_fleet_scratch does not exist"
    home, berth, named = _berth_fixture()
    old_dir = berth / "job-old"
    old_dir.mkdir()
    _age(old_dir, time.time() - 3 * DAY)
    moved: list[str] = []
    saved = scratch._trash, scratch._registered_worktrees
    scratch._trash = lambda p: moved.append(str(Path(p).resolve()))
    scratch._registered_worktrees = lambda: [str(named["registered"] / "cairn")]
    try:
        got = scratch.fleet_scratch("job-old", home=home)
    finally:
        scratch._trash, scratch._registered_worktrees = saved
    assert Path(got) == old_dir and Path(got).is_dir(), f"fleet_scratch gave {got}, want {old_dir} standing"
    assert str(old_dir.resolve()) not in moved, "fleet_scratch swept the very dir it returns"
    assert str(named["bench"].resolve()) in moved, f"making fleet scratch did not sweep the quiet bench tree: moved {moved}"

    import contextlib
    import io

    def refuse(p):
        raise OSError("fixture trash refuses")
    err = io.StringIO()
    scratch._trash = refuse
    scratch._registered_worktrees = lambda: []
    try:
        with contextlib.redirect_stderr(err):
            got = scratch.fleet_scratch("job-new", home=home)
    finally:
        scratch._trash, scratch._registered_worktrees = saved
    assert Path(got) == berth / "job-new" and Path(got).is_dir(), "a failed sweep cost the caller its dir"
    assert "fixture trash refuses" in err.getvalue(), f"a failed sweep was silent on stderr: {err.getvalue()!r}"


if __name__ == "__main__":
    fails = 0
    for name in [n for ns in PROVES.values() for n in ns.values()]:
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except AssertionError as exc:
            fails += 1
            print(f"  FAIL  {name}: {exc}")
    sys.exit(1 if fails else 0)
