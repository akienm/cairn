"""Proof for ticket a30ba9281f28: a close that has crossed never reports failure.

Measured 2026-12-22..24, n=5 closes (607be82223f4, b1a374460d47, 96bbadca3c0b, facc427a5070 and
one earlier): close.sh exited 3 'clearance unanswered' because sail.py's 120 s window passed, and
the gate crossed the ticket PROVED 20 s to minutes later. Two callers retried and drew 'refused ...
stands at PROVED'. So close.sh's RC 3 branch now reads the ticket's cursor over a bounded wait
(CLOSE_LATE_WAIT_S, in steps of CLOSE_LATE_STEP_S), pulling the house commons through sync_repo
before each read, and names what the gate did.

1. close.sh's RC 3 branch, run as written over a scratch commons whose ticket state reaches
   [PROVED] on the second pull, commits 'crossed, reply late', never 'clearance unanswered', and
   exits 0;
2. the same branch over a cursor that stays at [PROVEME:waiting] through the bound still commits
   'clearance unanswered' and exits 3;
3. when the cursor reaches [PROVED] before the gate's house commit 'crossing records: <id> passed
   into PROVED' lands (its records staged meanwhile; measured 2026-12-24 by akienasus on
   03fccf65a952), the branch commits nothing until that commit stands in the house after BASE (the
   house HEAD close.sh records before its cross) and nothing is staged, then commits 'crossed, reply
   late' and exits 0. An older crossing of the same id already in the log never counts.

The branch is taken from 'if [ $RC -eq 3 ]; then' through the first column-0 'fi' (the shape of
test_a_close_names_the_crossing_the_gate_answered.py) and run with bash, commit_all stubbed to print
its subject with the house's HEAD subject and staged count at that moment, and sync_repo stubbed to
log each repo it pulls and play the gate: the PROVED cursor on its second call, and the gate's house
commit (staged first, committed on a later call) in a scratch git repo standing for the house.

    python3 cairn/devices/cc/proofs/test_a_crossed_close_never_reports_failure.py   # exit 0 = green
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "a30ba9281f28": {
        "1": "test_a_late_crossing_is_named_crossed_and_exits_zero",
        "2": "test_a_cursor_short_of_proved_through_the_bound_stays_unanswered",
        "3": "test_a_late_close_waits_for_the_gates_house_commit_and_a_clean_index",
    },
}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cc/scripts/close.sh"]

_CLOSE = _REPO_ROOT / "cairn" / "devices" / "cc" / "scripts" / "close.sh"
_ID = "a30ba9281f28"
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket f2a3b90c2931


def _wf(cursor: str) -> str:
    steps = ["THINKME", "TICKETME", "BUILDME", "PROVEME", "PROVED"]
    return "code-seam@v2: " + " -> ".join(cursor if s == cursor.strip("[]").split(":")[0] else s
                                          for s in steps)


def _block() -> str:
    lines = _CLOSE.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("if [ $RC -eq 3 ]; then"))
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == "fi")
    return "\n".join(lines[start:end + 1])


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=testing", "-c", "user.email=testing@invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, text=True)


def _run(tag: str, arrives: bool, staged_at: int = 2, committed_at: int = 2) -> tuple:
    """Run the RC 3 branch as written: (calls, fell through, exit code, output, repos pulled).

    ``calls`` is one (subject, house HEAD subject, staged path count) per commit_all call. When
    ``arrives``, sync_repo's call 2 writes the PROVED cursor; call ``staged_at`` stages the gate's
    record in the scratch house and call ``committed_at`` commits it as the gate's crossing commit.
    """
    top = Path(scratch_dir(f"testing-a30b-{tag}-"))
    commons, house = top / "CairnCommons", top / "cairn"
    (commons / "tickets").mkdir(parents=True)
    house.mkdir()
    _git(house, "init", "-q")
    (house / "README").write_text("testing house\n", encoding="utf-8")
    _git(house, "add", "README")
    _git(house, "commit", "-qm", "testing: the house before the close")
    # an older crossing of the same id (a ticket that retreated and recrossed): never this close's commit
    _git(house, "commit", "-q", "--allow-empty", "-m", f"crossing records: {_ID} passed into PROVED")
    state = commons / "tickets" / f"{_ID}-testing-a-close.state.json"
    state.write_text(json.dumps({"workflow_and_state": _wf("[PROVEME:waiting]")}), encoding="utf-8")
    proved = json.dumps({"workflow_and_state": _wf("[PROVED]")})
    g = 'git -C "$C" -c user.name=testing -c user.email=testing@invalid -c commit.gpgsign=false'
    script = (
        'commit_all() { echo "SUBJECT:$1|$(git -C "$C" log -1 --format=%s)|'
        '$(git -C "$C" diff --cached --name-only | wc -l | tr -d " ")"; }\n'
        'PULLS=0\n'
        'sync_repo() { PULLS=$((PULLS+1)); echo "$1" >> "$PULLLOG"; '
        f'if [ "{int(arrives)}" = 1 ]; then '
        '[ $PULLS -eq 2 ] && printf %s "$PROVED" > "$STATE"; '
        f'if [ $PULLS -eq {staged_at} ]; then echo gate > "$C/gate_record"; {g} add gate_record; fi; '
        f'if [ $PULLS -eq {committed_at} ]; then {g} commit -qm "crossing records: $ID passed into PROVED"; fi; '
        'fi; return 0; }\n'
        f'ID={_ID}\nRC=3\nC="$HOUSE"\nCC="$COMMONS"\nBASE=$(git -C "$C" rev-parse HEAD)\n' + _block() + "\necho FELL_THROUGH\n")
    pulls = top / "pulls.log"
    env = {**os.environ, "PULLLOG": str(pulls), "HOUSE": str(house), "COMMONS": str(commons),
           "STATE": str(state), "PROVED": proved, "CLOSE_LATE_WAIT_S": "8", "CLOSE_LATE_STEP_S": "1"}
    p = subprocess.run([_BASH, "-c", script], capture_output=True, text=True, timeout=60, env=env)
    calls = [tuple(ln[len("SUBJECT:"):].split("|")) for ln in p.stdout.splitlines()
             if ln.startswith("SUBJECT:")]
    pulled = pulls.read_text(encoding="utf-8").splitlines() if pulls.exists() else []
    return calls, "FELL_THROUGH" in p.stdout, p.returncode, p.stdout + p.stderr, pulled


def test_a_late_crossing_is_named_crossed_and_exits_zero():
    calls, fell, code, out, pulled = _run("late", arrives=True)
    subjects = [c[0] for c in calls]
    assert subjects == ["crossed, reply late"], (subjects, out)
    assert "clearance unanswered" not in subjects, (subjects, out)
    assert code == 0 and not fell, (code, fell, out)
    assert pulled and all(p.endswith("CairnCommons") for p in pulled), (pulled, out)


def test_a_cursor_short_of_proved_through_the_bound_stays_unanswered():
    calls, fell, code, out, pulled = _run("short", arrives=False)
    subjects = [c[0] for c in calls]
    assert subjects == ["clearance unanswered"], (subjects, out)
    assert code == 3 and not fell, (code, fell, out)
    assert len(pulled) >= 2 and all(p.endswith("CairnCommons") for p in pulled), (pulled, out)



def test_a_late_close_waits_for_the_gates_house_commit_and_a_clean_index():
    text = _CLOSE.read_text(encoding="utf-8")
    base = text.find('BASE=$(git -C "$C" rev-parse HEAD)')
    cross = text.find("python3 $X cross $ID")
    assert 0 <= base < cross, "close.sh does not record the house HEAD before its cross"
    calls, fell, code, out, pulled = _run("gate-commit", arrives=True, staged_at=2, committed_at=5)
    assert [c[0] for c in calls] == ["crossed, reply late"], (calls, out)
    _subject, head, staged = calls[0]
    assert head == f"crossing records: {_ID} passed into PROVED", (calls, out)
    assert staged == "0", (calls, out)
    assert len(pulled) >= 5, (pulled, out)
    assert code == 0 and not fell, (code, fell, out)


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
