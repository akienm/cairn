"""Proof: the installer lays the cairn and commons pre-commit hooks (ticket c140dfc35d09).

A box whose .git/hooks hold only git's samples commits a crossing's history.json and state.json
without the journal lines that record those writes: the tester's pre-commit (whose first step is
the artifact check, which stages the journal) is what carries them, and nothing laid it.
Measured 2026-12-08 on akienlivingroom: every crossing left .artifact-journal.jsonl modified.

Every tooth runs over a SCRATCH PAIR, never the live repos: a local clone of this checkout (the
hook runs that clone's own code, so it must be a real checkout, not a worktree, which would share
this repo's hooks directory) beside a `git init` commons, both holding only git's sample hooks.
The pair is handed to the step as roots, and to every subprocess as CAIRN_ARTIFACT_ROOTS. No
proof runs: the crossing tooth commits bin's records, which no sealed closure names (ticket
98f63bf6667f), and asserts the commit carries no validation.

    bin/cairn test cairn/devices/recovery/machines/installer/proofs/test_the_installer_lays_both_repos_hooks.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
assert (REPO / "bin" / "cairn").exists(), f"REPO {REPO} does not hold bin/cairn"
sys.path.insert(0, str(REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"c140dfc35d09": {
    "1": "test_both_hooks_are_laid_by_their_installers_and_a_second_run_changes_nothing",
    "2": "test_a_crossing_commit_in_the_hooked_pair_carries_its_journal_lines",
}}

TESTER_HOOK = Path("cairn/devices/tester/hooks/pre-commit")
ARTIFACT_HOOK = Path("cairn/tools/artifact/hooks/pre-commit")
JOURNAL = ".artifact-journal.jsonl"


def _git(d: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _pair() -> dict:
    base = scratch_dir("installer-hooks-pair-")
    cairn, commons = base / "cairn", base / "CairnCommons"
    # --no-hardlinks: --local hardlinks objects, which fails "Invalid cross-device link" when the
    # temp dir is another filesystem (tmpfs /tmp on Linux); a copy works on every host.
    subprocess.run(["git", "clone", "-q", "--local", "--no-hardlinks", str(REPO), str(cairn)], check=True)
    subprocess.run(["git", "init", "-q", str(commons)], check=True)
    for d in (cairn, commons):
        _git(d, "config", "user.name", "scratch")
        _git(d, "config", "user.email", "scratch@invalid")
        hooks = d / ".git" / "hooks"
        assert not (hooks / "pre-commit").exists(), f"{hooks} already holds a pre-commit"
    return {"cairn": cairn, "CairnCommons": commons}


def _env(roots: dict) -> dict:
    return dict(os.environ, PYTHONPATH=str(roots["cairn"]),
                CAIRN_ARTIFACT_ROOTS=json.dumps({k: str(v) for k, v in roots.items()}))


def _hook(d: Path) -> Path:
    return d / ".git" / "hooks" / "pre-commit"


def test_both_hooks_are_laid_by_their_installers_and_a_second_run_changes_nothing() -> None:
    from cairn.devices.recovery.machines.installer.installer import ensure_hooks
    roots = _pair()
    seen = ensure_hooks(roots=roots, dry_run=True)
    assert seen["status"] == "offered", seen
    assert not _hook(roots["cairn"]).exists() and not _hook(roots["CairnCommons"]).exists(), \
        "the dry run laid a hook"

    r = ensure_hooks(roots=roots)
    assert r["status"] == "applied", r
    # What each tracked installer writes: the tester's copies its source as LF text
    # (reseal.install_hook); the artifact tool's copies its source's bytes (install-hook).
    tester_src = (roots["cairn"] / TESTER_HOOK).read_text(encoding="utf-8").encode("utf-8")
    assert _hook(roots["cairn"]).read_bytes() == tester_src, "the cairn hook is not the tester's"
    assert _hook(roots["CairnCommons"]).read_bytes() == (roots["cairn"] / ARTIFACT_HOOK).read_bytes(), \
        "the commons hook is not the artifact tool's"

    before = {n: (_hook(d).read_bytes(), _hook(d).stat().st_mtime_ns) for n, d in roots.items()}
    again = ensure_hooks(roots=roots)
    assert again["status"] == "already_applied", again
    after = {n: (_hook(d).read_bytes(), _hook(d).stat().st_mtime_ns) for n, d in roots.items()}
    assert after == before, "a second run rewrote a hook"

    v = subprocess.run([sys.executable, "-m", "cairn.devices.tester.cli", "--reseal-verify"],
                       cwd=str(roots["cairn"]), env=_env(roots), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert v.returncode == 0 and v.stdout.startswith("green"), (v.returncode, v.stdout, v.stderr)


_CROSS = r"""
import json, sys
from pathlib import Path
from cairn.tools.artifact import artifact as A
from cairn.machines.ticket.ticket import commit_crossing_records
root = Path(sys.argv[1])
h, s = root / "bin" / "history.json", root / "bin" / "state.json"
hist = json.loads(h.read_text(encoding="utf-8"))
hist.append({"at": "2026-12-09", "standing": "scratch crossing (c140 proof)", "seq": len(hist)})
A.write_json(str(h), hist, verb="append", why="c140 proof: a scratch crossing's history line")
state = json.loads(s.read_text(encoding="utf-8"))
state["c140_proof"] = "a scratch crossing's state"
A.write_json(str(s), state, verb="phase", why="c140 proof: a scratch crossing's state")
print(commit_crossing_records(h, s, "c140 proof scratch crossing"))
"""


def test_a_crossing_commit_in_the_hooked_pair_carries_its_journal_lines() -> None:
    from cairn.devices.recovery.machines.installer.installer import ensure_hooks
    roots = _pair()
    laid = ensure_hooks(roots=roots)
    assert laid["status"] == "applied", laid
    cairn = roots["cairn"]
    head_before = _git(cairn, "rev-parse", "HEAD").stdout.strip()
    journal_before = _git(cairn, "show", f"HEAD:{JOURNAL}").stdout

    run = subprocess.run([sys.executable, "-c", _CROSS, str(cairn)], cwd=str(cairn), env=_env(roots),
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    sha = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else ""
    assert run.returncode == 0 and len(sha) == 40, (run.returncode, run.stdout, run.stderr)
    assert _git(cairn, "rev-parse", "HEAD~1").stdout.strip() == head_before, "not one commit"

    carried = set(_git(cairn, "show", "--name-only", "--format=", "HEAD").stdout.split())
    assert carried == {"bin/history.json", "bin/state.json", JOURNAL}, \
        f"the crossing commit carried {sorted(carried)}"
    new_lines = [json.loads(x) for x in _git(cairn, "show", f"HEAD:{JOURNAL}").stdout.splitlines()
                 if x.strip() and x not in journal_before.splitlines()]
    named = {str(e.get("path", "")).replace("\\", "/") for e in new_lines}
    assert {"bin/history.json", "bin/state.json"} <= named, f"the committed journal's new lines name {named}"
    left = _git(cairn, "diff", "HEAD", "--", JOURNAL).stdout
    assert left == "", f"{JOURNAL} still differs from the commit:\n{left[:400]}"


def _main() -> int:
    failed = []
    for name in dict.fromkeys(n for keys in PROVES.values() for n in keys.values()):
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, none aborts the run
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
            failed.append(name)
    print(f"\n{'RED — ' + str(len(failed)) + ' failed' if failed else 'GREEN — all 2 teeth pass'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
