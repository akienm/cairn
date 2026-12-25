"""A hollow reports each run as it goes, with what its copy cost (ticket 3b1b9f8272eb).

Measured 2026-12-23: f942a413f26d's hollow ran 11:29-16:13 with hollow.log empty until it
returned. The log went through print, block-buffered under nohup, and only per subject; the
per-proof instance-space copy had never been timed. Three teeth, one per outcome:

  1. a run_proof record carries evidence.snapshot_s: the copy's seconds when one was made,
     0.0 when the outer swap was reused;
  2. hollow.measure logs a planned line before its first run, then one line per proof run,
     the count never above the plan;
  3. cairn test --hollow's lines reach a redirected file as each is written.

The hollow fixture is test_hollow.py's scratch world, borrowed by path, never copied.
"""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

PROOF_TIMEOUT_S = 240

from cairn.devices.tester import device as _device  # noqa: E402
from cairn.devices.tester.isolation import INDETERMINATE, Seal  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "3b1b9f8272eb": {
        "1": "test_a_run_record_carries_what_its_instance_copy_cost",
        "2": "test_a_hollow_logs_its_plan_then_one_line_per_proof_run",
        "3": "test_the_hollow_verbs_lines_reach_a_redirected_file_as_written",
    },
}


def _borrow_hollow_world():
    path = Path(__file__).resolve().parent / "test_hollow.py"
    spec = importlib.util.spec_from_file_location("_borrowed_test_hollow", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tiny_proof() -> Path:
    d = scratch_dir("cairn-3b1b-proof-")
    p = d / "test_tiny.py"
    p.write_text("def test_tiny():\n    return True\n\nif __name__ == '__main__':\n"
                 "    print('PASS test_tiny')\n", encoding="utf-8")
    return p


def _run_with(*, inherited: bool) -> dict:
    """One real run_proof, its seal primitives stood in: a copy that takes 0.3s, or an outer
    swap reused. The seal reads INDETERMINATE either way, so the tiny subject runs unwrapped."""
    saved = {k: getattr(_device, k) for k in
             ("bwrap_available", "inside_an_instance_seal", "snapshot_instance_space",
              "check_instance_seal")}

    def slow_copy():
        time.sleep(0.3)
        d = scratch_dir("cairn-3b1b-swap-") / "swap"
        d.mkdir()
        return str(d)

    try:
        _device.bwrap_available = lambda: (True, "")
        _device.inside_an_instance_seal = lambda: inherited
        _device.snapshot_instance_space = slow_copy
        _device.check_instance_seal = lambda *a, **k: Seal(INDETERMINATE, "3b1b fixture")
        return _device.TesterDevice().run_proof(_tiny_proof(), sink="none",
                                                caller="3b1b proof", timeout=60)
    finally:
        for k, v in saved.items():
            setattr(_device, k, v)


def test_a_run_record_carries_what_its_instance_copy_cost():
    copied = _run_with(inherited=False)["evidence"]
    reused = _run_with(inherited=True)["evidence"]
    assert isinstance(copied.get("snapshot_s"), float), copied.get("snapshot_s")
    assert copied["snapshot_s"] >= 0.3, copied["snapshot_s"]
    assert reused.get("snapshot_s") == 0.0, reused.get("snapshot_s")
    # beside wall_s, never instead of it
    assert "wall_s" in copied and "wall_s" in reused, (sorted(copied), sorted(reused))
    return True


def test_a_hollow_logs_its_plan_then_one_line_per_proof_run():
    h = _borrow_hollow_world()
    tmp = scratch_dir("cairn-3b1b-hollow-")
    repo, commons = h._fixture(tmp)
    stand_in = h._stand_in(repo)
    real = stand_in.run_proof

    def timed(*a, **kw):
        record = real(*a, **kw)
        record["evidence"].update({"wall_s": 1.25, "snapshot_s": 0.5})
        return record

    stand_in.run_proof = timed
    lines: list[str] = []
    h.measure(h.FIXTURE, repo_root=repo, commons=commons, berths_root=h._berths_root(tmp),
              timeout=60, tester=stand_in, log=lines.append)
    calls = len(stand_in.calls)
    assert calls >= 2, calls
    assert lines and lines[0].startswith("planned: at most "), lines[:2]
    planned = int(re.match(r"planned: at most (\d+) runs", lines[0]).group(1))
    run_lines = [ln for ln in lines if ln.startswith("run ")]
    assert len(run_lines) == calls, (len(run_lines), calls, run_lines)
    pat = re.compile(r"run (\d+)/<=(\d+) (\S+): (\d+) green (\d+) red rc=(\S+) "
                     r"wall 1\.25s copy 0\.5s$")
    for i, ln in enumerate(run_lines, 1):
        m = pat.match(ln)
        assert m, ln
        assert int(m.group(1)) == i and int(m.group(2)) == planned, ln
        assert m.group(3) == "proofs/test_fixture.py", ln
    assert calls <= planned, (calls, planned)
    # the plan is logged before the first run, and each run line follows its own run
    assert lines.index(run_lines[0]) > 0
    return True


_CHILD = r"""
import sys, argparse
sys.path.insert(0, sys.argv[1])
out = sys.argv[2]
import cairn.devices.tester.hollow as hollow
from cairn.devices.tester import cli

def stub(ticket, *, log, **kw):
    log("first line of the hollow")
    with open(out, encoding="utf-8") as f:
        seen = f.read()
    raise hollow.HollowUnmeasurable("SEEN=" + repr(seen))

hollow.measure = stub
ns = argparse.Namespace(hollow="000000000000", seal=False, quiet=False, timeout=1,
                        proof=None, revert_patch=None)
sys.exit(cli._hollow_run(ns))
"""


def test_the_hollow_verbs_lines_reach_a_redirected_file_as_written():
    d = scratch_dir("cairn-3b1b-redirect-")
    out = d / "hollow.log"
    with open(out, "w", encoding="utf-8") as f:
        proc = subprocess.run([sys.executable, "-c", _CHILD, str(_REPO_ROOT), str(out)],
                              stdout=f, stderr=subprocess.PIPE, text=True, timeout=120,
                              env={k: v for k, v in os.environ.items() if k != "PYTHONUNBUFFERED"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr[-800:])
    m = re.search(r"SEEN=(.*)", proc.stderr)
    assert m, proc.stderr[-800:]
    # the line was in the file while measure still ran, not only after it returned
    assert "first line of the hollow" in m.group(1), m.group(1)
    return True


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
