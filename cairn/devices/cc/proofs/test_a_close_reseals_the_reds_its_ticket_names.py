"""Proof for ticket c8b95b8c8dae: a close re-runs the reds its ticket names, and their new seals ride the close.

a52f0742edda gave the tester 'bin/cairn test --reseal --named-by <ticket>': the red proofs whose last
tail carries an identifier the ticket carries are run again. Nothing calls it. Measured 2026-12-17:
serve_returns read red for about 5 hours after d575633a4bc3 fixed what it named, because only a hand
re-runs a settled red. And close.sh commits only what house_paths.py selects from the ticket's own plan,
so a seal the reseal wrote beside another component's proof would stay dirty, never committed.

1. commit_all's house staging line, run as written in a scratch git house with ALSO naming a proof
   outside the plan (as the reseal prints it, an absolute path), commits that proof's dirty seal beside
   the ticket's own; a foreign seal whose proof ALSO does not name stays dirty;
2. close.sh's reseal block, run as written with bin/cairn stubbed to print a reseal report, sets ALSO
   to exactly the RESEAL and RED proofs (never the 'ok' or TIMEOUT ones), and it stands after the
   PROVED crossing is read and before the PROVED commit.

    python3 cairn/devices/cc/proofs/test_a_close_reseals_the_reds_its_ticket_names.py   # exit 0 = green
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket f2a3b90c2931

PROVES = {"c8b95b8c8dae": {
    "1": "test_the_close_commits_the_seals_its_reseal_wrote",
    "2": "test_the_close_reseals_what_its_ticket_names_after_proved",
}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cc/scripts/close.sh", "cairn/devices/cc/scripts/house_paths.py"]

OWN = "aaaaaaaaaaaa"
SELECTOR = "cairn/devices/cc/scripts/house_paths.py"
OWN_PROOF, OWN_SEAL = "comp/proofs/test_x.py", "comp/validations/test_x.json"
NAMED_PROOF, NAMED_SEAL = "bus/proofs/test_serve_returns.py", "bus/validations/test_serve_returns.json"
FOREIGN_SEAL = "other/validations/test_y.json"


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=proof", "-c", "user.email=proof@example.invalid", *args],
                       cwd=repo, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"git {args}: {r.stderr}"
    return r.stdout


def _write(root: Path, rel: str, body: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(body, encoding="utf-8")


def _house_line() -> str:
    """commit_all's one house staging line ('cd $C', not 'cd $CC'), continuation lines joined."""
    text = (SCRIPTS / "close.sh").read_text(encoding="utf-8").replace("\\\n", " ")
    body = text.split("commit_all() {", 1)[1].split("\n}", 1)[0]
    lines = [ln.strip() for ln in body.splitlines()
             if re.search(r"cd \$C(?![A-Za-z_])", ln) and "git commit" in ln]
    assert len(lines) == 1, f"close.sh: expected one house staging line, found {lines}"
    return lines[0]


