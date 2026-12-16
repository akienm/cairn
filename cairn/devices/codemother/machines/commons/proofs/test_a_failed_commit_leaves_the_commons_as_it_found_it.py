"""Proof for ticket 14f41609818f: when codemother's commons machine cannot commit an ask's writes, it
puts every path it wrote back as it found it, through the artifact door, and says why in its refusal.

Measured 2026-12-16: the 23:00 tester run cast red ticket d3e725534993 through the cast door, one ask of
this machine. ``_run`` wrote the ticket and its .state.json through ``artifact.write`` and then ``git
commit`` failed; ``_settle`` answered ``accepted: false`` with the RuntimeError, and the two files stood in
the house commons, uncommitted, until a hand landed them at 17d895294 the next morning. The module doc
says "REFUSED, AND NOTHING WRITTEN"; that held for a judged refusal (dd91c1b39456) and not for a refused
commit. The commit's stderr was recorded nowhere, so the cause of that failure is not recorded; this
ticket makes the next one recorded.

The rollback goes through the door, so the journal index never loses a line: each path's newest entry
becomes the rollback (``remove`` for a path HEAD lacks, the HEAD bytes rewritten for one it holds), its
why naming the failed commit, and the next landed ask commits it with the journal (Law 7).

The world is the one ``test_an_ask_is_judged_whole_before_any_write_lands.py`` builds, plus a
pre-commit hook that refuses.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_a_failed_commit_leaves_the_commons_as_it_found_it.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"14f41609818f": {
    "1": "test_a_refused_commit_leaves_every_written_path_as_head_holds_it",
    "2": "test_the_refusal_carries_the_commits_own_words",
    "3": "test_the_journal_keeps_the_write_and_its_rollback",
    "4": "test_the_next_ask_lands_the_rollback_with_its_own_writes",
}}

_JOURNAL = ".artifact-journal.jsonl"
_TRACKED = "ideas/2026-12-16-tracked.json"
_NEW = "ideas/2026-12-16-new.json"
_LATER = "ideas/2026-12-16-later.json"
_MARK = "HOOK-REFUSES-14f41609818f"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _canonical(doc) -> str:
    return json.dumps(doc, indent=2) + "\n"


class _Participant:
    def __init__(self) -> None:
        self.posts: list[dict] = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"post-{len(self.posts)}"}


class _World:
    """A scratch commons on main with a bare origin, one tracked idea landed by the machine, and a
    pre-commit hook that refuses every commit until it is lifted."""

    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-failed-commit-proof-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        (self.commons / "ideas").mkdir()
        (self.commons / "README").write_text("scratch commons\n", encoding="utf-8")
        _git(self.commons, "add", "README")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO_ROOT})
        self.participant = _Participant()
        self.tracked_bytes = _canonical({"id": "tracked", "text": "as HEAD holds it"})
        got = self.ask([(_TRACKED, self.tracked_bytes)], "seed the tracked idea")
        assert got.get("accepted") is True, f"the world's seed ask was refused: {got}"
        self.head = _git(self.commons, "rev-parse", "HEAD").strip()
        self.hook = self.commons / ".git" / "hooks" / "pre-commit"
        self.hook.write_text(f"#!/bin/sh\necho '{_MARK}: this commit is refused' >&2\nexit 1\n",
                             encoding="utf-8")
        self.hook.chmod(0o755)

    def ask(self, writes: list[tuple[str, str]], why: str) -> dict:
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=self.participant, roots={"commons": str(self.commons)},
                           deferred=False)
        try:
            return gate.queueme({"id": "ask-1", "sender": "builder_a", "verb": "queueme", "body": {
                "writes": [{"path": rel, "verb": "idea", "content": body} for rel, body in writes],
                "why": why}})
        except Exception as exc:  # noqa: BLE001 — an undeferred raise is what _settle would answer
            return {"accepted": False, "refusal": type(exc).__name__, "reason": str(exc)}

    def refused_ask(self) -> dict:
        return self.ask([(_NEW, _canonical({"id": "new", "text": "a"})),
                         (_TRACKED, _canonical({"id": "tracked", "text": "changed"}))],
                        "builder_a records a new idea and changes the tracked one")

    def index(self) -> dict:
        jp = self.commons / _JOURNAL
        out = {}
        for line in jp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                out[e["path"]] = e
        return out

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_refused_commit_leaves_every_written_path_as_head_holds_it():
    w = _World()
    try:
        got = w.refused_ask()
        assert got.get("accepted") is False, f"an ask whose commit was refused was accepted: {got}"
        assert not (w.commons / _NEW).exists(), \
            "the new idea stands after its commit was refused (d3e725534993's dirt)"
        assert (w.commons / _TRACKED).read_text(encoding="utf-8") == w.tracked_bytes, \
            "the tracked idea does not read as HEAD holds it after its commit was refused"
        assert _git(w.commons, "rev-parse", "HEAD").strip() == w.head, "a refused ask moved HEAD"
        staged = _git(w.commons, "diff", "--cached", "--name-only").split()
        assert staged == [], f"a refused ask left paths staged: {staged}"
        dirt = sorted(l[3:] for l in _git(w.commons, "status", "--porcelain").splitlines())
        assert dirt in ([], [_JOURNAL]), f"a refused ask left more than its journal: {dirt}"
    finally:
        w.close()


def test_the_refusal_carries_the_commits_own_words():
    w = _World()
    try:
        got = w.refused_ask()
        reason = str(got.get("reason") or "")
        assert got.get("refusal") == "CommitFailed", \
            f"a failed commit is not refused as CommitFailed (a bare RuntimeError says nothing was put back): {got}"
        assert _MARK in reason, f"the refusal does not carry the hook's stderr: {got}"
        said, _, _ = reason.partition(" — ")
        assert "put back" in said and _NEW in said and _TRACKED in said, \
            f"the refusal does not name the paths it put back, apart from git's own words: {reason!r}"
        assert sorted(got.get("put_back") or []) == sorted([_NEW, _TRACKED]), \
            f"the reply's put_back is not the two paths written: {got.get('put_back')}"
    finally:
        w.close()


def test_the_journal_keeps_the_write_and_its_rollback():
    w = _World()
    try:
        before = w.index()
        w.refused_ask()
        after = w.index()
        assert set(before) <= set(after), \
            f"the journal lost a path's line: {sorted(set(before) - set(after))}"
        new = after.get(_NEW)
        assert new is not None, "the journal has no line for the new idea: the write left no record"
        assert new.get("sha_after") == "absent" and "commit" in new.get("why", ""), \
            f"the new idea's newest line is not a rollback naming the failed commit: {new}"
        tr = after[_TRACKED]
        assert tr.get("entry") != before[_TRACKED].get("entry"), \
            "the tracked idea's line was put back as HEAD held it: the write and its rollback left no record"
        import hashlib
        assert tr.get("sha_after") == hashlib.sha256(w.tracked_bytes.encode()).hexdigest(), \
            f"the tracked idea's newest line does not end at HEAD's bytes: {tr}"
        assert "commit" in tr.get("why", "") and _MARK in tr.get("why", ""), \
            f"the tracked idea's rollback line does not say why: {tr.get('why')!r}"
    finally:
        w.close()


def test_the_next_ask_lands_the_rollback_with_its_own_writes():
    w = _World()
    try:
        w.refused_ask()
        w.hook.unlink()
        got = w.ask([(_LATER, _canonical({"id": "later", "text": "c"}))], "builder_a records a later idea")
        assert got.get("accepted") is True and got.get("sha"), f"the next ask was refused: {got}"
        assert _git(w.commons, "status", "--porcelain") == "", "the commons is not clean after the next ask"
        landed = _git(w.commons, "show", f"{got['sha']}:{_JOURNAL}")
        assert _MARK in landed, "the next commit's journal does not carry the rollback's why"
        names = sorted(_git(w.commons, "show", "--name-only", "--format=", got["sha"]).split())
        assert names == sorted([_LATER, _JOURNAL]), f"the next commit carried {names}"
    finally:
        w.close()


if __name__ == "__main__":
    failed = 0
    for name in PROVES["14f41609818f"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs and says what it saw
            failed += 1
            print(f"  FAIL  {name}  — {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    raise SystemExit(1 if failed else 0)
