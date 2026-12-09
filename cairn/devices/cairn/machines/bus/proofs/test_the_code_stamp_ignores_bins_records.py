"""Teeth for ticket 4c9145093099 — the bus's code stamp reads bin's code, not bin's records.

MEASURED 2026-12-09: the live bus stopped as stale twice (07:01:42Z, 07:02:38Z) after commits
that changed only records under bin (a seal under bin/validations, bin/state.json), because
``code_stamp`` counted every regular file under ``bin``. A stale stamp ends the bus, so a
crossing or a seal on bin ended the live bus with no code changed.

Every tooth runs over scratch roots of its own: a ``cairn/`` and a ``bin/`` laid out like the
repo's, every file set to one old mtime, then one file touched newer with ``os.utime``. No bus
is started and no live file is touched.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_the_code_stamp_ignores_bins_records.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.cairn.machines.bus.server import code_stamp  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "4c9145093099": {
        "1": "a_touched_bin_record_leaves_the_stamp_unchanged",
        "2": "a_touched_script_moves_the_stamp",
    },
}

OLD, NEW = 1_000_000_000.0, 1_000_100_000.0
FILES = ("cairn/x/mod.py", "cairn/x/notes.json", "bin/cairn", "bin/cairn.py", "bin/cmd/artifact",
         "bin/history.json", "bin/state.json", "bin/intention+why.json", "bin/validations/x.json")
RECORDS = ("bin/history.json", "bin/state.json", "bin/intention+why.json", "bin/validations/x.json")
SCRIPTS = ("bin/cairn.py", "bin/cmd/artifact", "cairn/x/mod.py")
FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:600]}")
    if not ok:
        FAILURES.append(name)


def _root() -> Path:
    root = scratch_dir("code_stamp")
    for rel in FILES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n")
        os.utime(p, (OLD, OLD))
    return root


def _moved(rel: str) -> tuple[float, float]:
    root = _root()
    before = code_stamp(root=root)
    os.utime(root / rel, (NEW, NEW))
    return before, code_stamp(root=root)


def tooth_1() -> None:
    name = PROVES["4c9145093099"]["1"]
    try:
        got = {rel: _moved(rel) for rel in RECORDS}
        moved = [rel for rel, (b, a) in got.items() if a != b]
        check(name, not moved and all(b == OLD for b, _ in got.values()),
              f"records that moved the stamp: {moved}; stamps {got}")
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_2() -> None:
    name = PROVES["4c9145093099"]["2"]
    try:
        got = {rel: _moved(rel) for rel in SCRIPTS}
        still = [rel for rel, (b, a) in got.items() if not (b == OLD and a == NEW)]
        check(name, not still, f"scripts that did not move the stamp: {still}; stamps {got}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    tooth_1()
    tooth_2()
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
