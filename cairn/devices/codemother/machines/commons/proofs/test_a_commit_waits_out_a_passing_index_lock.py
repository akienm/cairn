"""Proof for ticket 40c5ec473f7a: codemother's commons machine waits a bounded time for an
index.lock another git process holds, so a decided act's records land with it; a lock that
outlasts the wait still refuses as before.

Measured 2026-12-28: c709647fa594's PROVED close at 10:24:37 was refused because the commons
machine's commit met .git/index.lock ('File exists'), held by a git process outside its FIFO. The
certificate of a decided crossing stood untracked until a commit-only ask landed it at 4dd69000e.

The world is the one ``test_an_ask_is_judged_whole_before_any_write_lands.py`` builds: a scratch
commons on ``main`` with a bare origin, the artifact door pointed at it, the real ``CommonsGate``
over it, undeferred. The other git process is stood in for by the file it would hold:
``.git/index.lock``, made before the ask and, in tooth 1, removed by a thread after a delay. The
machine's wait is its module constant ``LOCK_WAIT_S``, shrunk here so the refusal tooth is quick.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_a_commit_waits_out_a_passing_index_lock.py
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"40c5ec473f7a": {
    "1": "test_a_lock_released_within_the_wait_lands_as_one_commit",
    "2": "test_a_lock_held_past_the_wait_still_refuses_naming_index_lock",
}}

_JOURNAL = ".artifact-journal.jsonl"
_IDEA = "ideas/2026-12-29-locked.json"
_BODY = json.dumps({"id": "locked", "text": "a"}, indent=2) + "\n"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    def __init__(self) -> None:
        self.posts: list[dict] = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"post-{len(self.posts)}"}


class _World:
    """A scratch commons on main with a bare origin, the door pointed at it."""

    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-index-lock-proof-")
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
        self.lock = self.commons / ".git" / "index.lock"

    def ask(self) -> dict:
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=self.participant, roots={"commons": str(self.commons)},
                           deferred=False)
        return gate.queueme({"id": "ask-1", "sender": "builder_a", "verb": "queueme", "body": {
            "writes": [{"path": _IDEA, "verb": "idea", "content": _BODY}],
            "why": "builder_a records an idea while another git holds the index"}})

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        with contextlib.suppress(FileNotFoundError):
            self.lock.unlink()
        shutil.rmtree(self.base, ignore_errors=True)


@contextlib.contextmanager
def _wait_of(seconds: float):
    """Set the machine's lock wait for one tooth; put it back (or take it away) after."""
    from cairn.devices.codemother.machines.commons import gate as G
    had = hasattr(G, "LOCK_WAIT_S")
    saved = getattr(G, "LOCK_WAIT_S", None)
    G.LOCK_WAIT_S = seconds
    try:
        yield
    finally:
        if had:
            G.LOCK_WAIT_S = saved
        else:
            del G.LOCK_WAIT_S


def test_a_lock_released_within_the_wait_lands_as_one_commit():
    w = _World()
    try:
        w.lock.write_text("", encoding="utf-8")
        releaser = threading.Timer(1.0, lambda: w.lock.unlink())
        with _wait_of(20.0):
            began = time.monotonic()
            releaser.start()
            got = w.ask()
            elapsed = time.monotonic() - began
        releaser.join()
        assert got and got.get("accepted") is True and got.get("sha"), \
            f"the ask was refused over a lock released after 1 s ({elapsed:.2f}s in): {got}"
        _git(w.commons, "fetch", "-q", "origin")
        assert _git(w.commons, "rev-parse", "origin/main").strip() == got["sha"], got
        assert _git(w.commons, "rev-list", "--count", "HEAD") == "2\n", "not exactly one commit"
        landed = sorted(_git(w.commons, "show", "--name-only", "--format=", got["sha"]).split())
        assert landed == sorted([_IDEA, _JOURNAL]), landed
        assert _git(w.commons, "status", "--porcelain") == "", "the commons was left dirty"
    finally:
        w.close()


def test_a_lock_held_past_the_wait_still_refuses_naming_index_lock():
    w = _World()
    try:
        w.lock.write_text("", encoding="utf-8")
        with _wait_of(1.0):
            began = time.monotonic()
            got = w.ask()
            elapsed = time.monotonic() - began
        assert got and got.get("accepted") is False, f"the ask landed past a held lock: {got}"
        assert got.get("refusal") == "CommitFailed", got
        assert "index.lock" in (got.get("reason") or ""), \
            f"the refusal does not name index.lock: {got.get('reason')!r}"
        assert elapsed < 15.0, f"the wait was not bounded by LOCK_WAIT_S ({elapsed:.2f}s)"
        assert w.lock.exists(), "the machine removed a lock it does not hold"
        assert _git(w.commons, "rev-list", "--count", "HEAD") == "1\n", "a refused ask committed"
        assert not (w.commons / _IDEA).exists(), "the refused write stood in the commons"
    finally:
        w.close()


if __name__ == "__main__":
    failed = 0
    for name in PROVES["40c5ec473f7a"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs and says what it saw
            failed += 1
            print(f"  FAIL  {name}  — {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    raise SystemExit(1 if failed else 0)