def _commit(also: str) -> tuple[set[str], set[str]]:
    """Run the house line with ALSO as given; return (committed, still dirty)."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        commons = tmp / "CairnCommons"
        plan = {"id": OWN, "writes_to": [OWN_PROOF], "bounds": {"in": [OWN_PROOF], "out": ["the rest"]}}
        _write(commons, f"tickets/{OWN}-a-title.json", json.dumps(plan))
        house = tmp / "cairn"
        house.mkdir()
        _git(house, "init", "-q")
        for rel in (OWN_PROOF, OWN_SEAL, NAMED_PROOF, NAMED_SEAL, FOREIGN_SEAL):
            _write(house, rel, "seed\n")
        _write(house, SELECTOR, (SCRIPTS / "house_paths.py").read_text(encoding="utf-8"))
        _git(house, "add", "-A")
        _git(house, "commit", "-qm", "seed")
        for rel in (OWN_SEAL, NAMED_SEAL, FOREIGN_SEAL):
            with open(house / rel, "a", encoding="utf-8") as f:
                f.write("resealed\n")
        env = {**os.environ, "C": str(house), "CC": str(commons), "ID": OWN, "TRAILER": "",
               "ALSO": also.replace("@HOUSE@", str(house)),
               "GIT_AUTHOR_NAME": "proof", "GIT_AUTHOR_EMAIL": "proof@example.invalid",
               "GIT_COMMITTER_NAME": "proof", "GIT_COMMITTER_EMAIL": "proof@example.invalid"}
        prog = "commit_all() {\n  " + _house_line() + "\n}\ncommit_all \"PROVED\"\n"
        subprocess.run([_BASH, "-c", prog], env=env, capture_output=True, text=True, timeout=120)
        committed = set(_git(house, "show", "--name-only", "--format=", "HEAD").split())
        if _git(house, "log", "-1", "--format=%s").strip() == "seed":
            committed = set()
        left = {ln[3:] for ln in _git(house, "status", "--porcelain", "-uall").splitlines()}
        return committed, left


def test_the_close_commits_the_seals_its_reseal_wrote():
    committed, left = _commit(f"@HOUSE@/{NAMED_PROOF}")
    assert committed == {OWN_SEAL, NAMED_SEAL}, (
        f"committed {sorted(committed)}; expected the ticket's own seal and the seal beside the proof the "
        f"reseal named, {sorted({OWN_SEAL, NAMED_SEAL})}")
    assert FOREIGN_SEAL in left, f"a seal no reseal named was committed or lost: still dirty {sorted(left)}"
    print("the close commits the seal its reseal wrote beside a proof outside the plan, and no other")


_REPORT = """reseal: 4 red proof(s) whose tail ticket aaaaaaaaaaaa names — running each and disposing of what it measures.
  RESEAL  /h/bus/proofs/test_serve_returns.py  (rung 2)
  RED     /h/net/proofs/test_still_red.py  (rung 3 — trouble t-1)
  ok      /h/a/proofs/test_unchanged.py  (seal still reproduces)
  TIMEOUT /h/b/proofs/test_slow.py  (over budget)
"""


def _block() -> tuple[str, list[str]]:
    lines = (SCRIPTS / "close.sh").read_text(encoding="utf-8").splitlines()
    start = next((i for i, ln in enumerate(lines) if "--reseal --named-by $ID" in ln), None)
    assert start is not None, "close.sh never runs 'bin/cairn test --reseal --named-by $ID'"
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("ALSO=")), None)
    assert end is not None, "close.sh's reseal block never sets ALSO from what it resealed"
    return "\n".join(lines[start:end + 1]), lines


def test_the_close_reseals_what_its_ticket_names_after_proved():
    block, lines = _block()
    text = "\n".join(lines)
    at = text.index("--reseal --named-by $ID")
    proved_read = text.index("'-> \\[PROVED\\]'")
    proved_commit = text.index('commit_all "PROVED — $NOTE"')
    assert proved_read < at < proved_commit, (
        "the reseal must run after the PROVED crossing is read and before the PROVED commit "
        f"(offsets: read {proved_read}, reseal {at}, commit {proved_commit})")
    with tempfile.TemporaryDirectory() as t:
        stub = Path(t) / "bin" / "cairn"
        stub.parent.mkdir()
        stub.write_text("#!/bin/bash\ncat <<'EOF'\n" + _REPORT + "EOF\n", encoding="utf-8")
        stub.chmod(0o755)
        prog = f"ID=aaaaaaaaaaaa\nC={t}\n" + block + '\necho "ALSO=[$ALSO]"\n'
        p = subprocess.run([_BASH, "-c", prog], capture_output=True, text=True, timeout=60)
    got = p.stdout.rsplit("ALSO=[", 1)[-1].split("]", 1)[0].split()
    assert got == ["/h/bus/proofs/test_serve_returns.py", "/h/net/proofs/test_still_red.py"], (
        f"ALSO={got}; expected the RESEAL and RED proofs only. stdout={p.stdout[-400:]!r} stderr={p.stderr[-300:]!r}")
    print("close.sh reseals the reds its ticket names after PROVED and carries the RESEAL and RED proofs")


def main() -> int:
    bad = 0
    for t in (test_the_close_commits_the_seals_its_reseal_wrote,
              test_the_close_reseals_what_its_ticket_names_after_proved):
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {t.__name__}\n        {type(exc).__name__}: {str(exc)[:400]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
