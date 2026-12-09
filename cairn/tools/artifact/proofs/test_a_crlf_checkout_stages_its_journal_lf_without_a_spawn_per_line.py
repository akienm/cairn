"""Proof for ticket 386108baad6e: a commit's journal reads a CRLF checkout at its committed lines.

Measured 2026-12-09 on akienlivingroom (git for Windows, core.autocrlf=true): the commons working
journal (13,691 lines) was checked out CRLF while HEAD's was LF, so in ``_journal_for_the_commit``
no working line equalled HEAD's. Every line spawned a ``git cat-file`` (13,232 spawns, 1062.77s
in a read-only run), the pre-commit hook took 10m41s and 12m00s a commit against 1.155s on Linux,
and because the composed blob was staged through ``hash-object --stdin`` (no clean filter),
commit c68cde7c8 carried 13,678 CR bytes in its journal.

Each tooth runs in its own scratch git repo:

1  over an N=200-line journal committed LF and rendered CRLF in the working tree, with one record
   changed and staged, ``_journal_for_the_commit`` spawns one ``git cat-file`` per CHANGED line
   (not one per line) and finishes under a second;
2  the bytes it returns carry no CR and equal what it returns over the same journal rendered LF;
3  the live symptom: a clone under core.autocrlf=true pulls (``pull --rebase --autostash``) a
   commit that touched the journal, which re-checks the journal out CRLF; the next commit through
   the installed hook, of one record while another journaled record stays unstaged, lands within
   the budget and its committed journal carries 0 CR bytes.

Teeth 1 and 3 red on Windows only when the fold is reverted (hollow): tooth 1 on the spawn count,
tooth 3 on the CR count (hash-object writes the CRLF lines as they are).

Run: bin/cairn test cairn/tools/artifact/proofs/test_a_crlf_checkout_stages_its_journal_lf_without_a_spawn_per_line.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {"386108baad6e": {
    "1": "test_a_crlf_checkout_spawns_no_cat_file_per_unchanged_line",
    "2": "test_the_journal_for_the_commit_is_lf_and_equals_the_lf_reading",
    "3": "test_a_commit_after_a_crlf_pull_lands_fast_and_carries_no_cr"}}

JOURNAL = ".artifact-journal.jsonl"
N = 200
COMMIT_BUDGET_S = 60.0   # the measured fault was 10-12 minutes; a healthy hook here runs in seconds


def _run(args, cwd: Path, env: dict, stdin: str | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(args, cwd=str(cwd), env=env, capture_output=True,
                       input=None if stdin is None else stdin.encode("utf-8"))
    return subprocess.CompletedProcess(r.args, r.returncode, r.stdout.decode("utf-8", "replace"),
                                       r.stderr.decode("utf-8", "replace"))


def _out(root: Path, env: dict, *args: str) -> str:
    r = _run(["git", "-C", str(root), *args], root, env)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def _blob(root: Path, env: dict, spec: str) -> bytes:
    r = subprocess.run(["git", "-C", str(root), "show", spec], env=env, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"git show {spec}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout


def _env(tmp: Path, root: Path) -> dict:
    from cairn.tools.scratch.scratch import home_env
    env = {k: v for k, v in home_env(tmp).items() if not k.startswith("GIT_")}
    env.update({"PYTHONPATH": str(REPO), "CAIRN_REPO": str(REPO),
                "CAIRN_ARTIFACT_ROOTS": json.dumps({"CairnCommons": str(root), "parked": str(tmp / "parked")}),
                "GIT_CONFIG_NOSYSTEM": "1"})
    return env


def _init(root: Path, env: dict, autocrlf: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _out(root, env, "init", "-q")
    for k, v in (("user.email", "proof@cairn"), ("user.name", "proof"), ("commit.gpgsign", "false"),
                 ("core.autocrlf", autocrlf)):
        _out(root, env, "config", k, v)


def _line(path: str, data: bytes) -> str:
    return json.dumps({"path": path, "sha_after": hashlib.sha256(data).hexdigest()}) + "\n"


def _two_hundred(label: str):
    """A scratch repo whose HEAD holds N records and an LF journal naming them; record 7 then
    changed and staged, its working journal line rewritten. Returns (root, env, lf journal text)."""
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = Path(scratch_dir(f"testing-386108baad6e-{label}-"))
    root = tmp / "CairnCommons"
    env = _env(tmp, root)
    _init(root, env, "false")
    (root / "ideas").mkdir()
    lines = []
    for i in range(N):
        data = f'{{"id": {i}}}\n'.encode()
        (root / "ideas" / f"r{i}.json").write_bytes(data)
        lines.append(_line(f"ideas/r{i}.json", data))
    (root / JOURNAL).write_bytes("".join(lines).encode())
    _out(root, env, "add", "-A")
    _out(root, env, "commit", "-q", "--no-verify", "-m", "fixture")
    data = b'{"id": 7, "v": 1}\n'
    (root / "ideas" / "r7.json").write_bytes(data)
    _out(root, env, "add", "--", "ideas/r7.json")
    lines[7] = _line("ideas/r7.json", data)
    return root, env, "".join(lines)


def _compose(root: Path, env: dict, journal_bytes: bytes) -> tuple[bytes, int, float]:
    """``_journal_for_the_commit`` over the given working bytes: (output, cat-file spawns, seconds)."""
    from cairn.tools.artifact import artifact as A
    (root / JOURNAL).write_bytes(journal_bytes)
    real = subprocess.run
    spawns = []

    def counting(args, *a, **k):
        if any(str(x) == "cat-file" for x in args):
            spawns.append(args)
        return real(args, *a, **k)

    subprocess.run = counting
    try:
        t0 = time.perf_counter()
        out = A._journal_for_the_commit(root, root / JOURNAL)
        dt = time.perf_counter() - t0
    finally:
        subprocess.run = real
    return out, len(spawns), dt


def test_a_crlf_checkout_spawns_no_cat_file_per_unchanged_line():
    root, env, lf = _two_hundred("t1")
    crlf = lf.replace("\n", "\r\n").encode()
    assert crlf.count(b"\r") == N, "fixture: the working journal is not rendered CRLF"
    _out_bytes, spawns, dt = _compose(root, env, crlf)
    assert spawns <= 1, (f"{spawns} git cat-file spawns over a CRLF journal of {N} lines with one "
                         f"changed: an unchanged line is costing a spawn")
    assert dt < 1.0, f"_journal_for_the_commit took {dt:.2f}s over {N} lines"


def test_the_journal_for_the_commit_is_lf_and_equals_the_lf_reading():
    root, env, lf = _two_hundred("t2")
    from_lf, _, _ = _compose(root, env, lf.encode())
    from_crlf, _, _ = _compose(root, env, lf.replace("\n", "\r\n").encode())
    cr = from_crlf.count(b"\r")
    assert cr == 0, f"the composed journal carries {cr} CR bytes"
    assert from_crlf == from_lf, "the CRLF reading composed a different journal from the LF reading"
    assert _line("ideas/r7.json", b'{"id": 7, "v": 1}\n').encode() in from_lf, \
        "fixture: the staged record's new line is not in the composed journal"


def _door_write(root: Path, env: dict, rel: str, doc: dict) -> None:
    r = _run([sys.executable, "-m", "cairn.tools.artifact", "write", str(root / rel), "--verb", "cast",
              "--why", "proof fixture", "--stdin"], REPO, env, stdin=json.dumps(doc, indent=2) + "\n")
    if r.returncode:
        raise RuntimeError(f"door write {rel}: {r.stderr.strip()[-300:]}")


def test_a_commit_after_a_crlf_pull_lands_fast_and_carries_no_cr():
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = Path(scratch_dir("testing-386108baad6e-t3-"))
    up, root = tmp / "upstream", tmp / "CairnCommons"
    env = _env(tmp, root)
    upenv = {**env, "CAIRN_ARTIFACT_ROOTS": json.dumps({"CairnCommons": str(up), "parked": str(tmp / "parked")})}
    _init(up, upenv, "false")
    (up / "ideas").mkdir()
    for i in range(5):
        _door_write(up, upenv, f"ideas/r{i}.json", {"id": i})
    _out(up, upenv, "add", "-A")
    _out(up, upenv, "commit", "-q", "--no-verify", "-m", "fixture")
    _out(tmp, env, "clone", "-q", "-c", "core.autocrlf=true", str(up), str(root))
    for k, v in (("user.email", "proof@cairn"), ("user.name", "proof"), ("commit.gpgsign", "false")):
        _out(root, env, "config", k, v)
    r = _run([sys.executable, "-m", "cairn.tools.artifact", "install-hook", "CairnCommons"], REPO, env)
    assert r.returncode == 0 and (root / ".git" / "hooks" / "pre-commit").exists(), \
        f"install-hook: {r.stdout.strip()} {r.stderr.strip()[-300:]}"
    _door_write(up, upenv, "ideas/up.json", {"id": "up"})              # upstream moves the journal
    _out(up, upenv, "add", "-A")
    _out(up, upenv, "commit", "-q", "--no-verify", "-m", "upstream")
    _out(root, env, "pull", "-q", "--rebase", "--autostash")
    assert (root / JOURNAL).read_bytes().count(b"\r") > 0, \
        "fixture: the pull did not re-check the journal out CRLF"
    _door_write(root, env, "ideas/mine.json", {"id": "mine"})          # the commit's own record
    _door_write(root, env, "ideas/later.json", {"id": "later"})        # journaled, left unstaged
    _out(root, env, "add", "--", "ideas/mine.json")
    t0 = time.perf_counter()
    r = _run(["git", "-C", str(root), "commit", "-q", "-m", "mine", "--", "ideas/mine.json"], root, env)
    dt = time.perf_counter() - t0
    assert r.returncode == 0, f"the commit was refused: {(r.stdout + r.stderr)[-600:]}"
    committed = _blob(root, env, f"HEAD:{JOURNAL}")
    cr = committed.count(b"\r")
    assert cr == 0, f"the committed journal carries {cr} CR bytes"
    paths = [json.loads(x)["path"] for x in committed.decode().splitlines() if x.strip()]
    assert "ideas/mine.json" in paths and "ideas/later.json" not in paths, paths
    assert dt < COMMIT_BUDGET_S, f"the commit took {dt:.1f}s"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
