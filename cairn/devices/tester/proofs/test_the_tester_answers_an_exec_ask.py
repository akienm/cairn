#!/usr/bin/env python3
"""Proof for ticket 21f9628872da: the tester answers an ``exec`` ask on its bus face.

WHAT THIS DEFENDS. `cairn test --exec` is the one sealed door for a bare command (2c9eeab2da87),
but it was reachable only as a CLI, so a hand on another box had no way to ask the tester for a
sealed run through its public interface, the bus (RULE 1). The verb ``exec`` takes
``{"command": <str>, "timeout"?: <int>}``. It runs that one door as a child with its output
captured and replies the record in the shape codemother's verdict.run_instrument already keeps:
{command, exit, timed_out, timeout_s, seconds, tail}, plus seal_refused when the seal could not
be confirmed. Nothing else runs in that case.

THE CLAIM, clause by clause of the ticket's falsifier:
  (1) ``exec`` is in the tester's declared verbs, and an ask of a passing command replies exit 0
      with the record's keys;
  (2) an ask of a failing command replies that command's own exit and its output tail;
  (3) on a box whose seal cannot be confirmed (no bwrap on PATH and no inherited seal marker) the
      reply carries the ``cairn test --exec: refused`` line in seal_refused, exit 2, and the marker
      file the command would write does not exist;
  (4) an ask with no command, or with a non-string one, is refused by name and runs nothing.

Tooth 3 is physics, not a monkeypatch: the handler forks the real door, so the proof runs the
handler in a child whose PATH is a link farm of the parent's PATH minus ``bwrap`` and whose env
carries no seal marker. Teeth 1 and 2 need a seal that can be confirmed, so they skip by name on
a box with neither bwrap nor an inherited seal.

    bin/cairn test cairn/devices/tester/proofs/test_the_tester_answers_an_exec_ask.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROOF_TIMEOUT_S = 600

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"21f9628872da": {
    "1": "test_exec_is_a_verb_and_a_passing_command_replies_the_whole_record",
    "2": "test_a_failing_command_replies_its_own_exit_and_tail",
    "3": "test_an_unconfirmable_seal_replies_the_refusal_and_runs_nothing",
    "4": "test_an_ask_with_no_command_or_a_non_string_one_is_refused_by_name",
}}

_KEYS = {"command", "exit", "timed_out", "timeout_s", "seconds", "tail"}


def _ask(body: dict) -> dict:
    from cairn.devices.tester.device import TesterDevice
    verbs = TesterDevice().declared_verbs()
    return verbs["exec"]({"id": "proof-ask", "sender": "proof_fixture", "verb": "exec",
                          "body": body})


def _seal_reachable() -> str:
    """"" when this box can confirm a seal for the child door; else the skip reason."""
    from cairn.devices.tester.isolation import bwrap_available, inside_an_instance_seal
    if inside_an_instance_seal():
        return ""
    ok, why = bwrap_available()
    return "" if ok else f"SKIP: no seal can be confirmed on this box ({why})"


def test_exec_is_a_verb_and_a_passing_command_replies_the_whole_record():
    from cairn.devices.tester.device import TesterDevice
    assert "exec" in TesterDevice().declared_verbs(), "the tester declares no exec verb"
    skip = _seal_reachable()
    if skip:
        print(skip)
        return
    got = _ask({"command": "echo exec-proof-fixture-passed", "timeout": 120})
    assert _KEYS <= set(got), f"the reply lacks {_KEYS - set(got)}: {got}"
    assert got["exit"] == 0, f"a passing command replied exit {got['exit']}: {got}"
    assert got["command"] == "echo exec-proof-fixture-passed", got
    assert got["timed_out"] is False and got["timeout_s"] == 120, got
    assert "exec-proof-fixture-passed" in got["tail"], f"the tail lost the output: {got}"
    assert "seal_refused" not in got, got


def test_a_failing_command_replies_its_own_exit_and_tail():
    skip = _seal_reachable()
    if skip:
        print(skip)
        return
    got = _ask({"command": "echo exec-proof-fixture-failed; exit 5", "timeout": 120})
    assert got.get("exit") == 5, f"a command that exits 5 replied {got.get('exit')}: {got}"
    assert "exec-proof-fixture-failed" in got.get("tail", ""), got
    assert "seal_refused" not in got and "refused" not in got, f"a failing run read as a refusal: {got}"


_CHILD = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from cairn.devices.tester.device import TesterDevice
got = TesterDevice().declared_verbs()["exec"](
    {"id": "proof-ask", "sender": "proof_fixture", "verb": "exec",
     "body": {"command": "touch " + sys.argv[2], "timeout": 60}})
print("REPLY " + json.dumps(got))
'''


def _path_without_bwrap(farm: Path) -> str:
    """A PATH of one directory linking every executable the parent's PATH reaches, but bwrap."""
    farm.mkdir(parents=True, exist_ok=True)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d or not os.path.isdir(d):
            continue
        for name in os.listdir(d):
            if name == "bwrap" or (farm / name).exists():
                continue
            src = os.path.join(d, name)
            if os.path.isfile(src) and os.access(src, os.X_OK):
                os.symlink(src, farm / name)
    return str(farm)


def test_an_unconfirmable_seal_replies_the_refusal_and_runs_nothing():
    from cairn.devices.tester.isolation import INSTANCE_SEAL_MARKER, SEAL_MARKER
    base = Path(scratch_dir("tester_exec_ask_proof_fixture_"))
    mark = base / "ran"
    path = _path_without_bwrap(base / "bin")
    env = {k: v for k, v in os.environ.items() if k not in (INSTANCE_SEAL_MARKER, SEAL_MARKER)}
    env.update(PATH=path, PYTHONPATH=str(_REPO_ROOT))
    try:
        assert shutil.which("bwrap", path=path) is None, "the link farm still reaches bwrap"
        r = subprocess.run([sys.executable, "-c", _CHILD, str(_REPO_ROOT), str(mark)],
                           capture_output=True, text=True, timeout=300, cwd=str(_REPO_ROOT), env=env)
        line = [ln for ln in r.stdout.splitlines() if ln.startswith("REPLY ")]
        assert line, f"the handler replied nothing: rc {r.returncode} {r.stderr[-600:]}"
        got = json.loads(line[-1][len("REPLY "):])
        assert got.get("exit") == 2, f"an unconfirmable seal replied exit {got.get('exit')}: {got}"
        assert str(got.get("seal_refused", "")).startswith("cairn test --exec: refused"), got
        assert not mark.exists(), "the command ran though the seal could not be confirmed"
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_an_ask_with_no_command_or_a_non_string_one_is_refused_by_name():
    base = Path(scratch_dir("tester_exec_ask_proof_fixture_"))
    mark = base / "ran"
    try:
        for body in ({}, {"command": ""}, {"command": ["touch", str(mark)]}, {"command": 7}):
            got = _ask(body)
            assert "refused" in got and "command" in got["refused"], \
                f"{body!r} was not refused naming the command: {got}"
            assert "exit" not in got, f"{body!r} ran: {got}"
        assert not mark.exists(), "a refused ask ran its command"
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main() -> int:
    failed = 0
    for name in PROVES["21f9628872da"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['21f9628872da']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
