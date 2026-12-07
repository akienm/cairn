"""Proof for ticket 9376fc60cdcf "the house venv is never repointed by another checkout".

MEASURED 2026-12-06 on akiendelllinux (~/.cairn/logs/boot, 20261206.195050): a bare bin/cairn run
from a worktree with a scratch CAIRN_INSTANCE_ROOT exec'd bootstrap_first_run.sh; verify said IMPORT
ROOT POINTS ELSEWHERE and apply pip-installed the WORKTREE into the real ~/.cairn/venv, so the live
bus and every launcher imported the worktree's code. The house root becomes a declared fact with one
writer (floor.py declare): house_root.json in recovery's instance-space names the checkout that owns a
venv, and a launcher from any other checkout verifies against it and never repoints it.

  1. test_a_foreign_launcher_verifies_against_the_declared_house: a declaration names checkout H for
     the venv; floor.py from checkout F verifies the floor up when ``import cairn`` lands under H;
  2. test_a_foreign_apply_refuses_and_runs_no_pip: apply from F returns foreign-checkout, runs no pip
     and leaves the declaration's bytes as they were;
  3. test_a_full_checkout_on_the_default_venv_applies_and_declares: no declaration, a full checkout,
     the default ~/.cairn/venv: apply installs it and declares it the house;
  4. test_the_declare_door_refuses_a_worktree_and_moves_only_when_told: declare refuses a linked
     worktree, writes from a full checkout, refuses another root without --move, moves with it, and
     --auto never replaces a standing declaration;
  5. test_a_symlinked_checkout_counts_as_the_house: one clone reached through a symlink and through
     its target is one house, whichever spelling the declaration or the launcher holds (akienasus:
     ~/dev/src/cairn -> /home/akien/cairn); apply proceeds and verify is up;
  6. test_the_bash_mirror_refuses_a_foreign_apply_and_verifies_the_house: bootstrap.sh, sourced with
     a foreign CAIRN_REPO_ROOT, refuses apply with no pip and verifies the house's floor up (posix).

floor._run is replaced by a fake that answers the import probes and records every pip call, so no
venv is built and nothing is installed; HOME is a scratch directory, so the real declaration and the
real venv are never read or written.

    bin/cairn test cairn/devices/recovery/proofs/test_the_house_venv_is_never_repointed_by_another_checkout.py
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"9376fc60cdcf": {
    "1": "test_a_foreign_launcher_verifies_against_the_declared_house",
    "2": "test_a_foreign_apply_refuses_and_runs_no_pip",
    "3": "test_a_full_checkout_on_the_default_venv_applies_and_declares",
    "4": "test_the_declare_door_refuses_a_worktree_and_moves_only_when_told",
    "5": "test_a_symlinked_checkout_counts_as_the_house",
    "6": "test_the_bash_mirror_refuses_a_foreign_apply_and_verifies_the_house",
}}

_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket 1cabffbba003
BOOTSTRAP = _REPO / "cairn/devices/recovery/bootstrap.sh"


def _floor():
    return importlib.import_module("cairn.devices.recovery.floor")


def _checkout(base: Path, name: str, worktree: bool = False) -> Path:
    """A checkout the floor can be launched from: a full one keeps .git as a directory, a linked
    worktree as a file."""
    root = base / name
    (root / "cairn").mkdir(parents=True)
    (root / "cairn" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='testing-h'\n", encoding="utf-8")
    if worktree:
        (root / ".git").write_text("gitdir: /nowhere/testing-h\n", encoding="utf-8")
    else:
        (root / ".git").mkdir()
    return root


def _venv(floor, venv: Path) -> Path:
    d = floor.venv_bin_dir(venv)
    d.mkdir(parents=True, exist_ok=True)
    for name in ("python3", "python.exe", "python3.exe"):
        (d / name).write_text("", encoding="utf-8")
    if d.name == "Scripts":
        (venv / "bin").mkdir(exist_ok=True)
        (venv / "bin" / "python3.exe").write_text("", encoding="utf-8")
    (venv / "pyvenv.cfg").write_text("home = testing-h\n", encoding="utf-8")
    return venv


def _wired(monkeypatch, *, root: Path, imports_from: Path, venv: Path | None):
    """Scratch HOME, floor._ROOT = ``root``, ``import cairn`` answering under ``imports_from``.
    ``venv`` None: the default HOME/.cairn/venv. Returns (floor, pips, home)."""
    from cairn.tools.scratch.scratch import scratch_dir
    floor = _floor()
    home = Path(scratch_dir("testing-h-home-"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if venv is None:
        monkeypatch.delenv("CAIRN_VENV", raising=False)
        _venv(floor, home / ".cairn" / "venv")
    else:
        monkeypatch.setenv("CAIRN_VENV", str(venv))
        _venv(floor, venv)
    pips: list = []

    def run(args, cwd=None, env=None, timeout=900, stdin=None):
        a = [str(x) for x in args]
        said = " ".join(a)
        if "pip" in a and "install" in a:
            pips.append(a)
            return 0, ""
        if "import cairn" in said:
            return 0, str(imports_from / "cairn" / "__init__.py")
        if "psycopg2" in said:
            return 0, "2.9.testing-h"
        if a[-1] == "-V":
            return 0, "Python 3.testing-h"
        return 0, "testing-h"

    monkeypatch.setattr(floor, "_run", run)
    monkeypatch.setattr(floor, "_ROOT", root)
    return floor, pips, home


def _declare_file(floor, root: Path, venv: Path) -> bytes:
    f = floor.house_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"root": str(root), "venv": str(venv), "at": "testing-h"}) + "\n",
                 encoding="utf-8")
    return f.read_bytes()


def _base() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return Path(scratch_dir("testing-h-trees-")).resolve()


def test_a_foreign_launcher_verifies_against_the_declared_house(monkeypatch):
    base = _base()
    house, foreign = _checkout(base, "house"), _checkout(base, "foreign", worktree=True)
    venv = base / "venv"
    floor, pips, _ = _wired(monkeypatch, root=foreign, imports_from=house, venv=venv)
    _declare_file(floor, house, venv)
    got = floor.verify()
    assert got == [], f"a foreign launcher did not verify the declared house's floor up: {got}"


def test_a_foreign_apply_refuses_and_runs_no_pip(monkeypatch):
    base = _base()
    house, foreign = _checkout(base, "house"), _checkout(base, "foreign", worktree=True)
    venv = base / "venv"
    floor, pips, _ = _wired(monkeypatch, root=foreign, imports_from=foreign, venv=venv)
    before = _declare_file(floor, house, venv)
    got = floor.apply()
    assert pips == [], f"a foreign apply pip-installed into the house venv: {pips}"
    assert [f["code"] for f in got] == ["foreign-checkout"], f"the foreign apply did not refuse: {got}"
    assert str(house) in got[0]["text"] and "CAIRN_VENV=" in got[0]["text"], got[0]["text"]
    assert floor.house_file().read_bytes() == before, "the foreign apply changed the declaration"


def test_a_full_checkout_on_the_default_venv_applies_and_declares(monkeypatch):
    base = _base()
    house = _checkout(base, "house")
    floor, pips, home = _wired(monkeypatch, root=house, imports_from=house, venv=None)
    assert not floor.house_file().exists(), "testing-h: a declaration stood before the apply"
    got = floor.apply()
    assert got == [], f"the full checkout's apply left findings: {got}"
    assert len(pips) == 1 and pips[0][-1] == str(house), f"the apply did not install the checkout: {pips}"
    d = json.loads(floor.house_file().read_text(encoding="utf-8"))
    assert Path(d["root"]) == house.resolve(), f"the apply declared {d['root']}, not {house}"
    assert Path(d["venv"]) == (home / ".cairn" / "venv").resolve(), f"the declaration names {d['venv']}"


def test_the_declare_door_refuses_a_worktree_and_moves_only_when_told(monkeypatch):
    base = _base()
    house, other = _checkout(base, "house"), _checkout(base, "other")
    tree = _checkout(base, "tree", worktree=True)
    floor, _, _ = _wired(monkeypatch, root=tree, imports_from=tree, venv=None)
    out = floor.declare()
    assert not out["declared"] and not floor.house_file().exists(), f"a worktree declared itself: {out}"
    monkeypatch.setattr(floor, "_ROOT", house)
    out = floor.declare()
    assert out["declared"] is True, f"a full checkout could not declare: {out}"
    monkeypatch.setattr(floor, "_ROOT", other)
    before = floor.house_file().read_bytes()
    for kw in ({}, {"auto": True}, {"auto": True, "move": True}):
        out = floor.declare(**kw)
        assert not out["declared"], f"declare{kw} replaced the house without --move: {out}"
        assert floor.house_file().read_bytes() == before, f"declare{kw} changed the declaration"
    out = floor.declare(move=True)
    d = json.loads(floor.house_file().read_text(encoding="utf-8"))
    assert out["declared"] and Path(d["root"]) == other.resolve(), f"--move did not move the house: {out}"


def test_a_symlinked_checkout_counts_as_the_house(monkeypatch):
    base = _base()
    real = _checkout(base, "house")
    link = base / "link"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f"UNMEASURED: this host lays no directory symlink ({e})")
    venv = base / "venv"
    for declared, launcher in ((link, real), (real, link)):
        floor, pips, _ = _wired(monkeypatch, root=launcher, imports_from=real, venv=venv)
        _declare_file(floor, declared, venv)
        got = floor.apply()
        assert [f["code"] for f in got if f["code"] == "foreign-checkout"] == [], (
            f"declared {declared}, launched from {launcher}: the same clone was refused as foreign: {got}")
        assert len(pips) == 1, f"declared {declared}, launched from {launcher}: no install ran: {pips}"
        assert floor.verify() == [], f"declared {declared}, launched from {launcher}: verify not up"


def test_the_bash_mirror_refuses_a_foreign_apply_and_verifies_the_house():
    if os.name == "nt":
        pytest.skip("UNMEASURED: the bash mirror's tooth runs on a posix host")
    from cairn.tools.scratch.scratch import scratch_dir
    base = Path(scratch_dir("testing-h-bash-")).resolve()
    house, foreign = _checkout(base, "house"), _checkout(base, "foreign", worktree=True)
    home, venv, log = base / "home", base / "venv", base / "python.log"
    (venv / "bin").mkdir(parents=True)
    py = venv / "bin" / "python3"
    py.write_text(f"""#!/bin/sh
