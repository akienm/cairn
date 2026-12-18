"""Proof: the hollow's cause tells a tooth that failed from a tooth its proof never named (ticket 99b45158b389).

MEASURED 2026-12-06 on 67e4fe740c19: ``cairn test --hollow`` reported teeth_not_green
[test_it_declares_every_file_it_reads_as_text, test_it_reads_only_its_own_component] with the cause
"the tooth ran at HEAD and its assertion failed". The same proof ran rc=0 with both teeth passing.
test_codemother.py's runner printed only FAIL lines, so the tester saw the two names nowhere.

Each tooth drives ``measure()`` over a scratch two-commit repo and a scratch commons, wired the
way test_hollow.py wires its fixture. The tester is injected: its ``run_proof`` hands back the
record a real run would have made for the proof's printed output (``teeth_green``, ``teeth_red``,
``returncode``). That record is what the hollow reads, so the teeth measure hollow.py alone (RULE 1).
The proof declares two teeth for the fixture ticket and one for another ticket.
  (1) the runner prints only the other ticket's green tooth and exits 0, and the fixture's teeth
      pass unprinted: each lost tooth's cause is "not named in the proof's output at HEAD (exit 0)",
      and never "its assertion failed";
  (2) the runner prints a fixture tooth red: that tooth's cause is "the tooth ran at HEAD and its
      assertion failed", as before;
  (3) the runner prints no tooth at all: the 2026-09-10 cause stands (never reached a check).

    bin/cairn test cairn/devices/tester/proofs/test_the_hollow_names_a_tooth_its_proof_never_printed.py
"""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "99b45158b389": {
        "1": "test_a_passing_tooth_its_runner_never_printed_is_named_unprinted",
        "2": "test_a_tooth_printed_red_still_reads_ran_and_failed",
        "3": "test_a_proof_that_printed_nothing_keeps_its_cause",
    },
}

FIXTURE = "f1x7u2e00099"
_PROOF = "proofs/test_fixture.py"
_TEETH = ("test_value_is_two", "test_value_is_positive")
_RAN_FAILED = "the tooth ran at HEAD and its assertion failed"
_UNPRINTED = "not named in the proof's output at HEAD (exit 0)"

_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_value_is_two", "2": "test_value_is_positive"},
          "0ther0ticket": {"1": "test_another_tickets_tooth"}}
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import subject

def test_value_is_two():
    return subject.VALUE == 2

def test_value_is_positive():
    return subject.VALUE > 0

def test_another_tickets_tooth():
    return True
''' % FIXTURE


class _Printed:
    """A tester whose run is the record of what the proof printed: the same record every run,
    for whatever revert the hollow is reading."""

    def __init__(self, green: list[str], red: list[str], rc: int | None, tail: str = "") -> None:
        self.ev = {"teeth_green": green, "teeth_red": red, "not_run_teeth": [], "returncode": rc,
                   "stderr_tail": tail, "conditions": {"timeout": 60}}

    def run_proof(self, proof_path, *, sink: str, caller=None, timeout: int = 120,
                  isolation: str = "none", **kw) -> dict:
        return {"evidence": dict(self.ev)}


def _git(repo: Path, *args: str, env=None) -> None:
    from cairn.tools.scratch.scratch import git_env
    subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True,
                   env=env or git_env())


def _world() -> tuple[Path, Path, Path]:
    """Repo, commons and berths root for the fixture ticket: two commits, the decompose berth
    that names the build's files, and the BUILDME crossing naming the proof."""
    from cairn.tools.scratch.scratch import git_env, scratch_dir
    tmp = scratch_dir("cairn-hollow-unprinted-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    (repo / "proofs").mkdir(parents=True)
    (commons / "tickets").mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "subject.py").write_text("VALUE = 1\n")
    (repo / _PROOF).write_text(_PROOF_SRC)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "before the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    (repo / "subject.py").write_text("VALUE = 2\n")
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"})
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose", "sub_problems": [
        {"what": "the build", "kind": "build", "writes_to": ["subject.py", _PROOF]}]}), encoding="utf-8")
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": _PROOF}]}, indent=2), encoding="utf-8")
    return repo, commons, berths


def _refusal(tester: _Printed) -> dict:
    """The HollowUnmeasurable detail for the fixture's proof, parsed from the refusal."""
    hollow = importlib.import_module("cairn.devices.tester.hollow")
    repo, commons, berths = _world()
    try:
        f = hollow.measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths,
                           timeout=60, tester=tester)
    except hollow.HollowUnmeasurable as why:
        text = str(why)
        assert "{" in text, f"the refusal carries no detail: {text}"
        detail = json.loads(text[text.index("{"):])
        assert _PROOF in detail, f"the refusal does not name {_PROOF}: {text}"
        return detail[_PROOF]
    raise AssertionError(f"a baseline with the declared teeth not green was measured instead of refused: {f}")


def test_a_passing_tooth_its_runner_never_printed_is_named_unprinted():
    d = _refusal(_Printed(green=["test_another_tickets_tooth"], red=[], rc=0))
    causes = d.get("causes") or {}
    assert sorted(d.get("teeth_not_green") or []) == sorted(_TEETH), d
    for t in _TEETH:
        assert _UNPRINTED in causes.get(t, ""), f"{t}: want '{_UNPRINTED}', got {causes.get(t)!r} in {d}"
    assert "its assertion failed" not in json.dumps(d), f"an unprinted passing tooth is called failed: {d}"
    print(f"    unprinted: {causes}")


def test_a_tooth_printed_red_still_reads_ran_and_failed():
    d = _refusal(_Printed(green=["test_another_tickets_tooth", "test_value_is_positive"],
                          red=["test_value_is_two"], rc=1))
    causes = d.get("causes") or {}
    assert d.get("teeth_not_green") == ["test_value_is_two"], d
    assert causes.get("test_value_is_two") == _RAN_FAILED, f"want {_RAN_FAILED!r}, got {d}"
    print(f"    printed red: {causes}")


def test_a_proof_that_printed_nothing_keeps_its_cause():
    d = _refusal(_Printed(green=[], red=[], rc=1, tail="ImportError: no module named subject"))
    assert "never reached a check" in d.get("cause", ""), f"the 2026-09-10 cause is gone: {d}"
    assert d.get("teeth_that_ran_at_all") == 0, d
    print(f"    printed nothing: {d.get('cause')}")


def main() -> int:
    failed = 0
    for name in PROVES["99b45158b389"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {str(exc)[:500]}")
    print("GREEN" if not failed else f"RED ({failed} failed)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
