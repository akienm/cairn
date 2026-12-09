"""Proof for ticket f395dba8d24b: codemother's commons machine lands a removal in the same commit as the
writes it rides with.

Measured 2026-12-09: ticket 09b1565a2045 must route the recompile gate's lab output through this machine
(outline 9.4.15, the one writer of the house commons), and copy_to_lab deletes stale lab copies, but
``_judge`` refused any content that was not text and ``_run`` could only write. A write whose content is
null is now a removal. Only a path outside the record door's jurisdiction may be removed this way (the
derived intentions-congruency-lab); a record's removal keeps its own door.

The world is the one ``test_two_asks_land_as_two_commits_in_arrival_order.py`` builds: a scratch commons
on ``main`` with a bare origin, the artifact door pointed at it, the real ``CommonsGate`` over it, built
undeferred so each ask's answer is the call's return.

    bin/cairn test cairn/devices/codemother/machines/commons/proofs/test_a_removal_rides_the_same_commit.py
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

PROVES = {"f395dba8d24b": {
    "1": "test_a_removal_and_a_write_land_as_one_commit",
    "2": "test_a_record_removal_is_refused_whole",
    "3": "test_a_removal_of_nothing_or_outside_is_refused_whole",
    "4": "test_the_client_carries_a_removal",
}}

_LAB = "intentions-congruency-lab"
_STALE = f"{_LAB}/gone--intention+why.json"
_KEPT = f"{_LAB}/kept--intention+why.json"
_IDEA = "ideas/2026-12-09-seed.json"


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
    """A scratch commons on main with a bare origin, a committed lab and idea, the door pointed at it."""

    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-removal-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        (self.commons / _LAB).mkdir()
        (self.commons / "ideas").mkdir()
        (self.commons / _STALE).write_text('{"what": "a charter since deleted"}\n', encoding="utf-8")
        (self.commons / _KEPT).write_text('{"what": "old"}\n', encoding="utf-8")
        (self.commons / _IDEA).write_text(json.dumps({"id": "seed", "text": "a"}, indent=2) + "\n",
                                          encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO_ROOT})
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        self.gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)},
                                deferred=False)

    def ask(self, writes: list[dict]) -> dict:
        return self.gate.queueme({"id": "ask-1", "sender": "proof", "verb": "queueme",
                                  "body": {"writes": writes, "why": "a lab recompile"}})

    def head(self) -> str:
        return _git(self.commons, "rev-parse", "HEAD").strip()

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_removal_and_a_write_land_as_one_commit():
    w = _World()
    try:
        before = w.head()
        got = w.ask([{"path": _KEPT, "verb": "lab", "content": '{"what": "new"}\n'},
                     {"path": _STALE, "verb": "lab", "content": None}])
        assert got.get("accepted") is True, f"the ask must land: {got}"
        assert _STALE in got["paths"] and _KEPT in got["paths"], f"the reply names both: {got}"
        log = _git(w.commons, "rev-list", f"{before}..HEAD").split()
        assert len(log) == 1, f"one act, one commit; found {log}"
        changed = _git(w.commons, "show", "--name-status", "--format=", log[0])
        assert f"D\t{_STALE}" in changed, f"the commit removes the stale copy: {changed!r}"
        assert f"M\t{_KEPT}" in changed, f"the same commit writes the kept copy: {changed!r}"
        assert not (w.commons / _STALE).exists(), "the stale copy is gone from the tree"
        status = _git(w.commons, "status", "--porcelain").strip()
        assert status == "", f"the commons tree is clean after the ask: {status!r}"
        _git(w.commons, "fetch", "-q", "origin")
        assert _git(w.commons, "rev-parse", "origin/main").strip() == w.head(), "and it was pushed"
    finally:
        w.close()


def test_a_record_removal_is_refused_whole():
    w = _World()
    try:
        before = w.head()
        got = w.ask([{"path": _KEPT, "verb": "lab", "content": '{"what": "new"}\n'},
                     {"path": _IDEA, "verb": "idea", "content": None}])
        assert got.get("accepted") is False, f"a record's removal is refused: {got}"
        assert "record" in (got.get("reason") or ""), f"the refusal names the record: {got}"
        assert (w.commons / _IDEA).exists(), "the record stands"
        assert (w.commons / _KEPT).read_text(encoding="utf-8") == '{"what": "old"}\n', \
            "the ask's other write did not land either"
        assert w.head() == before, "no commit"
        assert _git(w.commons, "status", "--porcelain").strip() == "", "nothing written"
    finally:
        w.close()


def test_a_removal_of_nothing_or_outside_is_refused_whole():
    w = _World()
    try:
        before = w.head()
        for bad, said in ((f"{_LAB}/never-was.json", "not a file"), ("../outside.json", "outside")):
            got = w.ask([{"path": _KEPT, "verb": "lab", "content": '{"what": "new"}\n'},
                         {"path": bad, "verb": "lab", "content": None}])
            assert got.get("accepted") is False, f"removing {bad!r} is refused: {got}"
            assert said in (got.get("reason") or ""), \
                f"the refusal of {bad!r} names why ({said!r}), not a blanket refusal: {got}"
            assert (w.commons / _KEPT).read_text(encoding="utf-8") == '{"what": "old"}\n', \
                f"nothing written when {bad!r} is refused"
        assert w.head() == before, "no commit"
        assert _git(w.commons, "status", "--porcelain").strip() == "", "nothing written"
    finally:
        w.close()


class _Bus:
    """Records the ask the client sends and answers it accepted."""

    def __init__(self) -> None:
        self.asked: list[dict] = []

    def request(self, **kw):
        self.asked.append(kw)
        return {"body": {"accepted": True, "sha": "0" * 40}}


def test_the_client_carries_a_removal():
    from cairn.devices.codemother.tools.commons_client import client
    w = _World()
    try:
        bus = _Bus()
        sha = client.write_all([(w.commons / _STALE, "lab", None)], "a lab recompile",
                               bus=bus, house=w.commons)
        assert sha == "0" * 40, sha
        writes = bus.asked[0]["body"]["writes"]
        assert writes == [{"path": _STALE, "verb": "lab", "content": None}], \
            f"under the house a removal rides the ask as content null: {writes}"
        assert (w.commons / _STALE).exists(), "the client writes nothing under the house itself"
        other = w.base / "elsewhere" / "stale.json"
        other.parent.mkdir()
        other.write_text("{}\n", encoding="utf-8")
        assert client.write_all([(other, "lab", None)], "a scratch removal", house=w.commons) is None
        assert not other.exists(), "anywhere else the removal goes through artifact.remove"
    finally:
        w.close()


def main() -> int:
    tests = [test_a_removal_and_a_write_land_as_one_commit, test_a_record_removal_is_refused_whole,
             test_a_removal_of_nothing_or_outside_is_refused_whole, test_the_client_carries_a_removal]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
        except Exception as exc:
            failed += 1
            print(f"  FAIL  {t.__name__}: {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED — {failed} failure(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