echo "$*" >> "{log}"
case "$*" in
  *"import cairn"*) echo "{house}/cairn/__init__.py" ;;
  *psycopg2*) echo 2.9.testing-h ;;
esac
exit 0
""", encoding="utf-8")
    py.chmod(0o755)
    # planted where recovery's reader names it, so a bash spelling that drifts from the tool reds here
    from cairn.devices.recovery.tools.house_root.house_root import house_file
    f = house_file(home / ".cairn")
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"root": str(house), "venv": str(venv)}) + "\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "CAIRN_LOGGER_SOURCED")}
    env.update(HOME=str(home), CAIRN_VENV=str(venv), CAIRN_BOOT_LOG=str(base / "boot"))
    script = (f'source "{BOOTSTRAP}" >/dev/null 2>&1; CAIRN_REPO_ROOT="{foreign}"; '
              'cairn_bootstrap_verify; echo "verify=$?"; cairn_bootstrap_apply; echo "apply=$?"; '
              'printf "finding: %s\\n" "${CAIRN_BOOTSTRAP_FINDINGS[@]}"')
    r = subprocess.run([_BASH, "-c", script], capture_output=True, text=True, env=env, timeout=120)
    said = r.stdout + r.stderr
    assert "verify=0" in said, f"the bash verify did not measure the house's floor up: {said}"
    assert "apply=1" in said and "FOREIGN CHECKOUT" in said, f"the bash apply did not refuse: {said}"
    calls = log.read_text(encoding="utf-8") if log.exists() else ""
    assert "install" not in calls, f"the bash apply ran pip into the house venv: {calls}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
