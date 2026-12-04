"""Proof for ticket dade8be3433f — a sieve run at the crossing gate's root reads the whole repo.

The gate (transitions.inspect_build) inspects a component at root=comp_dir.parent, component=
comp_dir.name: machines/ticket is judged at census root <repo>/cairn/machines. Measured 2026-12-03:
_repo_of took that narrow root for the repo, and three sieves read green there without reading
anything. encapsulation_holds scored 1.0 on six components that score 0.0 at root=cairn (12 breaches
between them), class_verbs_are_executable never reached git on a device row, and no_iou_stands
looked for a .git under cairn/machines and so found no tracked files.

Each tooth builds a scratch git repo (a cairn/ package beside a .git), plants one red, and runs the
sieve with the gate's root shape: census root = the component's parent, row dir = its bare name.

1. a cross-device import planted under cairn/machines/m reds encapsulation_holds on row m at root
   cairn/machines, and the gate root charges exactly what root=cairn charges;
2. a class verb held at git mode 100644 under cairn/devices/x/0/bin/ reds class_verbs_are_executable
   on row x at root cairn/devices — beside a cairn/devices/cairn/ device, which holds a cairn/ child
   and must not be taken for the repo;
3. the word planted in a tracked file under cairn/machines/m reds no_iou_stands on row m at root
   cairn/machines.

Every fixture is a scratch_dir (swept at exit); nothing reads or writes the live repo.

Run bare:  PYTHONPATH=. python3 cairn/devices/codemother/machines/build_inspector/proofs/test_a_gate_root_reads_the_whole_repo.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402  the fixture door; swept at exit


class _Late:
    """Resolve the subject at call time, so `cairn test --hollow` reads red teeth, not UNRAN."""

    def __init__(self, module):
        self._module = module

    def __getattr__(self, name):
        import importlib
        return getattr(importlib.import_module(self._module), name)


_inspector = _Late("cairn.devices.codemother.machines.build_inspector.inspector")

PROVES = {
    "dade8be3433f": {
        "1": "encapsulation_reads_the_repo_at_the_gate_root",
        "2": "class_verbs_reads_git_at_the_gate_root",
        "3": "no_iou_reads_tracked_files_at_the_gate_root",
    },
}

PASS = 0
FAIL = 0
BREACH = "from cairn.devices.d import internal\n"
WORD = "I" + "OU"   # spelled apart: this file is not on the sieve's allow list


def _tooth(name, fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {name}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {name}")


def _charter() -> str:
    return json.dumps({"what": "a testing fixture component", "why": "a testing fixture component"})


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)


def _repo(prefix: str, files: dict[str, str], modes: dict[str, str] | None = None) -> Path:
    """A scratch git repo holding a cairn/ package; every file is added to the index.
    ``modes`` maps path -> '644' | '755', set in the INDEX (Windows has no exec bit)."""
    root = Path(scratch_dir(prefix))
    _git(root, "init", "-q")
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    _git(root, "add", "-A")
    for rel, mode in (modes or {}).items():
        _git(root, "update-index", f"--chmod={'+x' if mode == '755' else '-x'}", rel)
    return root


def _clear() -> None:
    for cache in ("_BREACH_CACHE", "_CENSUS_DIRS", "_IOU_CACHE"):
        getattr(_inspector, cache).clear()


def _at_gate(sieve, comp_dir: Path) -> list[dict]:
    """The gate's root shape: census root comp_dir.parent, row dir comp_dir.name."""
    _clear()
    row = {"component": comp_dir.name, "dir": comp_dir.name}
    return getattr(_inspector, sieve)(row, comp_dir)


def _at_cairn(sieve, repo: Path, rel: str) -> list[dict]:
    """The census root <repo>/cairn, row dir repo-relative under it."""
    _clear()
    row = {"component": rel.rsplit("/", 1)[-1], "dir": rel}
    return getattr(_inspector, sieve)(row, repo / "cairn" / rel)


def _package() -> dict[str, str]:
    return {"cairn/devices/d/intention+why.json": _charter(),
            "cairn/devices/d/internal.py": "X = 1\n",
            "cairn/machines/m/intention+why.json": _charter()}


def encapsulation_reads_the_repo_at_the_gate_root():
    repo = _repo("testing-gate-root-encapsulation-", {**_package(), "cairn/machines/m/m.py": BREACH})
    gate = _at_gate("encapsulation_holds", repo / "cairn" / "machines" / "m")
    hits = [f for f in gate if "cairn/machines/m/m.py" in json.dumps(f, default=str)]
    assert hits, f"the cross-device import in m.py did not red on row m at the gate root: {gate}"
    wide = _at_cairn("encapsulation_holds", repo, "machines/m")
    about = lambda fs: sorted(f.get("about", "") for f in fs)  # noqa: E731
    assert about(gate) == about(wide), \
        f"the gate root charges {about(gate)}, root=cairn charges {about(wide)}"


def class_verbs_reads_git_at_the_gate_root():
    repo = _repo("testing-gate-root-class-verbs-",
                 {"cairn/devices/x/intention+why.json": _charter(),
                  "cairn/devices/x/0/bin/v": "#!/bin/sh\n",
                  "cairn/devices/cairn/intention+why.json": _charter()},
                 modes={"cairn/devices/x/0/bin/v": "644"})
    gate = _at_gate("class_verbs_are_executable", repo / "cairn" / "devices" / "x")
    hits = [f for f in gate if "cairn/devices/x/0/bin/v" in json.dumps(f, default=str)
            and "100644" in json.dumps(f, default=str)]
    assert hits, f"the 100644 class verb did not red on row x at the gate root: {gate}"


def no_iou_reads_tracked_files_at_the_gate_root():
    repo = _repo("testing-gate-root-no-iou-",
                 {**_package(), "cairn/machines/m/m.py": f"x = 1\n# an {WORD} resting here\n"})
    gate = _at_gate("no_iou_stands", repo / "cairn" / "machines" / "m")
    hits = [f for f in gate if "cairn/machines/m/m.py" in json.dumps(f, default=str)]
    assert hits, f"the planted word in m.py did not red on row m at the gate root: {gate}"


def main() -> int:
    print("a sieve run at the crossing gate's root reads the whole repo (ticket dade8be3433f)")
    for name, fn in (("encapsulation_reads_the_repo_at_the_gate_root", encapsulation_reads_the_repo_at_the_gate_root),
                     ("class_verbs_reads_git_at_the_gate_root", class_verbs_reads_git_at_the_gate_root),
                     ("no_iou_reads_tracked_files_at_the_gate_root", no_iou_reads_tracked_files_at_the_gate_root)):
        _tooth(name, fn)
    print(f"{'GREEN' if not FAIL else 'RED'} — {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
