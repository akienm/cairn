"""Proof for ticket 7af9b90d1aeb: the commons checks out its records LF on every box.

Measured 2026-12-09 on akienlivingroom (core.autocrlf=true from the system gitconfig): the
commons pinned LF only for the lab and certificates, so 22,285 LF blobs rendered CRLF. A pull
re-rendered ticket 016e15f25c8b's log.jsonl CRLF, the door's next LF append left it w/mixed, the
journal's sha_after (the mixed bytes) never equalled the staged LF blob, and check_staged refused
every commit of that voyage. CairnCommons/.gitattributes now pins '*.json' and '*.jsonl' LF, the
way cairn/.gitattributes:12-13 already does.

1. the_house_attributes_let_a_rendered_log_append_and_commit_lf: a scratch commons with a bare
   origin, core.autocrlf=true in its own config and the HOUSE .gitattributes copied in; a ticket
   log is written through the artifact door and committed; a second clone pulls it (a fresh
   checkout, the rendering a pull makes); one line is appended through the door, staged, and
   check_staged returns no fault; the commit lands and its blob holds 0 CR bytes.
2. without_the_two_lines_the_same_run_reds: the same run with the two eol lines taken out of the
   copied .gitattributes renders the log CRLF, the append leaves it mixed, and check_staged
   refuses. This is the reading a revert of the build gives, run in the proof itself.
3. the_house_commons_reads_its_records_lf: git ls-files --eol over the house commons shows no
   *.json or *.jsonl whose blob is LF rendered CRLF or mixed, and .artifact-journal.jsonl still
   resolves merge=cairn-journal (ticket b7d2e05a1c93).

git runs with GIT_CONFIG_NOSYSTEM=1 and a scratch HOME, so the box's own config cannot steer the
scratch teeth; autocrlf=true is set in each scratch repo's own config, so the teeth bite on Linux.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_the_commons_checks_out_its_records_lf.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "7af9b90d1aeb": {
        "1": "the_house_attributes_let_a_rendered_log_append_and_commit_lf",
        "2": "without_the_two_lines_the_same_run_reds",
        "3": "the_house_commons_reads_its_records_lf",
    },
}

FAILURES: list[str] = []
LOG = "tickets/testing-7af9-fixture.log.jsonl"
EOL_LINES = ("*.json text eol=lf", "*.jsonl text eol=lf")


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:900]}")
    if not ok:
        FAILURES.append(name)


def _house() -> Path:
    """The house commons, through the artifact door's roots (a worktree has none beside it)."""
    try:
        from cairn.tools.artifact import artifact as A
        c = Path(A.roots()["CairnCommons"])
        if (c / ".gitattributes").is_file():
            return c
    except Exception:  # noqa: BLE001 — fall through to the home commons
        pass
    return Path.home() / "dev" / "src" / "CairnCommons"


def _env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"HOME": str(home), "USERPROFILE": str(home), "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0", "XDG_CONFIG_HOME": str(home / ".config")})
    return env


def _git(env: dict, cwd: Path, *args: str, check_rc: bool = True) -> subprocess.CompletedProcess:
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs  # noqa: PLC0415
    r = subprocess.run(["git", "-C", str(cwd), *args], env=env, capture_output=True,
                       **windowless_kwargs(given=("stdout", "stderr")))
    if check_rc and r.returncode != 0:
        raise RuntimeError(f"git {args}: {r.stderr.decode('utf-8', 'replace')}")
    return r


def _line(n: int) -> bytes:
    return (json.dumps({"testing": "7af9b90d1aeb", "n": n}) + "\n").encode("utf-8")


