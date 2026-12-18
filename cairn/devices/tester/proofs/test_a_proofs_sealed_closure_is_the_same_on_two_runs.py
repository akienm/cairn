"""A proof sealed twice on an unchanged tree records the same closure (ticket 71ff46bd8f47).

Outline 9.4.2.3.7.2, Q#342. MEASURED 2026-12-18: base test_a_bare_call_is_a_shim_hook sealed with a
15-file or a 22-file closure on an unchanged tree. The 22 came from one extra process that loaded
codemother's build_inspector. The sandbox copies live ~/.cairn, its copied
``devices/cairn/0/scheduler/last_fired.json`` included, and the run's own cairn device serves its
schedule on the beat: when an entry was due by the wall clock and a beat fell inside the run, the
entry fired inside the sandbox and its process joined the reach. Reproduced the same day by making
test-tier-hourly due in the snapshot (one run in two fired; the other's 20 s held no beat).

  (1) a pristine snapshot whose live last_fired makes an entry due holds a last_fired that makes no
      entry of cairn's schedule due: nothing fires inside a sealed run;
  (2) that stays so at any later clock (an hour on, a week on), and two snapshots of the same root
      carry the same scheduler state, so two seals a slot apart read the same world;
  (3) a process that started under the reach log and wrote no exit line (killed) is named by the
      reading as unread, and a process that exited normally is not: the tester names an incomplete
      reading instead of sealing a smaller closure.
"""

import json
import os
import signal
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from cairn.devices.tester import device as D
from cairn.devices.tester import isolation as I
from cairn.tools.base import scheduler

PROVES = {"71ff46bd8f47": {
    "1": "test_a_due_entry_in_live_state_is_not_due_in_the_snapshot",
    "2": "test_the_snapshot_fires_nothing_at_a_later_clock_and_two_agree",
    "3": "test_a_killed_child_is_named_as_an_unread_reading"}}

REPO = Path(__file__).resolve().parents[4]
SCHEDULE = REPO / "cairn" / "devices" / "cairn" / "0" / "schedule.json"
STALE = "2026-01-01T00:00:00-07:00"   # older than every slot of every cadence after it


def _entries():
    entries, bad = scheduler.read_list(SCHEDULE)
    assert entries and not bad, f"cairn's schedule did not read: {bad}"
    return entries


def _snapshot(tmp_path) -> Path:
    """A pristine snapshot of a fixture instance root whose cairn last_fired makes every entry due."""
    root = tmp_path / f"instance{len(list(tmp_path.glob('instance*')))}"
    fired = root / "devices" / "cairn" / "0" / "scheduler" / "last_fired.json"
    fired.parent.mkdir(parents=True)
    fired.write_text(json.dumps({e["name"]: STALE for e in _entries()}))
    saved, saved_tmp = I._INSTANCE_ROOT, os.environ.get("TMPDIR")
    I._INSTANCE_ROOT = str(root)
    os.environ["TMPDIR"] = str(tmp_path)
    try:
        I._drop_pristine()
        snap = Path(I.pristine_snapshot())
        out = tmp_path / f"copy{len(list(tmp_path.glob('copy*')))}"
        import shutil
        shutil.copytree(snap, out)
        return out
    finally:
        I._drop_pristine()
        I._INSTANCE_ROOT = saved
        if saved_tmp is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = saved_tmp


def _due_in(snap: Path, now) -> dict:
    last = scheduler.read_last_fired(snap / "devices" / "cairn" / "0" / "scheduler" / "last_fired.json")
    return {e["name"]: scheduler.due(e["cadence"], last.get(e["name"]), now) for e in _entries()}


def test_a_due_entry_in_live_state_is_not_due_in_the_snapshot(tmp_path):
    now = datetime.now().astimezone()
    # the fixture's own state is due: the control, so a green below is the snapshot's doing
    assert all(scheduler.due(e["cadence"], STALE, now) for e in _entries())
    due = _due_in(_snapshot(tmp_path), now)
    assert not any(due.values()), f"an entry would fire inside a sealed run: {due}"


def test_the_snapshot_fires_nothing_at_a_later_clock_and_two_agree(tmp_path):
    a, b = _snapshot(tmp_path), _snapshot(tmp_path)
    now = datetime.now().astimezone()
    for later in (now + timedelta(hours=1), now + timedelta(days=8)):
        due = _due_in(a, later)
        assert not any(due.values()), f"at {later.isoformat()} an entry would fire: {due}"
    rel = Path("devices/cairn/0/scheduler/last_fired.json")
    assert (a / rel).read_bytes() == (b / rel).read_bytes()


def test_a_killed_child_is_named_as_an_unread_reading(tmp_path):
    log = tmp_path / "reach.jsonl"
    env = {**os.environ, D._REACH_LOG_ENV: str(log),
           "PYTHONPATH": os.pathsep.join([str(D._REACH_DIR), str(REPO)])}
    ok = subprocess.run([sys.executable, "-c", "import json"], env=env)
    assert ok.returncode == 0
    killed = subprocess.Popen([sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"],
                              env=env)
    killed.wait()
    assert killed.returncode == -signal.SIGKILL
    rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert rows and all(isinstance(r.get("files"), list) for r in rows), (
        f"the reach log is no longer one files line per process (its readers rely on it): {rows}")
    files, unread = D._reach_reading(str(log))
    assert files, "the normal child's exit line was not read"
    assert unread == [killed.pid], f"unread {unread}, killed {killed.pid}, normal {ok.args}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
