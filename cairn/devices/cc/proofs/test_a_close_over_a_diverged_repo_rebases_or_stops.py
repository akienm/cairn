"""Proof for ticket 979a63671481 — a close over a repo that cannot push stops loud.

Measured 2026-11-20 on akiendelllinux, closing 380d524e6e9c: close.sh's commit_all ran
``(cd $CC && cairn artifact quiet -- git pull -q --rebase --autostash && git push -q 2>&1 | tail -1)``;
the pull failed ('fatal: Cannot rebase onto multiple branches.'), the push was refused, nothing read
either status, and the close printed '--- CROSSED TO BUILDME, NOT YET PROVED' and exited 4 with the
commons 5 commits ahead of origin.

Each tooth runs close.sh AS WRITTEN (copied at call time) under a scratch HOME. That HOME holds a
scratch house (``~/dev/src/cairn``) and a scratch commons (``~/dev/src/CairnCommons``), each a clone of
its own bare origin. The house carries the real selector (house_paths.py) and two stubs: ``bin/cairn``
(its ``artifact`` verb runs the real door from this house, ``cleanup`` is a no-op) and ``sail.py`` (it
leaves a marker and answers an accepted PROVED crossing). The house holds one dirty seal of the ticket
(the seal beside a proof its plan names), so the close's first commit puts the local house one commit
ahead of origin, then the tooth moves origin.

Since 557e115bdff5 (outline 9.4.15) the voyage scripts commit, pull and push nothing in the house commons:
codemother's commons machine is its one writer. So every tooth here measures the one repo the scripts
still sync, the house, and the scratch commons stays clean, as the machine leaves it.

    python3 cairn/devices/cc/proofs/test_a_close_over_a_diverged_repo_rebases_or_stops.py   # exit 0 = green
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

PROVES = {"979a63671481": {
    "1": "test_a_diverged_house_is_rebased_and_pushed_or_named",
    "2": "test_a_pull_that_fails_stops_the_close_before_any_crossing",
    "3": "test_a_repo_in_sync_closes_as_before",
    "4": "test_a_commit_that_does_not_land_stops_prove_before_proveme",
}, "eb583e674939": {
    "5": "test_a_diverged_house_is_rebased_and_pushed_or_named",
}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = [
    "cairn/devices/cc/scripts/close.sh",
    "cairn/devices/cc/scripts/prove.sh",
    "cairn/devices/cc/scripts/house_paths.py",
    "cairn/devices/cc/scripts/sync_repo.sh",
]

TID = "aaaaaaaaaaaa"
OWN = "x/" + "validations" + "/test_x.json"  # the seal of x/proofs/test_x.py, which the plan names
PLAN = '{"bounds": {"in": ["x/proofs/test_x.py"], "out": []}}\n'
_ID = {"GIT_AUTHOR_NAME": "proof", "GIT_AUTHOR_EMAIL": "proof@example.invalid",
       "GIT_COMMITTER_NAME": "proof", "GIT_COMMITTER_EMAIL": "proof@example.invalid"}

_CAIRN_STUB = """#!/bin/bash
# scratch bin/cairn: the artifact verb is the real door, run from the house under proof. Like the real
# bin/cmd/artifact it first changes into its own repo's root, so a command it runs starts there (eb583e674939).
if [ "$1" = artifact ]; then shift; cd "$(dirname "$0")/.."; PYTHONPATH="{house}" exec "{py}" -m cairn.tools.artifact "$@"; fi
echo "cleanup: nothing (scratch)"; exit 0
"""
# hollow_ready.py gates on the real ticket's hollow; this proof's subject is the sync, so it answers ready
_READY_STUB = "import sys\nsys.exit(0)\n"
_SAIL_STUB = """import pathlib, sys
pathlib.Path(__file__).with_name("CROSS_CALLED").write_text(" ".join(sys.argv[1:]))
print("code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]")
"""


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=proof", "-c", "user.email=proof@example.invalid",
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


def _world(home: Path) -> tuple[Path, Path]:
    sc = "cairn/devices/cc/scripts"
    house = _repo(home, "cairn", {
        "bin/cairn": _CAIRN_STUB.format(house=HOUSE, py=sys.executable),
        f"{sc}/close.sh": (SCRIPTS / "close.sh").read_text(encoding="utf-8"),
        f"{sc}/prove.sh": (SCRIPTS / "prove.sh").read_text(encoding="utf-8"),
        f"{sc}/house_paths.py": (SCRIPTS / "house_paths.py").read_text(encoding="utf-8"),
        f"{sc}/sync_repo.sh": (SCRIPTS / "sync_repo.sh").read_text(encoding="utf-8"),  # sourced by both (3ec1d6eaf238)
        f"{sc}/hollow_ready.py": _READY_STUB,
        f"{sc}/sail.py": _SAIL_STUB,
        ".gitignore": "CROSS_CALLED\n",
        "x/proofs/test_x.py": "",
        OWN: "line 1\n",
        "notes/other.json": "{}\n",
    })
    os.chmod(house / "bin" / "cairn", 0o755)
    commons = _repo(home, "CairnCommons", {
        f"tickets/{TID}-a-title.json": PLAN,
    })
    with open(house / OWN, "a", encoding="utf-8") as f:  # the close's own seal, dirty
        f.write("line 2 (the close)\n")
    return house, commons


def _origin_moves(home: Path, path: str, body: str) -> None:
    """Another hand pushes a commit to the house origin."""
    other = home / "other"
    _git(home, "clone", "-q", str(home / "origins" / "cairn.git"), "other")
    (other / path).write_text(body, encoding="utf-8")
    _git(other, "commit", "-qam", "another hand")
    _git(other, "push", "-q", "origin", "main")


def _env(home: Path) -> dict:
    env = {**os.environ, **_ID, "HOME": str(home), "CLAUDE_SESSION_URL": "https://example.invalid/proof",
           "GIT_CONFIG_GLOBAL": str(home / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}
    (home / "gitconfig").write_text("[user]\n\tname = proof\n\temail = proof@example.invalid\n"
                                    "[core]\n\thooksPath = /dev/null\n", encoding="utf-8")
    return env


def _close(home: Path, house: Path) -> tuple[int, str]:
    r = subprocess.run([_BASH, str(house / "cairn/devices/cc/scripts/close.sh"), TID, "a note"],
                       cwd=house, env=_env(home), capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def _ahead(repo: Path) -> int:
    _git(repo, "fetch", "-q")
    return int(_git(repo, "rev-list", "--count", "origin/main..HEAD"))


def _crossed(house: Path) -> bool:
    return (house / "cairn/devices/cc/scripts/CROSS_CALLED").exists()


def test_a_diverged_house_is_rebased_and_pushed_or_named():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home)
        _origin_moves(home, "notes/other.json", '{"another": "hand"}\n')
        rc, out = _close(home, house)
        ahead = _ahead(house)
        # eb583e674939 clause 5: only a pushed repo passes; a NOT PUSHED here is the bug's own output
        assert rc == 0, f"close exited {rc} over a house whose origin had moved ({ahead} ahead):\n{out}"
        assert ahead == 0, f"close exited 0 with the house {ahead} commit(s) ahead of origin:\n{out}"
        assert "line 2 (the close)" in _git(house, "show", f"origin/main:{OWN}"), \
            f"origin lacks the close's own commit:\n{out}"
        print(f"    diverged house rebased and pushed (rc 0, 0 ahead)")


def test_a_pull_that_fails_stops_the_close_before_any_crossing():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home)
        _origin_moves(home, OWN, "line 1\nline 2 (another hand, conflicting)\n")
        rc, out = _close(home, house)
        ahead = _ahead(house)
        assert rc not in (0, 4), f"close exited {rc} over a failed pull ({ahead} ahead):\n{out}"
        assert rc != 0, out
        assert "NOT PUSHED" in out and str(house) in out, f"no line names the house (rc {rc}):\n{out}"
        assert not _crossed(house), f"the close crossed after a failed pull:\n{out}"
        said = [ln for ln in out.splitlines() if "CROSSED" in ln or "[PROVED]" in ln]
        assert not said, f"the close printed a crossing line: {said}"
        st = _git(house, "status")
        assert "rebase" not in st, f"the house is left mid-rebase:\n{st}"
        print(f"    failed pull: rc {rc}, named, no crossing, {ahead} ahead, no rebase left open")


def test_a_repo_in_sync_closes_as_before():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home)
        rc, out = _close(home, house)
        assert rc == 0, f"close over repos in sync exited {rc}:\n{out}"
        assert _crossed(house), f"the close never crossed:\n{out}"
        assert _ahead(commons) == 0 and _ahead(house) == 0, f"a repo left ahead:\n{out}"
        assert "NOT PUSHED" not in out and "NOT COMMITTED" not in out, out
        print("    in sync: rc 0, crossed, both repos level with origin")


def test_a_commit_that_does_not_land_stops_prove_before_proveme():
    """prove.sh's first commit_all meets a house whose pre-commit hook refuses: the ticket's own
    seal stays dirty, so the script exits 5 naming it and never asks for the PROVEME crossing."""
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = _world(home)
        hooks = home / "refusing-hooks"
        hooks.mkdir()
        (hooks / "pre-commit").write_text("#!/bin/sh\necho refused by the proof >&2\nexit 1\n",
                                          encoding="utf-8")
        os.chmod(hooks / "pre-commit", 0o755)
        _git(house, "config", "core.hooksPath", str(hooks))
        r = subprocess.run([_BASH, str(house / "cairn/devices/cc/scripts/prove.sh"), TID,
                            str(home / "refl.json"), "a/proof.py"],
                           cwd=house, env=_env(home), capture_output=True, text=True, timeout=300)
        out = r.stdout + r.stderr
        assert r.returncode == 5, f"prove.sh exited {r.returncode} over a commit that did not land:\n{out}"
        assert "NOT COMMITTED" in out and OWN in out, f"no line names the uncommitted record:\n{out}"
        assert not _crossed(house), f"prove.sh asked for the PROVEME crossing after a commit failed:\n{out}"
        assert "--- PROVEME" not in out, f"prove.sh reached the PROVEME step:\n{out}"
        print("    commit refused: rc 5, the record named, no crossing asked")


def main() -> int:
    bad = 0
    for name in dict.fromkeys(PROVES["979a63671481"].values()):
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
