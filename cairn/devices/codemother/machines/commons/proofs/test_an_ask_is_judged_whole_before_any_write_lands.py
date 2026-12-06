"""Proof for ticket dd91c1b39456: codemother's commons machine judges every write of an ask with the artifact
door's own refusals before it writes any, so a refused ask leaves nothing on disk.

Measured 2026-12-06: a retire ask of two writes (a measurement record, then a citing ticket) reached
the machine. Its ``_judge`` checked shape, root and HEAD only, so ``_run`` wrote the record through the
artifact door, and only then did the door refuse the ticket as non-canonical (f9ba6c89844d). The record
stood in the house commons, uncommitted and unjournaled by any landed act, under a reply that said
nothing written. The orphans are at ~/.akien/temp/retire-orphans-20261206/. ``artifact.judge``
(ticket 85972dc944bd) raises the door's refusals without writing; the machine's ``_judge`` now calls it
on every write before ``_run`` writes the first.

The world is the one ``test_two_asks_land_as_two_commits_in_arrival_order.py`` builds: a scratch
commons on ``main`` with a bare origin, the artifact door pointed at it, the real ``CommonsGate`` over
it. The gate is built undeferred, so each ask's answer is the call's return.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_an_ask_is_judged_whole_before_any_write_lands.py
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

PROVES = {"dd91c1b39456": {
    "1": "test_an_ask_whose_second_write_is_not_canonical_leaves_the_first_absent",
    "2": "test_the_refusal_is_the_doors_own_words_and_nothing_is_committed",
    "3": "test_an_ask_of_canonical_writes_still_lands_as_one_commit",
}}

_JOURNAL = ".artifact-journal.jsonl"
_FIRST = "ideas/2026-12-06-first.json"
_SECOND = "ideas/2026-12-06-second.json"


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
        self.base = scratch_dir("cairn-commons-judge-whole-proof-")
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

    def ask(self, writes: list[tuple[str, str]]) -> dict:
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=self.participant, roots={"commons": str(self.commons)},
                           deferred=False)
        return gate.queueme({"id": "ask-1", "sender": "builder_a", "verb": "queueme", "body": {
            "writes": [{"path": rel, "verb": "idea", "content": body} for rel, body in writes],
            "why": "builder_a records two ideas"}})

    def journal(self) -> bytes:
        j = self.commons / _JOURNAL
        return j.read_bytes() if j.exists() else b""

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def _canonical(doc) -> str:
    return json.dumps(doc, indent=2) + "\n"


_BAD = json.dumps({"id": "second", "text": "b"}, indent=1) + "\n"


def test_an_ask_whose_second_write_is_not_canonical_leaves_the_first_absent():
    w = _World()
    try:
        got = w.ask([(_FIRST, _canonical({"id": "first", "text": "a"})), (_SECOND, _BAD)])
        assert got and got.get("accepted") is False, f"the ask was accepted: {got}"
        assert not (w.commons / _FIRST).exists(), \
            "the first write landed before the second was refused (the 2026-12-06 orphan)"
        assert not (w.commons / _SECOND).exists(), "the refused write landed"
        assert w.journal() == b"", f"a refused ask journaled: {w.journal()[:200]!r}"
    finally:
        w.close()


def test_the_refusal_is_the_doors_own_words_and_nothing_is_committed():
    w = _World()
    try:
        got = w.ask([(_FIRST, _canonical({"id": "first", "text": "a"})), (_SECOND, _BAD)])
        from cairn.tools.artifact import artifact
        try:
            artifact.judge(w.commons / _SECOND, _BAD, verb="idea")
            door = None
        except artifact.Refused as exc:
            door = str(exc)
        assert door, "the door admitted a non-canonical record; the world is wrong"
        assert got.get("refusal") == "Refused" and got.get("reason") == door, \
            f"the machine's reason is not the door's: {got.get('reason')!r} vs {door!r}"
        assert _git(w.commons, "rev-list", "--count", "HEAD") == "1\n", "a refused ask committed"
        assert _git(w.commons, "status", "--porcelain") == "", "a refused ask left dirt"
    finally:
        w.close()


def test_an_ask_of_canonical_writes_still_lands_as_one_commit():
    w = _World()
    try:
        got = w.ask([(_FIRST, _canonical({"id": "first", "text": "a"})),
                     (_SECOND, _canonical({"id": "second", "text": "b"}))])
        assert got and got.get("accepted") is True and got.get("sha"), f"refused: {got}"
        _git(w.commons, "fetch", "-q", "origin")
        assert _git(w.commons, "rev-parse", "origin/main").strip() == got["sha"], got
        landed = sorted(_git(w.commons, "show", "--name-only", "--format=", got["sha"]).split())
        assert landed == sorted([_FIRST, _SECOND, _JOURNAL]), landed
    finally:
        w.close()


if __name__ == "__main__":
    failed = 0
    for name in PROVES["dd91c1b39456"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs and says what it saw
            failed += 1
            print(f"  FAIL  {name}  — {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    raise SystemExit(1 if failed else 0)
