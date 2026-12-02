"""Proof for ticket 3ec1d6eaf238 — prove.sh pushes the house before it asks for the PROVEME crossing.

Measured 2026-12-02 on akiendelllinux: prove.sh committed the ticket's seal ("proof sealed") and asked
for the PROVEME crossing with the house still ahead of origin; only close.sh synced the house. So
origin's commons could name a crossing whose build origin's cairn did not yet hold, until the close.

Each tooth runs the scripts AS WRITTEN (copied at call time) in the scratch-HOME world of
test_a_close_over_a_diverged_repo_rebases_or_stops.py: a scratch house and commons, each a clone of
its own bare origin, with bin/cairn, sail.py and hollow_ready.py stubbed. Here the sail.py stub also
records, when the crossing is asked, how far the house is ahead of its origin.

  1. prove.sh asks for the PROVEME crossing with the house 0 commits ahead of origin;
  2. a house whose push origin refuses stops prove.sh with exit 5, NOT PUSHED naming the house, and
     no crossing asked;
  3. close.sh syncs through the one shared sync_repo.sh: over a diverged house it rebases, pushes and
     reads 0 ahead.

    bin/cairn test cairn/devices/cc/proofs/test_prove_pushes_the_house_before_the_proveme_crossing.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_REPO_ROOT = HERE.parents[3]
if str(_REPO_ROOT) not in sys.path:  # this checkout first, never the venv's install of main
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"3ec1d6eaf238": {
    "1": "test_prove_asks_for_proveme_with_the_house_level_with_origin",
    "2": "test_a_refused_push_stops_prove_before_the_crossing",
    "3": "test_close_syncs_a_diverged_house_through_the_shared_sync_repo",
}}

# the stub crossing records where origin's main stands against the house HEAD at the moment it is asked
_SAIL_RECORDS = """import pathlib, subprocess, sys
here = pathlib.Path(__file__)
here.with_name("CROSS_CALLED").write_text(" ".join(sys.argv[1:]))
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
origin = subprocess.run(["git", "ls-remote", "origin", "refs/heads/main"], capture_output=True,
                        text=True).stdout.split()[:1]
n = subprocess.run(["git", "rev-list", "--count", (origin[0] if origin else "HEAD") + "..HEAD"],
                   capture_output=True, text=True).stdout.strip()
(pathlib.Path.home() / "AHEAD_AT_CROSS").write_text(n)
print("code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME:waiting] -> PROVED")
"""


def _harness():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import test_a_close_over_a_diverged_repo_rebases_or_stops as H
    return H


def _world(home: Path):
    H = _harness()
    house, commons = H._world(home)
    # the recording stub, committed and pushed so the house starts level with origin but for the seal
    (house / "cairn/devices/cc/scripts/sail.py").write_text(_SAIL_RECORDS, encoding="utf-8")
    H._git(house, "commit", "-qm", "testing: the recording stub", "--", "cairn/devices/cc/scripts/sail.py")
    assert H.OWN in H._git(house, "status", "--porcelain"), "the ticket's seal is no longer dirty"
    H._git(house, "push", "-q")
    return H, house, commons


def _prove(H, home: Path, house: Path) -> tuple[int, str]:
    r = subprocess.run([H._BASH, str(house / "cairn/devices/cc/scripts/prove.sh"), H.TID,
                        str(home / "refl.json"), "x/proofs/test_x.py"],
                       cwd=house, env=H._env(home), capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def test_prove_asks_for_proveme_with_the_house_level_with_origin():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        H, house, commons = _world(home)
        rc, out = _prove(H, home, house)
        rec = home / "AHEAD_AT_CROSS"
        assert rec.exists(), f"prove.sh never asked for the PROVEME crossing (rc {rc}):\n{out}"
        ahead = rec.read_text(encoding="utf-8").strip()
        assert ahead == "0", f"the crossing was asked with the house {ahead} commit(s) ahead of origin:\n{out}"
        assert "line 2 (the close)" in H._git(house, "show", f"origin/main:{H.OWN}"), \
            f"origin lacks the seal commit:\n{out}"
        assert rc == 0, f"prove.sh exited {rc}:\n{out}"
        print("    the PROVEME crossing was asked with the house 0 ahead of origin")


def test_a_refused_push_stops_prove_before_the_crossing():
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        H, house, commons = _world(home)
        origin = home / "origins" / "cairn.git"
        hooks = origin / "refusing-hooks"
        hooks.mkdir()
        (hooks / "pre-receive").write_text("#!/bin/sh\necho testing: origin refuses >&2\nexit 1\n",
                                           encoding="utf-8")
        os.chmod(hooks / "pre-receive", 0o755)
        # the repo's own config outranks the scratch global hooksPath=/dev/null
        H._git(origin, "config", "core.hooksPath", str(hooks))
        rc, out = _prove(H, home, house)
        assert rc == 5, f"prove.sh exited {rc} over a refused push:\n{out}"
        assert "NOT PUSHED" in out and str(house) in out, f"no NOT PUSHED line names the house:\n{out}"
        assert not H._crossed(house), f"prove.sh asked for the crossing after the push was refused:\n{out}"
        assert "--- PROVEME" not in out, f"prove.sh reached the PROVEME step:\n{out}"
        print("    refused push: rc 5, the house named, no crossing asked")


def test_close_syncs_a_diverged_house_through_the_shared_sync_repo():
    H = _harness()
    sc = H.SCRIPTS
    for name in ("close.sh", "prove.sh"):
        text = (sc / name).read_text(encoding="utf-8")
        assert "sync_repo() {" not in text, f"{name} defines its own sync_repo"
        assert "sync_repo.sh" in text, f"{name} does not source sync_repo.sh"
    assert "sync_repo() {" in (sc / "sync_repo.sh").read_text(encoding="utf-8"), "sync_repo.sh lacks sync_repo"
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        house, commons = H._world(home)
        H._origin_moves(home, "notes/other.json", '{"another": "hand"}\n')
        rc, out = H._close(home, house)
        ahead = H._ahead(house)
        assert rc == 0 and ahead == 0, f"close exited {rc} with the house {ahead} ahead:\n{out}"
        print("    close over a diverged house: rc 0, 0 ahead, through sync_repo.sh")


def main() -> int:
    bad = 0
    for name in dict.fromkeys(PROVES["3ec1d6eaf238"].values()):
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
