"""Proof for ticket 1637f5de4e87: codemother's commons machine takes each write as a request and
lands it as its own commit.

Measured 2026-11-28: three CC sessions wrote the one house commons tree (the Dell's
~/dev/src/CairnCommons) and idled on each other's dirt. Outline 9.4.15 makes codemother the one
writer there. A builder asks ``devices/codemother/0/machines/commons/queueme`` with
``{"writes": [{"path", "verb", "content"}], "why"}``, and one worker per process lands each ask
through the artifact door, commits only its paths, pulls, pushes, and answers by ``reply_to``.

The world. A scratch commons is a git repo on ``main`` with a bare origin, and the artifact door
is pointed at it (``set_diagnostic_roots({"CairnCommons": ...})``). That makes its ``ideas/*.json``
records of truth under the live jurisdiction rules, so each write is journaled as a real one would
be. The gate is the real ``CommonsGate``, built ``deferred`` as the shim builds it, with
``roots={"commons": <scratch>}``. Its participant is a stub that records every post. Tooth 5
reads the shim's own ``declared_machines``.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_two_asks_land_as_two_commits_in_arrival_order.py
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

PROVES = {"1637f5de4e87": {
    "1": "test_two_queued_asks_land_as_two_commits_on_origin_in_arrival_order",
    "2": "test_an_unrelated_dirty_file_stays_out_of_both_commits_and_stays_dirty",
    "3": "test_each_asker_hears_its_own_sha_by_reply_to_and_the_sha_is_on_origin_main",
    "4": "test_an_outside_path_or_a_commons_off_main_is_refused_and_nothing_lands",
    "5": "test_the_shim_declares_the_commons_gate_deferred",
}}

_JOURNAL = ".artifact-journal.jsonl"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    """Records every post the gate makes, in order."""

    def __init__(self) -> None:
        self.posts: list[dict] = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"post-{len(self.posts)}"}


class _World:
    """A scratch commons on main with a bare origin, the door pointed at it."""

    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-proof-")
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

    def gate(self):
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        return CommonsGate(participant=self.participant, roots={"commons": str(self.commons)},
                           deferred=True)

    def ask(self, gate, n: int, sender: str, rel: str, doc: dict) -> str:
        eid = f"ask-{n}"
        got = gate.queueme({"id": eid, "sender": sender, "verb": "queueme", "body": {
            "writes": [{"path": rel, "verb": "idea",
                        "content": json.dumps(doc, indent=2) + "\n"}],
            "why": f"{sender} records {rel}"}})
        assert got is None, f"a deferred gate answers by reply_to, not in the call: {got}"
        return eid

    def settle(self) -> None:
        from cairn.devices.codemother.machines.commons import gate as g
        g.settled()

    def origin_log(self) -> list[tuple[str, list[str]]]:
        """``[(sha, [paths])]`` on origin/main after the seed, oldest first."""
        _git(self.commons, "fetch", "-q", "origin")
        shas = _git(self.commons, "rev-list", "--reverse", "origin/main").split()[1:]
        return [(s, sorted(_git(self.commons, "show", "--name-only", "--format=", s).split()))
                for s in shas]

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def _two_asks():
    w = _World()
    g = w.gate()
    first = w.ask(g, 1, "builder_a", "ideas/2026-11-28-first.json", {"id": "first", "text": "a"})
    second = w.ask(g, 2, "builder_b", "ideas/2026-11-28-second.json", {"id": "second", "text": "b"})
    return w, first, second


def test_two_queued_asks_land_as_two_commits_on_origin_in_arrival_order():
    w, _, _ = _two_asks()
    try:
        w.settle()
        log = w.origin_log()
        assert len(log) == 2, f"two asks, two commits on origin; found {log}"
        (_, p1), (_, p2) = log
        assert p1 == sorted(["ideas/2026-11-28-first.json", _JOURNAL]), p1
        assert p2 == sorted(["ideas/2026-11-28-second.json", _JOURNAL]), p2
        for sha, who in zip((s for s, _ in log), ("builder_a", "builder_b")):
            body = _git(w.commons, "show", "-s", "--format=%B", sha)
            assert "Commons-Writer: codemother" in body, body
            assert f"Asked-by: {who}" in body, body
    finally:
        w.close()


def test_an_unrelated_dirty_file_stays_out_of_both_commits_and_stays_dirty():
    w = _World()
    try:
        dirt = w.commons / "ideas" / "2026-11-28-someone-elses.json"
        dirt.write_text('{"id": "dirt"}\n', encoding="utf-8")
        (w.commons / "README").write_text("edited by a hand\n", encoding="utf-8")
        g = w.gate()
        w.ask(g, 1, "builder_a", "ideas/2026-11-28-first.json", {"id": "first"})
        w.ask(g, 2, "builder_b", "ideas/2026-11-28-second.json", {"id": "second"})
        w.settle()
        touched = {p for _, ps in w.origin_log() for p in ps}
        assert dirt.name not in {Path(p).name for p in touched}, touched
        assert "README" not in touched, touched
        status = _git(w.commons, "status", "--porcelain")
        assert "README" in status and dirt.name in status, status
    finally:
        w.close()


def test_each_asker_hears_its_own_sha_by_reply_to_and_the_sha_is_on_origin_main():
    w, first, second = _two_asks()
    try:
        w.settle()
        replies = {p["reply_to"]: p for p in w.participant.posts}
        assert set(replies) == {first, second}, w.participant.posts
        assert replies[first]["to"] == "builder_a" and replies[second]["to"] == "builder_b"
        on_origin = [s for s, _ in w.origin_log()]
        for eid, sha in ((first, on_origin[0]), (second, on_origin[1])):
            body = replies[eid]["body"]
            assert body["accepted"] is True, body
            assert body["sha"] == sha, (body, on_origin)
    finally:
        w.close()


def test_an_outside_path_or_a_commons_off_main_is_refused_and_nothing_lands():
    w = _World()
    try:
        g = w.gate()
        outside = w.base / "elsewhere.json"
        w.ask(g, 1, "builder_a", "../elsewhere.json", {"id": "out"})
        w.settle()
        body = w.participant.posts[-1]["body"]
        assert body["accepted"] is False and "elsewhere.json" in body["reason"], body
        assert not outside.exists(), "a refused write left a file outside the commons"
        _git(w.commons, "checkout", "-q", "-b", "a-builders-branch")
        w.ask(g, 2, "builder_b", "ideas/2026-11-28-second.json", {"id": "second"})
        w.settle()
        body = w.participant.posts[-1]["body"]
        assert body["accepted"] is False and "main" in body["reason"], body
        assert not (w.commons / "ideas" / "2026-11-28-second.json").exists(), "written off main"
        assert w.origin_log() == [], "a refused ask committed"
        assert _git(w.commons, "rev-list", "--count", "HEAD") == "1\n", "a refused ask committed"
    finally:
        w.close()


def test_the_shim_declares_the_commons_gate_deferred():
    from cairn.devices.codemother.shim import CodeMotherDevice
    shim = CodeMotherDevice.__new__(CodeMotherDevice)
    shim._bus = None
    machines = shim.declared_machines()
    assert "commons" in machines, sorted(machines)
    assert getattr(machines["commons"], "_deferred", False) is True, machines["commons"]


def main() -> int:
    failed = 0
    for name in PROVES["1637f5de4e87"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['1637f5de4e87']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
