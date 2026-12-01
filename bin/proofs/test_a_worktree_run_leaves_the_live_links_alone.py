"""Proof for ticket e36513d126cf: a bin/cairn run from a worktree leaves the live instance's links alone.

Measured 2026-11-23, 2026-11-30 20:34 and 23:41 on akiendelllinux (n=3): a bin/cairn run from a
linked worktree repointed the live instance links (superclaude and the class verbs, 14 and 15 of
them) into that worktree. main's floor step reads a superclaude link into any other checkout as
stale, so _wire_instances fires and _wire_link repoints every link to the running checkout.

  1. a run from checkout B (a linked worktree) over an instance root whose superclaude and
     class-verb links point into checkout A of the same repo leaves every link pointing into A;
  2. the same run over an instance root with a link absent lays that link;
  3. a link that dangles, or points at the bash superclaude, is repointed as today;
  4. a run from the house (the checkout whose .git is a directory) over links into another
     checkout of the same repo repoints them to the house.

Every tooth loads the real bin/cairn.py as a module and points its REPO, CLASS_ROOT and
INSTANCE_ROOT at a scratch git repo, a scratch worktree of it and a scratch instance root, then
runs main's floor step and the full walk. The live instance root is never touched.

    python3 bin/proofs/test_a_worktree_run_leaves_the_live_links_alone.py
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROOF_TIMEOUT_S = 240

PROVES = {"e36513d126cf": {
    "1": "test_a_worktree_run_leaves_links_into_the_house",
    "2": "test_a_worktree_run_lays_an_absent_link",
    "3": "test_a_dangling_or_bash_link_is_repointed",
    "4": "test_a_house_run_repoints_links_into_a_worktree",
}}

_LAUNCHER = REPO / "bin" / "cairn.py"
_failures: list[str] = []


def _launcher():
    spec = importlib.util.spec_from_file_location("cairn_launcher_e36513d126cf", _LAUNCHER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", "-c", "user.name=proof", "-c", "user.email=proof@scratch", *args],
                   cwd=str(cwd), check=True, capture_output=True, text=True, timeout=60)


def _box() -> tuple[Path, Path, Path]:
    """A scratch house A (a git repo), a linked worktree B of it, and an empty instance root."""
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("worktree-run-links-")
    a = base / "A"
    cc = a / "cairn" / "devices" / "cc"
    cc.mkdir(parents=True)
    (cc / "superclaude.py").write_text("# the python launcher\n")
    (cc / "superclaude").write_text("#!/bin/sh\n# the bash launcher\n")
    verb = a / "cairn" / "devices" / "demo" / "0" / "bin" / "demo"
    verb.parent.mkdir(parents=True)
    verb.write_text("#!/bin/sh\necho demo\n")
    for f in (cc / "superclaude", verb):
        f.chmod(0o755)
    _git("init", "-q", cwd=a)
    _git("add", "-A", cwd=a)
    _git("commit", "-q", "-m", "scratch", cwd=a)
    b = base / "B"
    _git("worktree", "add", "-q", "--detach", str(b), cwd=a)
    assert (a / ".git").is_dir() and (b / ".git").is_file(), "the scratch house/worktree marks are wrong — vacuous"
    inst = base / "inst"
    (inst / "cairn" / "0").mkdir(parents=True)
    return a, b, inst


def _sc(root: Path) -> Path:
    return root / "superclaude" / "0" / "bin" / "superclaude"


def _demo(root: Path) -> Path:
    return root / "demo" / "0" / "bin" / "demo"


def _src_sc(checkout: Path) -> Path:
    return checkout / "cairn" / "devices" / "cc" / "superclaude.py"


def _src_demo(checkout: Path) -> Path:
    return checkout / "cairn" / "devices" / "demo" / "0" / "bin" / "demo"


def _link(at: Path, to: Path) -> None:
    at.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(to, at)


def _run_from(checkout: Path, inst: Path) -> None:
    """main's floor step, then the full walk, as a bin/cairn run from `checkout`."""
    mod = _launcher()
    mod.REPO = checkout
    mod.CLASS_ROOT = checkout / "cairn" / "devices"
    mod.INSTANCE_ROOT = inst
    if not (inst / "cairn" / "0").is_dir() or mod._wiring_gap():
        mod._wire_instances()
    mod._wire_instances()


def _into(link: Path, checkout: Path) -> bool:
    try:
        return link.resolve().is_relative_to(checkout.resolve())
    except OSError:
        return False


def test_a_worktree_run_leaves_links_into_the_house() -> None:
    a, b, inst = _box()
    _link(_sc(inst), _src_sc(a))
    _link(_demo(inst), _src_demo(a))
    _run_from(b, inst)
    assert _into(_sc(inst), a), f"superclaude moved to {_sc(inst).resolve()}"
    assert _into(_demo(inst), a), f"the class verb moved to {_demo(inst).resolve()}"


def test_a_worktree_run_lays_an_absent_link() -> None:
    a, b, inst = _box()
    _link(_sc(inst), _src_sc(a))
    _run_from(b, inst)
    assert _demo(inst).exists(), "the absent class verb was not laid"
    assert _demo(inst).resolve() == _src_demo(b).resolve(), f"laid at {_demo(inst).resolve()}"
    assert _into(_sc(inst), a), f"superclaude moved to {_sc(inst).resolve()}"


def test_a_dangling_or_bash_link_is_repointed() -> None:
    a, b, inst = _box()
    _link(_sc(inst), a / "cairn" / "devices" / "cc" / "superclaude")
    _link(_demo(inst), a.parent / "gone" / "demo")
    _run_from(b, inst)
    assert _sc(inst).resolve() == _src_sc(b).resolve(), f"superclaude left at {_sc(inst).resolve()}"
    assert _demo(inst).resolve() == _src_demo(b).resolve(), f"the dangling verb left at {_demo(inst).resolve()}"


def test_a_house_run_repoints_links_into_a_worktree() -> None:
    a, b, inst = _box()
    _link(_sc(inst), _src_sc(b))
    _link(_demo(inst), _src_demo(b))
    _run_from(a, inst)
    assert _sc(inst).resolve() == _src_sc(a).resolve(), f"superclaude left at {_sc(inst).resolve()}"
    assert _demo(inst).resolve() == _src_demo(a).resolve(), f"the class verb left at {_demo(inst).resolve()}"


def main() -> int:
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  PASS  {name}")
            except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
                print(f"  FAIL  {name}  — {type(exc).__name__}: {exc}")
                _failures.append(name)
    print("\nGREEN" if not _failures else f"\nRED — {len(_failures)} failure(s)")
    return 1 if _failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
