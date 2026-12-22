#!/usr/bin/env python3
"""Proof that memory_link never writes a hook naming a linked git worktree (ticket 964e2f19c770).

Measured 2026-12-21: ~/.claude/settings.json's memory_sync SessionStart and Stop hooks named
/home/akien/dev/src/wt-5f01/cairn/cairn/devices/cc/scripts/memory_sync.py, and the worktree's
removal broke every Stop. memory_link wrote its own path; ticket 089ad920fcc5's guard covers only
the system temp root, and a worktree under ~/dev/src is not under it. The route: the floor-links
proof ran `superclaude --dry-run` with the live HOME, and superclaude runs memory_link before its
dry-run check, so whichever checkout ran that proof wrote its own path into the live hooks.

Every run is over a scratch git repo and a scratch HOME, never the live ones:
  (1) run from a linked worktree: both hooks name the MAIN checkout's memory_sync.py;
  (2) run from a linked worktree whose main checkout has no memory_sync.py: no settings.json;
  (3) run from the main checkout: both hooks name its own memory_sync.py, as before;
  (4) the floor-links proof hands superclaude a scratch HOME and USERPROFILE.

    PYTHONPATH=. python3 cairn/devices/cc/proofs/test_memory_link_names_the_main_checkout_from_a_worktree.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_SCRIPTS = _REPO / "cairn" / "devices" / "cc" / "scripts"
_FLOOR = _REPO / "cairn" / "devices" / "cc" / "proofs" / "test_a_class_verb_the_floor_links_is_executable_in_git.py"
_REL = Path("cairn") / "devices" / "cc" / "scripts"

PROVES = {"964e2f19c770": {
    "1": "test_a_worktree_names_the_main_checkouts_memory_sync",
    "2": "test_a_worktree_whose_main_lacks_memory_sync_writes_no_settings",
    "3": "test_the_main_checkout_names_its_own_memory_sync",
    "4": "test_the_floor_links_proof_gives_superclaude_a_scratch_home",
}}

FAILURES: list[str] = []
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _git(cwd: Path, *args: str) -> None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "proof", "GIT_AUTHOR_EMAIL": "proof@scratch",
           "GIT_COMMITTER_NAME": "proof", "GIT_COMMITTER_EMAIL": "proof@scratch"}
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                   env=env, stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)


def _world(s: Path) -> tuple[Path, Path]:
    """A scratch main checkout holding copies of the two scripts, and a linked worktree of it."""
    main = s / "main"
    (main / _REL).mkdir(parents=True)
    for name in ("memory_link.py", "memory_sync.py"):
        shutil.copy2(_SCRIPTS / name, main / _REL / name)
    _git(main, "init", "-q")
    _git(main, "add", "-A")
    _git(main, "commit", "-q", "-m", "scripts")
    wt = s / "wt-scratch"
    _git(main, "worktree", "add", "-q", str(wt))
    return main, wt


def _run(script: Path, home: Path, s: Path) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CAIRN_CC_MEMORY", "GIT_"))}
    # the scratch lives under the system temp root; point the transient root elsewhere so the
    # 089ad920fcc5 guard does not answer for the one under test
    env.update({"HOME": str(home), "USERPROFILE": str(home),
                "CAIRN_CC_MEMORY_TRANSIENT_ROOT": str(s / "elsewhere")})
    home.mkdir(parents=True, exist_ok=True)
    launch = s / "launch"
    launch.mkdir(exist_ok=True)
    clone = s / "clone"
    (clone / ".git").mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(script), "--clone", str(clone), str(launch)],
                       env=env, capture_output=True, text=True, timeout=60,
                       stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)
    return f"rc={r.returncode} out={r.stdout.strip()!r} err={r.stderr.strip()!r}"


def _hook_paths(home: Path) -> dict[str, list[str]]:
    settings = home / ".claude" / "settings.json"
    hooks = json.loads(settings.read_text()).get("hooks", {})
    return {ev: [x.get("command", "") for h in hooks.get(ev, []) for x in h.get("hooks", [])
                 if "memory_sync.py" in x.get("command", "")]
            for ev in ("SessionStart", "Stop")}


def _names_only(home: Path, sync: Path, said: str) -> list[str]:
    settings = home / ".claude" / "settings.json"
    if not settings.exists():
        return [f"no settings.json was written [{said}]"]
    lacks = []
    for ev, cmds in _hook_paths(home).items():
        if len(cmds) != 1 or f'"{sync.as_posix()}"' not in cmds[0]:
            lacks.append(f"{ev} hook does not name {sync.as_posix()}: {cmds}")
    return lacks


def test_a_worktree_names_the_main_checkouts_memory_sync() -> None:
    with tempfile.TemporaryDirectory(prefix="memlink-wt-") as d:
        s = Path(d).resolve()
        main, wt = _world(s)
        said = _run(wt / _REL / "memory_link.py", s / "home", s)
        lacks = _names_only(s / "home", main / _REL / "memory_sync.py", said)
    check("test_a_worktree_names_the_main_checkouts_memory_sync", not lacks, "; ".join(lacks))


def test_a_worktree_whose_main_lacks_memory_sync_writes_no_settings() -> None:
    with tempfile.TemporaryDirectory(prefix="memlink-wt-") as d:
        s = Path(d).resolve()
        main, wt = _world(s)
        (main / _REL / "memory_sync.py").unlink()
        said = _run(wt / _REL / "memory_link.py", s / "home", s)
        settings = s / "home" / ".claude" / "settings.json"
        lacks = [f"settings.json was written: {settings.read_text()[:300]} [{said}]"] \
            if settings.exists() else []
    check("test_a_worktree_whose_main_lacks_memory_sync_writes_no_settings", not lacks, "; ".join(lacks))


def test_the_main_checkout_names_its_own_memory_sync() -> None:
    with tempfile.TemporaryDirectory(prefix="memlink-wt-") as d:
        s = Path(d).resolve()
        main, _wt = _world(s)
        said = _run(main / _REL / "memory_link.py", s / "home", s)
        lacks = _names_only(s / "home", main / _REL / "memory_sync.py", said)
    check("test_the_main_checkout_names_its_own_memory_sync", not lacks, "; ".join(lacks))


def test_the_floor_links_proof_gives_superclaude_a_scratch_home() -> None:
    lacks: list[str] = []
    spec = importlib.util.spec_from_file_location("_floor_links", _FLOOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with tempfile.TemporaryDirectory(prefix="memlink-floor-") as d:
        home = Path(d).resolve()
        env = mod._env(home)
        for key in ("HOME", "USERPROFILE"):
            v = env.get(key)
            if not v or not (Path(v).resolve() == home or home in Path(v).resolve().parents):
                lacks.append(f"{key}={v!r} is not under the scratch home {home}")
    check("test_the_floor_links_proof_gives_superclaude_a_scratch_home", not lacks, "; ".join(lacks))


def main() -> int:
    os.chdir(_REPO)
    for tooth in (test_a_worktree_names_the_main_checkouts_memory_sync,
                  test_a_worktree_whose_main_lacks_memory_sync_writes_no_settings,
                  test_the_main_checkout_names_its_own_memory_sync,
                  test_the_floor_links_proof_gives_superclaude_a_scratch_home):
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            check(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
