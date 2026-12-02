"""Proof for ticket 557e115bdff5 — the CC voyage scripts leave the house commons to its one writer.

Outline 9.4.15: codemother's commons machine is the one writer of the house commons; it "commits
path-limited, pulls and pushes", and builders never write that tree. Measured 2026-12-01 crossing
0e9e494fbed3 on akiendelllinux: the machine made every commons commit of the crossing (ca89d4d6d,
5a724750f, 59570b3a3), and prove.sh's and close.sh's own commons commit found nothing to commit, at n=2
runs. The commit was dead code standing where a second writer would land unseen.

Each tooth runs prove.sh and close.sh AS WRITTEN (copied at call time, with whatever selector scripts
stand beside them) under a scratch HOME: a scratch house (``~/dev/src/cairn``) and a scratch commons
(``~/dev/src/CairnCommons``), each a clone of its own bare origin. The house carries house_paths.py and
three stubs: ``bin/cairn`` (its ``artifact`` verb runs the real door from the house under proof; every
other verb is a no-op), ``hollow_ready.py`` (answers ready) and ``sail.py`` (leaves a marker and answers
an accepted crossing). A ``git`` shim first on the scripts' PATH logs every git call as
``<directory> <subcommand>`` before running the real git, so a tooth reads what the scripts asked of
each repo, not only where the repos ended up. Where the machine commits a commons path between two reads
(tooth 2), a background process stands in for it: a cc proof may not import codemother's gate (RULE 1),
and the subject here is the scripts, not the machine.

    python3 cairn/devices/cc/proofs/test_the_voyage_scripts_leave_the_commons_to_its_writer.py   # exit 0 = green
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
HOUSE = HERE.parents[3]
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket f2a3b90c2931
_REAL_GIT = shutil.which("git") or "git"

PROVES = {"557e115bdff5": {
    "1": "test_neither_script_commits_pulls_or_pushes_the_commons",
    "2": "test_dirt_that_stays_in_the_commons_fails_the_script_naming_it",
    "3": "test_the_house_commit_and_sync_are_unchanged",
    "4": "test_no_cc_script_or_proof_keeps_the_commons_selector",
}}

TID = "aaaaaaaaaaaa"
SEAL = "x/" + "validations" + "/test_x.json"  # the seal of x/proofs/test_x.py, which the plan names
PLAN = '{"bounds": {"in": ["x/proofs/test_x.py"], "out": []}}\n'
OWN_RECORD = f"tickets/{TID}-a-title.state.json"  # the ticket's own commons record
STRAY = "notes/stray.json"  # a path no door of this ticket wrote
WRITES = {"commit", "add", "pull", "push", "rebase", "merge", "reset", "stash", "fetch", "rm", "mv"}
_ID = {"GIT_AUTHOR_NAME": "proof", "GIT_AUTHOR_EMAIL": "proof@example.invalid",
       "GIT_COMMITTER_NAME": "proof", "GIT_COMMITTER_EMAIL": "proof@example.invalid"}

_CAIRN_STUB = """#!/bin/bash
# scratch bin/cairn: the artifact verb is the real door, run from the house under proof, from its own root
if [ "$1" = artifact ]; then shift; cd "$(dirname "$0")/.."; PYTHONPATH="{house}" exec "{py}" -m cairn.tools.artifact "$@"; fi
echo "{verb}: nothing (scratch)"; exit 0
"""
_READY_STUB = "import sys\nsys.exit(0)\n"
_SAIL_STUB = """import pathlib, sys
pathlib.Path(__file__).with_name("CROSS_CALLED").write_text(" ".join(sys.argv[1:]))
print("code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]")
"""
# Subcommand = first argument that is not a global option (-C <dir>, -c <k=v>, or -*).
_GIT_SHIM = """#!/bin/bash
REAL="{real}"; LOG="{log}"
dir=$PWD; sub=""; args=("$@"); i=0
while [ $i -lt ${{#args[@]}} ]; do
  a=${{args[$i]}}
  case "$a" in
    -C) i=$((i+1)); dir=${{args[$i]}};;
    -c) i=$((i+1));;
    -*) ;;
    *) sub=$a; break;;
  esac
  i=$((i+1))
