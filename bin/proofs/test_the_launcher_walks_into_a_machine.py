"""Proof for ticket 1e62c1529f4c — the launcher walks into a machine and runs a word from its bin.

Outline 5.4.3.2: the launcher, at each level, asks "is the next word a machine here? Step into it and take
the next word", so `cairn foo bar baz` runs baz from machine bar's bin/. Measured 2026-11-24: bin/cairn.py
had no machine lookup; after the device it checked only the class bin and the instance bin. A machine's
bus is its device instance (5.5.3.10, 2.3.2.1), so a word that is no script at a machine level goes to the
device's bus mouth with the machine words first (answer on open-6d493bcba02a), and the walk runs for every
instance (answer on open-173fc582ea64).

Teeth, one per falsifier clause:

  1. `cairn <device> m go a b` runs <device>/machines/m/bin/go with argv a b, its exit code the command's;
  2. `cairn <device> m n go a` runs <device>/machines/m/machines/n/bin/go with argv a;
  3. `cairn <device> m nope x` reaches the bus mouth with argv [<device>, m, nope, x], and no machine-bin
     script runs;
  4. a first word naming no machine still reaches the device class bin and the bus mouth as before, and
     bin/proofs/test_the_launcher_reads_the_bin_beside_the_code.py passes unchanged;
  5. `cairn <device>.1 m go a` runs the same machine script with argv a;
  6. a word naming both a script in a level's bin/ and a machine at that level runs the script (FIXME 1,
     measured 2026-12-08: `cairn codemother retire --tooth ...` answered "no such verb 'retire'", because the
     walk stepped into codemother/machines/retire/ and sent the flags to the bus; retire is the fixture).

Every tooth runs bin/cairn as a subprocess over a scratch CAIRN_INSTANCE_ROOT and a scratch
CAIRN_CLASS_ROOT from the scratch door; the bus mouth is a stub named by CAIRN_BUS_MOUTH.

    bin/cairn test bin/proofs/test_the_launcher_walks_into_a_machine.py   # exit 0 = green
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from cairn.tools.base.script_argv import bash_script_argv  # noqa: E402

# Ticket e6930d1fd92b: every tooth spawns bin/cairn; 142s wall on Windows, 30s on Linux.
PROOF_TIMEOUT_S = 300
CAIRN = REPO / "bin" / "cairn"
DEV = "testing-mw-device"
STANDING = ["bin/proofs/test_the_launcher_reads_the_bin_beside_the_code.py"]

PROVES = {
    "1e62c1529f4c": {
        "1": "a_machine_word_runs_its_bin",
        "2": "a_nested_machine_word_runs_its_bin",
        "3": "a_machine_word_with_no_script_goes_to_the_device_bus",
        "4": "a_word_naming_no_machine_is_unchanged",
        "5": "the_walk_runs_for_every_instance",
        "6": "a_bin_script_outranks_a_machine_of_its_name",
    },
    "e6930d1fd92b": {"1": "the_proof_declares_a_budget_over_its_windows_wall"},
}

FAILURES: list[str] = []


def _check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}", flush=True)
    if not ok:
        if detail:
            print(f"        {detail[:1400]}", flush=True)
        FAILURES.append(name)


def _stub(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/usr/bin/env bash\n" + body + "\n")
    path.chmod(0o755)


class _World:
    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.root = scratch_dir("1e62-inst-")
        self.cls = scratch_dir("1e62-class-")
        for n in ("0", "1"):
            _stub(self.root / DEV / n / "bin" / DEV, 'echo "self:$*"')
        _stub(self.cls / DEV / "bin" / "wave", 'echo "class-wave:$*"')
        _stub(self.cls / DEV / "machines" / "m" / "bin" / "go", 'echo "m-go:$*"; exit 4')
        _stub(self.cls / DEV / "machines" / "m" / "machines" / "n" / "bin" / "go", 'echo "n-go:$*"')
        # codemother's shape (FIXME 1): bin/retire beside machines/retire/, which has no bin/ of its own
        _stub(self.cls / DEV / "bin" / "retire", 'echo "class-retire:$*"')
        (self.cls / DEV / "machines" / "retire").mkdir(parents=True, exist_ok=True)
        (self.cls / DEV / "machines" / "retire" / "retire.py").write_text("")
        self.log = self.root / "mouth.argv"
        self.mouth = self.root / "mouth"
        _stub(self.mouth, f'printf "%s\\n" "$@" > "{self.log}"; echo "mouth answered"; exit 7')

    def cairn(self, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "CAIRN_INSTANCE_ROOT": str(self.root), "CAIRN_CLASS_ROOT": str(self.cls),
               "CAIRN_BUS_MOUTH": str(self.mouth)}
        return subprocess.run([*bash_script_argv(CAIRN), *args], capture_output=True, text=True, env=env, timeout=120)

    def mouth_argv(self) -> list[str] | None:
        return self.log.read_text().splitlines() if self.log.exists() else None


def a_machine_word_runs_its_bin() -> None:
    w = _World()
    r = w.cairn(DEV, "m", "go", "a", "b")
    _check("a_machine_word_runs_its_bin",
           r.returncode == 4 and r.stdout == "m-go:a b\n" and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def a_nested_machine_word_runs_its_bin() -> None:
    w = _World()
    r = w.cairn(DEV, "m", "n", "go", "a")
    _check("a_nested_machine_word_runs_its_bin",
           r.returncode == 0 and r.stdout == "n-go:a\n" and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def a_machine_word_with_no_script_goes_to_the_device_bus() -> None:
    w = _World()
    r = w.cairn(DEV, "m", "nope", "x")
    _check("a_machine_word_with_no_script_goes_to_the_device_bus",
           w.mouth_argv() == [DEV, "m", "nope", "x"] and r.returncode == 7 and r.stdout == "mouth answered\n",
           f"argv={w.mouth_argv()!r} rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r}")


def a_word_naming_no_machine_is_unchanged() -> None:
    w = _World()
    r = w.cairn(DEV, "wave", "z")
    b = _World()
    q = b.cairn(DEV, "zork", "Two Words")
    bad = []
    for p in STANDING:
        s = subprocess.run([sys.executable, str(REPO / p)], cwd=REPO, capture_output=True, text=True, timeout=600)
        if s.returncode != 0:
            bad.append(f"{p}: rc={s.returncode} {s.stdout[-600:]}")
    _check("a_word_naming_no_machine_is_unchanged",
           r.returncode == 0 and r.stdout == "class-wave:z\n" and not w.log.exists()
           and b.mouth_argv() == [DEV, "zork", "Two Words"] and q.returncode == 7 and not bad,
           f"wave rc={r.returncode} out={r.stdout!r}; bus argv={b.mouth_argv()!r} rc={q.returncode}; standing={bad}")


def the_walk_runs_for_every_instance() -> None:
    w = _World()
    r = w.cairn(f"{DEV}.1", "m", "go", "a")
    _check("the_walk_runs_for_every_instance",
           r.returncode == 4 and r.stdout == "m-go:a\n" and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def a_bin_script_outranks_a_machine_of_its_name() -> None:
    w = _World()
    r = w.cairn(DEV, "retire", "--tooth", "p.py::t", "--ticket", "abc")
    _check("a_bin_script_outranks_a_machine_of_its_name",
           r.returncode == 0 and r.stdout == "class-retire:--tooth p.py::t --ticket abc\n" and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def the_proof_declares_a_budget_over_its_windows_wall() -> None:
    # Ticket e6930d1fd92b: 142s wall on akienlivingroom (30s on Linux) is past the tester's 120s
    # default, where a Windows run times out unran; the declared budget is what the tester reads.
    budget = globals().get("PROOF_TIMEOUT_S")
    _check("the_proof_declares_a_budget_over_its_windows_wall",
           isinstance(budget, int) and budget >= 240, f"PROOF_TIMEOUT_S={budget!r}")


def main() -> int:
    for fn in (a_machine_word_runs_its_bin, a_nested_machine_word_runs_its_bin,
               a_machine_word_with_no_script_goes_to_the_device_bus, a_word_naming_no_machine_is_unchanged,
               the_walk_runs_for_every_instance, a_bin_script_outranks_a_machine_of_its_name,
               the_proof_declares_a_budget_over_its_windows_wall):
        fn()
    if FAILURES:
        print(f"RED: {len(FAILURES)} tooth/teeth failed: {FAILURES}")
        return 1
    print("GREEN: every tooth passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
