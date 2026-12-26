"""Proof for ticket 810d4aabdfe5: a worktree run never lays a link inside the house checkout.

Measured 2026-12-25 on akiendelllinux: ~/.cairn/devices/cc/0/bin is a link into the house's class
bin (cairn/devices/cc/0/bin). A bin/cairn test run from wt-67edff8efd4d, whose build carried a class
verb the house did not yet have (reboot-ready), found it absent from that instance bin and laid its
link there, which put a symlink INSIDE the house checkout; the house commit 26cba557b swept it in.

  1. a wiring run from checkout B, over an instance bin that is a symlink into checkout A's class
     bin, lays no link or copy inside A, and says what it skipped;
  2. the same run over an instance bin that is a plain directory still lays the absent link
     (e36513d126cf's absent-link rule is kept), and a run from A, the checkout that bin resolves
     into, changes nothing inside A and says no skip.

Every tooth loads the real bin/cairn.py as a module and points its REPO, CLASS_ROOT and
INSTANCE_ROOT at a scratch git repo, a scratch worktree of it and a scratch instance root, then
runs main's floor step and the full walk. The guard's name is never imported, so a build without it
reds a tooth instead of crashing the run. The live instance root is never touched.

    python3 bin/proofs/test_a_worktree_run_lays_nothing_inside_the_house.py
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

PROVES = {"810d4aabdfe5": {
    "1": "test_a_worktree_run_lays_nothing_inside_another_checkout",
    "2": "test_a_plain_bin_is_still_wired_and_the_house_run_is_unchanged",
}}

_LAUNCHER = REPO / "bin" / "cairn.py"
_failures: list[str] = []


def _launcher():
    spec = importlib.util.spec_from_file_location("cairn_launcher_810d4aabdfe5", _LAUNCHER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", "-c", "user.name=proof", "-c", "user.email=proof@scratch", *args],
                   cwd=str(cwd), check=True, capture_output=True, text=True, timeout=60)


def _class_bin(checkout: Path) -> Path:
    return checkout / "cairn" / "devices" / "demo" / "0" / "bin"


def _box() -> tuple[Path, Path, Path]:
    """A scratch house A holding class verb `demo`, a linked worktree B of it that adds the class
    verb `late` (the build's new verb), and an empty instance root."""
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("worktree-run-house-")
    a = base / "A"
    cc = a / "cairn" / "devices" / "cc"
    cc.mkdir(parents=True)
    (cc / "superclaude.py").write_text("# the python launcher\n")
    verb = _class_bin(a) / "demo"
    verb.parent.mkdir(parents=True)
    verb.write_text("#!/bin/sh\necho demo\n")
    verb.chmod(0o755)
    _git("init", "-q", cwd=a)
    _git("add", "-A", cwd=a)
    _git("commit", "-q", "-m", "scratch", cwd=a)
    b = base / "B"
    _git("worktree", "add", "-q", "--detach", str(b), cwd=a)
    late = _class_bin(b) / "late"
    late.write_text("#!/bin/sh\necho late\n")
    late.chmod(0o755)
    assert (a / ".git").is_dir() and (b / ".git").is_file(), "the scratch house/worktree marks are wrong — vacuous"
    assert not (_class_bin(a) / "late").exists(), "the house already holds the late verb — vacuous"
    inst = base / "inst"
    (inst / "cairn" / "0").mkdir(parents=True)
    sc = inst / "superclaude" / "0" / "bin" / "superclaude"
    sc.parent.mkdir(parents=True)
    os.symlink(cc / "superclaude.py", sc)
    return a, b, inst


def _inst_bin(inst: Path) -> Path:
    return inst / "demo" / "0" / "bin"


def _run_from(checkout: Path, inst: Path) -> list[str]:
    """main's floor step, then the full walk, as a bin/cairn run from `checkout`; what it said."""
    mod = _launcher()
    mod.REPO = checkout
    mod.CLASS_ROOT = checkout / "cairn" / "devices"
    mod.INSTANCE_ROOT = inst
    said: list[str] = []
    mod._say = lambda msg, *a, **k: said.append(str(msg))
    if not (inst / "cairn" / "0").is_dir() or mod._wiring_gap():
        mod._wire_instances()
    mod._wire_instances()
    return said


def _listing(d: Path) -> list[str]:
    return sorted(p.name for p in d.iterdir())


def test_a_worktree_run_lays_nothing_inside_another_checkout() -> None:
    a, b, inst = _box()
    _inst_bin(inst).parent.mkdir(parents=True)
    os.symlink(_class_bin(a), _inst_bin(inst))  # the instance bin IS a link into the house
    before = _listing(_class_bin(a))
    said = _run_from(b, inst)
    after = _listing(_class_bin(a))
    assert after == before, f"the worktree run laid {sorted(set(after) - set(before))} inside the house {a}"
    skip = [s for s in said if "late" in s and str(a) in s]
    assert skip, f"the run said nothing naming the skipped verb and the house checkout: {said}"


def test_a_plain_bin_is_still_wired_and_the_house_run_is_unchanged() -> None:
    a, b, inst = _box()
    _run_from(b, inst)  # the instance bin is absent: a plain directory is made
    laid = _inst_bin(inst) / "late"
    assert not _inst_bin(inst).is_symlink(), "the plain instance bin became a link — vacuous"
    assert laid.exists() and laid.resolve() == (_class_bin(b) / "late").resolve(), \
        f"the absent late verb was not laid into the plain bin: {_listing(_inst_bin(inst))}"
    a2, _b2, inst2 = _box()
    _inst_bin(inst2).parent.mkdir(parents=True)
    os.symlink(_class_bin(a2), _inst_bin(inst2))
    before = _listing(_class_bin(a2))
    said = _run_from(a2, inst2)
    assert _listing(_class_bin(a2)) == before, f"the house's own run changed its class bin: {_listing(_class_bin(a2))}"
    assert not [s for s in said if "skipped" in s], f"the house's own run said a skip: {said}"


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
