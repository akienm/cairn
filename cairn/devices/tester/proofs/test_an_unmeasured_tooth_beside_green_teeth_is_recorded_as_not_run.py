"""Teeth for ticket efb88a9daec5 — a tooth this host cannot run is recorded as not run even when its
neighbours are green.

MEASURED 2026-12-28 on akienasus (Linux): 364704f371dd's hollow refused with "no reversion reading can be
attributed to a file". Its proof exits 0 with 2 green teeth and one 'UNMEASURED  <tooth>: not a Windows box'
line. ``unmeasured_only`` returns {} once any tooth is green and ``unran_only`` reads only FAIL lines, so the
record's not_run_teeth was empty and the hollow took the tooth for one that ran and was not green. Outline
9.4.8.1: a tooth this host cannot run reads not-run, never red.

Every tooth runs the REAL tester. The UNMEASURED line is printed by the fixture, so the teeth run on any host.

    bin/cairn test cairn/devices/tester/proofs/test_an_unmeasured_tooth_beside_green_teeth_is_recorded_as_not_run.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 300

PROVES = {"efb88a9daec5": {
    "1": "test_an_unmeasured_tooth_beside_green_teeth_is_named_not_run",
    "2": "test_the_hollow_drops_the_unmeasured_tooth_and_measures_the_revert",
    "3": "test_a_real_fail_and_an_all_unmeasured_run_read_as_before",
}}

FIXTURE = "f1x7efb88a9d"
_UNMEASURED = "print('  UNMEASURED  tooth_c: not a Windows box: a console window is a Windows thing')\n"

_HOLLOW_PROOF = '''\
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PROVES = {"%s": {"1": "test_a", "2": "test_b"}}

def test_a():
    from subject import VALUE
    return VALUE == 2

if __name__ == "__main__":
    ok = test_a()
    print("ok test_a" if ok else "FAIL test_a: the subject is not the build's")
    print("  UNMEASURED  test_b: not a Windows box")
    raise SystemExit(0 if ok else 1)
''' % FIXTURE


def _run(body: str) -> dict:
    """The record the tester gives a stub proof with this body, sealing nothing."""
    from cairn.devices.tester.device import TesterDevice
    from cairn.tools.scratch.scratch import scratch_dir
    proof = scratch_dir("testing-efb88a9daec5-") / "proofs" / "test_hostbound.py"
    proof.parent.mkdir(parents=True)
    proof.write_text(body, encoding="utf-8")
    return TesterDevice().run_proof(proof, sink="none", caller="efb88a9daec5 clause", isolation="none",
                                    scratch_sweep={"dropped": 0, "tables": []})


def test_an_unmeasured_tooth_beside_green_teeth_is_named_not_run():
    got = _run("print('  ok   tooth_a')\nprint('  ok   tooth_b')\n" + _UNMEASURED)
    ev = got["evidence"]
    assert got["verdict"] == "green", f"the run read {got['verdict']!r}"
    assert ev.get("not_run_teeth") == ["tooth_c"], f"not_run_teeth reads {ev.get('not_run_teeth')!r}"
    assert set(ev["teeth_green"]) == {"tooth_a", "tooth_b"}, ev["teeth_green"]
    assert "owed_teeth" not in ev, ev["owed_teeth"]
    both = _run("print('  ok   tooth_a')\nprint('  ok   tooth_c')\n" + _UNMEASURED)["evidence"]
    assert "not_run_teeth" not in both, f"a tooth that also ran green is named {both['not_run_teeth']!r}"


def test_the_hollow_drops_the_unmeasured_tooth_and_measures_the_revert():
    from cairn.devices.tester.hollow import measure
    from cairn.tools.scratch.scratch import git_env, scratch_dir
    tmp = scratch_dir("cairn-hollowunmeasured-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets"):
        d.mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}

    def commit(day: str, message: str):
        when = f"2020-01-{day}T00:00:00"
        for args in (("add", "-A"), ("commit", "-qm", message)):
            subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True,
                           env={**env, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when})

    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], capture_output=True, check=True, env=env)
    (repo / "subject.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "proofs" / "test_fixture.py").write_text(_HOLLOW_PROOF, encoding="utf-8")
    commit("01", "before the build")
    (repo / "subject.py").write_text("VALUE = 2\n", encoding="utf-8")
    commit("03", f"{FIXTURE}: the build")
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose", "sub_problems": [
        {"what": "the build", "kind": "build", "writes_to": ["subject.py"]}]}), encoding="utf-8")
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}), encoding="utf-8")
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}), encoding="utf-8")
    # THE REAL RUNNER, ON PURPOSE (ticket bd1e927fdec8): the record under test is the one it writes.
    f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60)
    assert f["measured"] == {"subject.py": ["test_a"]}, (f["measured"], f["reasons"])
    assert f["hollow_not_run"] == {"proofs/test_fixture.py": ["test_b"]}, f.get("hollow_not_run")
    assert f["verdict"] == "green", f["reasons"]


def test_a_real_fail_and_an_all_unmeasured_run_read_as_before():
    red = _run("print('  ok   tooth_a')\nprint('  FAIL tooth_b: it broke')\n" + _UNMEASURED
               + "raise SystemExit(1)\n")
    assert red["verdict"] == "red" and "not_run_teeth" not in red["evidence"], red["evidence"].get("not_run_teeth")
    owed = _run(_UNMEASURED)
    assert owed["verdict"] == "owed" and set(owed["evidence"]["owed_teeth"]) == {"tooth_c"}, owed["verdict"]
    assert "not_run_teeth" not in owed["evidence"], owed["evidence"]["not_run_teeth"]


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