done
echo "$(cd "$dir" 2>/dev/null && pwd -P) $sub" >> "$LOG"
exec "$REAL" "$@"
"""


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run([_REAL_GIT, "-c", "user.name=proof", "-c", "user.email=proof@example.invalid",
                        "-c", "core.hooksPath=/dev/null", *args],
                       cwd=repo, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"git {args} in {repo}: {r.stderr}"
    return r.stdout.strip()


def _repo(home: Path, name: str, files: dict[str, str]) -> Path:
    """A bare origin seeded with ``files`` and a clone of it at ~/dev/src/<name>, tracking origin/main."""
    origin = home / "origins" / f"{name}.git"
    origin.mkdir(parents=True)
    _git(origin, "init", "-q", "--bare", "-b", "main")
    seed = home / "seeds" / name
    seed.mkdir(parents=True)
    _git(seed, "init", "-q", "-b", "main")
    for p, body in files.items():
        (seed / p).parent.mkdir(parents=True, exist_ok=True)
        (seed / p).write_text(body, encoding="utf-8")
        if p == "bin/cairn":  # tracked executable, as in the house: a rebase must not check it out 644
            os.chmod(seed / p, 0o755)
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "seed")
    _git(seed, "remote", "add", "origin", str(origin))
    _git(seed, "push", "-q", "origin", "main")
    clone = home / "dev" / "src" / name
    clone.parent.mkdir(parents=True, exist_ok=True)
    _git(clone.parent, "clone", "-q", str(origin), name)
    _git(clone, "config", "core.hooksPath", "/dev/null")
    return clone


def _world(home: Path, own_record_dirty: bool = False, stray: bool = False) -> tuple[Path, Path]:
    """The scratch house (its own seal dirty) and commons, with what the tooth leaves in the commons."""
    sc = "cairn/devices/cc/scripts"
    files = {
        "bin/cairn": _CAIRN_STUB.format(house=HOUSE, py=sys.executable, verb="$1"),
        f"{sc}/hollow_ready.py": _READY_STUB,
        f"{sc}/sail.py": _SAIL_STUB,
        ".gitignore": "CROSS_CALLED\n",
        "x/proofs/test_x.py": "",
        SEAL: "line 1\n",
        "notes/other.json": "{}\n",
    }
    for name in ("close.sh", "prove.sh", "sync_repo.sh", "house_paths.py", "commons_paths.py"):
        if (SCRIPTS / name).is_file():  # the scripts as they stand, with whichever selectors they call
            files[f"{sc}/{name}"] = (SCRIPTS / name).read_text(encoding="utf-8")
    house = _repo(home, "cairn", files)
    os.chmod(house / "bin" / "cairn", 0o755)
    commons = _repo(home, "CairnCommons", {
        f"tickets/{TID}-a-title.json": PLAN,
        OWN_RECORD: "line 1\n",
    })
    with open(house / SEAL, "a", encoding="utf-8") as f:  # the step's own seal, dirty
        f.write("line 2 (the step)\n")
    if own_record_dirty:  # a door of this ticket wrote beside the machine
        with open(commons / OWN_RECORD, "a", encoding="utf-8") as f:
            f.write("line 2 (written beside the machine)\n")
    if stray:
        (commons / STRAY).parent.mkdir(parents=True, exist_ok=True)
        (commons / STRAY).write_text('{"stray": true}\n', encoding="utf-8")
    shim = home / "shimbin"
    shim.mkdir()
    (shim / "git").write_text(_GIT_SHIM.format(real=_REAL_GIT, log=home / "git.log"), encoding="utf-8")
    os.chmod(shim / "git", 0o755)
    return house, commons


def _env(home: Path, settle: str = "0") -> dict:
    env = {**os.environ, **_ID, "HOME": str(home), "CLAUDE_SESSION_URL": "https://example.invalid/proof",
           "GIT_CONFIG_GLOBAL": str(home / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
           "CAIRN_CC_COMMONS_SETTLE_S": settle,
           "PATH": f"{home / 'shimbin'}{os.pathsep}{os.environ.get('PATH', '')}"}
    (home / "gitconfig").write_text("[user]\n\tname = proof\n\temail = proof@example.invalid\n"
                                    "[core]\n\thooksPath = /dev/null\n", encoding="utf-8")
    return env


def _run(home: Path, house: Path, script: str, settle: str = "0") -> tuple[int, str]:
    sh = str(house / "cairn/devices/cc/scripts" / script)
    args = [TID, "a note"] if script == "close.sh" else [TID, str(home / "refl.json"), "x/proofs/test_x.py"]
    r = subprocess.run([_BASH, sh, *args], cwd=house, env=_env(home, settle),
                       capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def _asked(home: Path, repo: Path) -> list[str]:
    """Every git subcommand the scripts ran in ``repo``."""
    log = home / "git.log"
    where = os.path.realpath(repo)
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return [ln.rsplit(" ", 1)[1] for ln in lines if ln.rsplit(" ", 1)[0] == where]


def _crossed(house: Path) -> bool:
    return (house / "cairn/devices/cc/scripts/CROSS_CALLED").exists()


def _ahead(repo: Path) -> int:
    _git(repo, "fetch", "-q")
    return int(_git(repo, "rev-list", "--count", "origin/main..HEAD"))


def test_neither_script_commits_pulls_or_pushes_the_commons():
    for script in ("prove.sh", "close.sh"):
        for dirty in (False, True):
            with tempfile.TemporaryDirectory() as t:
                home = Path(t)
                house, commons = _world(home, own_record_dirty=dirty)
                head, origin = _git(commons, "rev-parse", "HEAD"), _git(commons, "rev-parse", "origin/main")
                rc, out = _run(home, house, script)
                wrote = sorted(set(_asked(home, commons)) & WRITES)
                assert not wrote, (f"{script} (own record {'dirty' if dirty else 'clean'}) ran git {wrote} "
                                   f"in the house commons (rc {rc}):\n{out}")
                assert _git(commons, "rev-parse", "HEAD") == head, f"{script} moved the commons HEAD:\n{out}"
                _git(commons, "fetch", "-q")
                assert _git(commons, "rev-parse", "origin/main") == origin, \
                    f"{script} moved the commons origin:\n{out}"
    assert not (SCRIPTS / "commons_paths.py").exists(), "commons_paths.py still stands beside the scripts"
    print("    prove.sh and close.sh: no commit, add, pull or push in the commons, clean or dirty")


def test_dirt_that_stays_in_the_commons_fails_the_script_naming_it():
    for script in ("prove.sh", "close.sh"):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            house, commons = _world(home, own_record_dirty=True, stray=True)
            rc, out = _run(home, house, script)
            assert rc == 5, f"{script} exited {rc} over dirt that stayed in the commons:\n{out}"
            said = [ln for ln in out.splitlines() if ln.startswith("COMMONS DIRTY:")]
            assert said and OWN_RECORD in said[0] and STRAY in said[0], \
                f"{script} named no COMMONS DIRTY line with both paths:\n{out}"
            assert not _crossed(house), f"{script} asked for a crossing after the commons was dirty:\n{out}"
            assert "--- PROVEME" not in out, f"{script} reached the PROVEME step:\n{out}"
    # The machine leaves its own write dirty only until its commit lands: dirt it commits between two
    # reads is not named. The stand-in commits the record one second in; reads are two seconds apart.
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home, own_record_dirty=True)
        lander = subprocess.Popen([sys.executable, "-c", (
            "import subprocess, time; time.sleep(1); g=['git','-c','user.name=m','-c','user.email=m@x.invalid',"
            "'-c','core.hooksPath=/dev/null','-C',%r]; subprocess.run(g+['add','--',%r]);"
            "subprocess.run(g+['commit','-qm','the machine lands it','--',%r])") % (str(commons), OWN_RECORD,
                                                                                  OWN_RECORD)])
        try:
            rc, out = _run(home, house, "close.sh", settle="2")
        finally:
            lander.wait(timeout=60)
        assert rc == 0, f"close.sh exited {rc} over dirt the machine landed between reads:\n{out}"
        assert "COMMONS DIRTY" not in out, f"close.sh named dirt the machine had landed:\n{out}"
        assert _crossed(house), f"close.sh never crossed:\n{out}"
    print("    standing dirt: rc 5, both paths named, no crossing; dirt landed between reads: not named")


def test_the_house_commit_and_sync_are_unchanged():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home)
        other = home / "other"  # another hand moves the house origin before the close
        _git(home, "clone", "-q", str(home / "origins" / "cairn.git"), "other")
        (other / "notes/other.json").write_text('{"another": "hand"}\n', encoding="utf-8")
        _git(other, "commit", "-qam", "another hand")
        _git(other, "push", "-q", "origin", "main")
        rc, out = _run(home, house, "close.sh")
        assert rc == 0, f"close.sh exited {rc}:\n{out}"
        assert _crossed(house), f"close.sh never crossed:\n{out}"
        assert _ahead(house) == 0, f"the house is left ahead of origin:\n{out}"
        assert "line 2 (the step)" in _git(house, "show", f"origin/main:{SEAL}"), \
            f"origin lacks the step's seal:\n{out}"
        assert '"another"' in _git(house, "show", "origin/main:notes/other.json"), "origin lost the other hand"
        subj = _git(house, "log", "--format=%s", "origin/main")
        assert f"{TID}: hollow sealed, verdict" in subj.splitlines(), f"no house commit named for its step:\n{subj}"
        sha = _git(house, "log", "--format=%H", "-1", "--grep", f"^{TID}: hollow sealed", "origin/main")
        files = _git(house, "show", "--name-only", "--format=", sha)
        assert files.splitlines() == [SEAL], f"the house commit is not path-limited to its own seal: {files}"
        print("    house: own seal committed path-limited, rebased over another hand, pushed, crossed")


def test_no_cc_script_or_proof_keeps_the_commons_selector():
    assert not (SCRIPTS / "commons_paths.py").exists(), "commons_paths.py still stands beside the scripts"
    keepers = []
    for p in sorted((HERE).glob("*.py")) + sorted(SCRIPTS.glob("*")):
        if p.resolve() == Path(__file__).resolve() or not p.is_file():
            continue
        body = p.read_text(encoding="utf-8", errors="replace")
        if '"commons_paths.py"' in body or "scripts/commons_paths.py $" in body:
            keepers.append(p.name)
    assert not keepers, f"still calling or copying the commons selector: {keepers}"
    print("    no cc script calls, and no cc proof copies, commons_paths.py")


def main() -> int:
    bad = 0
    for name in dict.fromkeys(PROVES["557e115bdff5"].values()):
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:900]}")
    print("red" if bad else "green")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