def _run(attrs: bytes, base: Path) -> dict:
    """One world: author commons -> origin -> a fresh clone that appends through the door.

    Returns the fresh clone's rendering, its bytes after the append, check_staged's faults,
    and the committed blob (None when nothing committed)."""
    from cairn.tools.artifact import artifact
    home = base / "home"
    home.mkdir(parents=True)
    env = _env(home)
    origin, author, clone = base / "origin.git", base / "author", base / "CairnCommons"
    _git(env, base, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(env, base, "init", "-q", "-b", "main", str(author))
    for repo in (author,):
        for k, v in (("user.name", "testing-7af9"), ("user.email", "testing-7af9@example.invalid"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", "true")):
            _git(env, repo, "config", k, v)
    (author / ".gitattributes").write_bytes(attrs)
    (author / "tickets").mkdir()
    artifact.set_diagnostic_roots({"CairnCommons": author, "cairn": _REPO, "trail": base / "trail"})
    try:
        artifact.write(author / LOG, _line(1) + _line(2), verb="write", why="testing-7af9 seed")
    finally:
        artifact.set_diagnostic_roots(None)
    _git(env, author, "add", "-A")
    _git(env, author, "commit", "-q", "-m", "testing-7af9 seed")
    _git(env, author, "remote", "add", "origin", str(origin))
    _git(env, author, "push", "-q", "-u", "origin", "main")

    _git(env, base, "-c", "core.autocrlf=true", "clone", "-q", str(origin), str(clone))
    for k, v in (("user.name", "testing-7af9"), ("user.email", "testing-7af9@example.invalid"),
                 ("commit.gpgsign", "false"), ("core.autocrlf", "true")):
        _git(env, clone, "config", k, v)
    p = clone / LOG
    rendered = p.read_bytes()
    out = {"rendered_cr": rendered.count(b"\r"), "faults": None, "blob_cr": None,
           "after_cr": None, "after_lf_only": None}
    saved = dict(os.environ)
    artifact.set_diagnostic_roots({"CairnCommons": clone, "cairn": _REPO, "trail": base / "trail2"})
    try:
        os.environ.clear()
        os.environ.update(env)
        artifact.write(p, rendered + _line(3), verb="write", why="testing-7af9 append")
        after = p.read_bytes()
        out["after_cr"] = after.count(b"\r")
        _git(env, clone, "add", "--", LOG)
        out["faults"] = artifact.check_staged("CairnCommons")
        if not out["faults"]:
            _git(env, clone, "add", "--", ".artifact-journal.jsonl")
            _git(env, clone, "commit", "-q", "--no-verify", "-m", "testing-7af9 append")
            blob = _git(env, clone, "show", f"HEAD:{LOG}").stdout
            out["blob_cr"] = blob.count(b"\r")
            out["blob_lines"] = blob.count(b"\n")
    finally:
        os.environ.clear()
        os.environ.update(saved)
        artifact.set_diagnostic_roots(None)
    return out


def tooth_1(house_attrs: bytes, base: Path) -> None:
    name = PROVES["7af9b90d1aeb"]["1"]
    try:
        missing = [ln for ln in EOL_LINES if ln.encode() not in house_attrs]
        r = _run(house_attrs, base / "with")
        check(name, not missing and r["faults"] == [] and r["blob_cr"] == 0
              and r.get("blob_lines") == 3 and r["after_cr"] == 0, f"missing={missing} {r}")
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_2(house_attrs: bytes, base: Path) -> None:
    name = PROVES["7af9b90d1aeb"]["2"]
    try:
        kept = [ln for ln in house_attrs.splitlines(keepends=True)
                if ln.strip().decode("utf-8", "replace") not in EOL_LINES]
        r = _run(b"".join(kept), base / "without")
        check(name, r["rendered_cr"] > 0 and bool(r["faults"]) and r["after_cr"] > 0,
              f"{r}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_3(house: Path, env: dict) -> None:
    name = PROVES["7af9b90d1aeb"]["3"]
    try:
        r = _git(env, house, "ls-files", "--eol", "-z", "--", "*.json", "*.jsonl")
        bad, total = [], 0
        for rec in r.stdout.decode("utf-8", "surrogateescape").split("\0"):
            if not rec:
                continue
            meta, path = rec.split("\t", 1)
            index_eol, work_eol = meta.split()[:2]
            total += 1
            if index_eol == "i/lf" and work_eol in ("w/crlf", "w/mixed"):
                bad.append(f"{work_eol} {path}")
        m = _git(env, house, "check-attr", "merge", "--", ".artifact-journal.jsonl").stdout
        merge_ok = b".artifact-journal.jsonl: merge: cairn-journal" in m
        check(name, total > 0 and not bad and merge_ok,
              f"house={house} records={total} crlf_or_mixed={len(bad)} first={bad[:5]} "
              f"merge_ok={merge_ok}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    from cairn.tools.scratch.scratch import scratch_dir
    base = scratch_dir("testing-7af9b90d1aeb-commons-lf-")
    try:
        house = _house()
        house_attrs = (house / ".gitattributes").read_bytes().replace(b"\r\n", b"\n")
        home = base / "probe-home"
        home.mkdir()
        tooth_1(house_attrs, base)
        tooth_2(house_attrs, base)
        tooth_3(house, _env(home))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
