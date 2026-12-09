"""A verb is a file this host runs, by one rule (ticket 7fe59fea247e, outline 5.4.3.4).

Measured 2026-12-08 on akienlivingroom: `cairn help` listed 'notes.txt' as a verb, because
os.access(X_OK) is true of every file on Windows, while bin/cairn.py's _argv_for refused to run any
Windows file without a shebang. So the list and the runner disagreed. Outline 5.4.3.4: platform
scripts match their platform, executable on Linux, .bat, .cmd or .ps1 on Windows.

PROVES:
  (1) cairn/tools/base/script_argv.py runs_as_verb names a verb by the host's rule. On Windows a #!
      file and a .bat, .cmd and .ps1 are verbs, and a plain text file is not. On POSIX the exec bit
      decides. windows_script_argv runs a .cmd through cmd, and the .cmd answers. Every reader
      of the rule agrees with it: shim._executables (what help lists) and bin/cairn.py _is_script
      (what the dispatcher runs) name the same verbs, and `bin/cairn help` lists a device's #!
      verb, never its plain text file, with a caller's PYTHONPATH entry still reaching python.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"7fe59fea247e": {"1": "test_a_verb_is_what_this_host_runs"}}


def test_a_verb_is_what_this_host_runs() -> None:
    # bound at call time: the hollow reading takes these names away, and the tooth must still run red
    from cairn.tools.base.script_argv import runs_as_verb, windows_script_argv
    d = scratch_dir("7fe5-verbs-")
    (d / "notes.txt").write_text("# not a script\n")
    (d / "frob").write_text("#!/bin/sh\nexit 0\n")
    (d / "missing").mkdir()
    if os.name == "nt":
        (d / "hello.cmd").write_text("@echo off\r\necho cmd-answered-7fe5\r\n")
        (d / "hello.bat").write_text("@echo off\r\n")
        (d / "hello.ps1").write_text("Write-Output 1\r\n")
        verbs = {p.name for p in d.iterdir() if runs_as_verb(p)}
        assert verbs == {"frob", "hello.cmd", "hello.bat", "hello.ps1"}, verbs
        argv = windows_script_argv(d / "hello.cmd")
        assert argv is not None and argv[1] == "/c", argv
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        assert r.returncode == 0 and "cmd-answered-7fe5" in r.stdout, (r.returncode, r.stdout, r.stderr)
        assert windows_script_argv(d / "frob") is None
        _the_launcher_lists_by_the_rule()
    else:
        (d / "frob").chmod(0o755)
        (d / "notes.txt").chmod(0o644)
        (d / "unshebanged").write_text("echo hi\n")
        (d / "unshebanged").chmod(0o755)
        verbs = {p.name for p in d.iterdir() if runs_as_verb(p)}
        assert verbs == {"frob", "unshebanged"}, verbs
    # every reader of the rule agrees with it
    from cairn.tools.base.shim import _executables
    listed = {p.name for p in _executables(d)}
    assert listed == verbs, ("shim._executables", listed, verbs)
    spec = importlib.util.spec_from_file_location("_cairn_launcher_7fe5", _REPO / "bin" / "cairn.py")
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    runs = {p.name for p in d.iterdir() if launcher._is_script(p)}
    assert runs == verbs, ("bin/cairn.py _is_script", runs, verbs)


def _the_launcher_lists_by_the_rule() -> None:
    """`bin/cairn help` over a scratch root: the #! verb is listed, the text file is not, and a
    caller's PYTHONPATH entry (a sitecustomize adding a verb key) reaches the python help runs."""
    from cairn.tools.base.script_argv import bash_script_argv
    home = scratch_dir("7fe5-help-")
    b = home / "devices" / "alpha" / "0" / "bin"
    b.mkdir(parents=True)
    (b / "frob").write_text("#!/bin/sh\n# frob turns alpha's crank\nexit 0\n")
    (b / "notes7fe5.txt").write_text("# not a verb\n")
    (home / "class").mkdir()
    (home / "nosock").mkdir()
    site = home / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(
        "from cairn.tools.base import shim\n"
        "shim.ROOT_VERB_SEMANTICS['pathkey7fe5'] = 'reached python through the caller PYTHONPATH'\n")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(HOME=str(home), CAIRN_INSTANCE_ROOT=str(home / "devices"), CAIRN_CLASS_ROOT=str(home / "class"),
               CAIRN_VENV=str(home / "venv"), CAIRN_PG_SOCKET_DIR=str(home / "nosock"), PYTHONPATH=str(site))
    r = subprocess.run([*bash_script_argv(_REPO / "bin" / "cairn"), "help"], env=env, capture_output=True,
                       text=True, timeout=180, cwd="/", stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    assert r.returncode == 0, ("help exit", r.returncode, out[-1500:])
    assert "frob" in out, ("the #! verb is not listed", out[-1500:])
    assert "notes7fe5.txt" not in out, ("a text file is listed as a verb", out[-1500:])
    assert "pathkey7fe5" in out, ("the caller's PYTHONPATH entry never reached python", out[-1500:])


def _main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a proof reports every red (Law 7)
            failed += 1
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} green")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
