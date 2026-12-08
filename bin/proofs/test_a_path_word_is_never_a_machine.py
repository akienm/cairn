"""Proof for ticket 58e8885efb2f: a launcher word that is a path is never a machine.

Measured 2026-12-08 on akiendelllinux: tester/proofs/test_cli.py reds 2 teeth over main with
"bus_client: no shim answers to 'test'". The machine walk (1e62c1529f4c, outline 5.4.3.2) joins each
word under ``<level>/machines/``; an absolute path replaces that whole prefix, so ``cairn test /some/dir``
stepped into /some/dir as a machine and sent the words to a bus named 'test'. ``..`` names the level's
own parent, a directory too.

  1. an absolute path to a directory is an argument, not a machine: ``cairn <device>.1 /abs/dir`` runs
     the instance's own verb with the path, and the bus mouth is never reached;
  2. a directory a caller names never runs a script from its bin/: ``cairn <device>.1 /abs/dir go``
     runs the instance's own verb, and /abs/dir/bin/go does not run;
  3. ``.`` and ``..`` are arguments, not machines: ``cairn <device>.1 ..`` runs the instance's own verb.

Every tooth runs bin/cairn as a subprocess over a scratch CAIRN_INSTANCE_ROOT and CAIRN_CLASS_ROOT
from the scratch door; the bus mouth is a stub named by CAIRN_BUS_MOUTH (as the 1e62 proof does).

    bin/cairn test bin/proofs/test_a_path_word_is_never_a_machine.py   # exit 0 = green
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
CAIRN = REPO / "bin" / "cairn"
DEV = "testing-pw-device"

PROVES = {
    "58e8885efb2f": {
        "1": "an_absolute_directory_is_an_argument",
        "2": "a_named_directorys_bin_never_runs",
        "3": "dot_names_are_arguments",
    },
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
        self.root = scratch_dir("pw-inst-")
        self.cls = scratch_dir("pw-class-")
        self.named = scratch_dir("pw-named-")
        _stub(self.root / DEV / "1" / "bin" / DEV, 'echo "self:$*"')
        (self.cls / DEV / "machines" / "m" / "bin").mkdir(parents=True)
        _stub(self.named / "bin" / "go", 'echo "hijacked:$*"; exit 9')
        self.log = self.root / "mouth.argv"
        self.mouth = self.root / "mouth"
        _stub(self.mouth, f'printf "%s\\n" "$@" > "{self.log}"; echo "mouth answered"; exit 7')

    def cairn(self, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "CAIRN_INSTANCE_ROOT": str(self.root), "CAIRN_CLASS_ROOT": str(self.cls),
               "CAIRN_BUS_MOUTH": str(self.mouth)}
        return subprocess.run([*bash_script_argv(CAIRN), *args], capture_output=True, text=True, env=env, timeout=120)

    def mouth_argv(self) -> list[str] | None:
        return self.log.read_text().splitlines() if self.log.exists() else None


def an_absolute_directory_is_an_argument() -> None:
    w = _World()
    d = str(w.named.resolve())
    r = w.cairn(f"{DEV}.1", d)
    _check("an_absolute_directory_is_an_argument",
           r.returncode == 0 and r.stdout == f"self:{d}\n" and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def a_named_directorys_bin_never_runs() -> None:
    w = _World()
    d = str(w.named.resolve())
    r = w.cairn(f"{DEV}.1", d, "go")
    _check("a_named_directorys_bin_never_runs",
           r.returncode == 0 and r.stdout == f"self:{d} go\n" and "hijacked" not in r.stdout + r.stderr
           and not w.log.exists(),
           f"rc={r.returncode} out={r.stdout!r} err={r.stderr[-400:]!r} mouth={w.mouth_argv()!r}")


def dot_names_are_arguments() -> None:
    bad = []
    for word in ("..", "."):
        w = _World()
        q = w.cairn(f"{DEV}.1", word)
        if q.returncode != 0 or q.stdout != f"self:{word}\n" or w.log.exists():
            bad.append(f"{word}: rc={q.returncode} out={q.stdout!r} err={q.stderr[-300:]!r} mouth={w.mouth_argv()!r}")
    _check("dot_names_are_arguments", not bad, "; ".join(bad))


def main() -> int:
    for fn in (an_absolute_directory_is_an_argument, a_named_directorys_bin_never_runs, dot_names_are_arguments):
        fn()
    if FAILURES:
        print(f"RED: {len(FAILURES)} tooth/teeth failed: {FAILURES}")
        return 1
    print("GREEN: every tooth passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
