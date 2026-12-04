"""Proof for ticket 9e3cdcd69897: the commons client lands many writes as one ask and one commit, or
none of them.

Outline 9.4.15.1 (CC's decision, Q#177): one act is one request. A cast writes its plan, its state,
its log and the berths it carries into the house commons (cairn/tools/base/transitions.py
cast_ticket); as separate asks, a later refusal would leave a plan on main with no state.
``write_all(writes, why)`` sends every house write of one act in ONE queueme ask, and writes any
other root through the artifact door only after that ask is accepted.

The world is the one ``test_a_commons_write_is_an_ask_of_the_machine.py`` builds: a scratch commons on
``main`` with a bare origin, the artifact door pointed at it, and the real ``CommonsGate`` over it
behind a stub bus. The refusal is the machine's own: one write of four carries no verb, which the
gate's judge refuses by its index before it writes any; a client that asked once per write would
already have committed the first three.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_many_writes_are_one_ask_and_one_commit_or_none.py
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

PROVES = {"9e3cdcd69897": {
    "1": "test_several_house_writes_are_one_ask_and_one_commit_holding_every_file",
    "2": "test_a_refusal_of_any_one_write_writes_and_commits_nothing",
    "3": "test_writes_elsewhere_ride_the_door_and_only_after_the_ask_is_accepted",
}}

_VERB = "machines/commons/queueme"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _client():
    # bound at call time, so a hollow reading that takes the tool away reds tooth by tooth
    from cairn.devices.codemother.tools.commons_client import client
    return client


class _Participant:
    def __init__(self) -> None:
        self.posts: list[dict] = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"post-{len(self.posts)}"}


class _Bus:
    """Records every request; answers it with ``answer(request)``."""

    def __init__(self, answer) -> None:
        self.requests: list[dict] = []
        self._answer = answer

    def request(self, **kw):
        self.requests.append(kw)
        return self._answer(kw)


class _World:
    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-write-all-proof-")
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

    def machine_bus(self) -> _Bus:
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            return {"body": gate.queueme(envelope)}

        bus = _Bus(answer)
        return bus

    def head_count(self) -> str:
        return _git(self.commons, "rev-list", "--count", "HEAD").strip()

    def origin_head(self) -> str:
        _git(self.commons, "fetch", "-q", "origin")
        return _git(self.commons, "rev-parse", "origin/main").strip()

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def _cast_files(rel_dir: str = "ideas") -> list[tuple[str, str, str]]:
    """A cast's three files, relative: (path, verb, content). They berth under ideas/, a plain
    folder of the scratch commons, because tickets/ is a record set whose charter the scratch lacks."""
    plan = json.dumps({"id": "abcdefabcdef", "title": "a cast"}, indent=2) + "\n"
    state = json.dumps({"workflow_and_state": "code-seam@v2: THINKME -> [TICKETME:waiting]"}, indent=2) + "\n"
    log = json.dumps({"kind": "field", "field": "from_idea", "value": "none"}) + "\n"
    return [(f"{rel_dir}/abcdefabcdef-a-cast.json", "cast", plan),
            (f"{rel_dir}/abcdefabcdef-a-cast.state.json", "cast", state),
            (f"{rel_dir}/abcdefabcdef-a-cast.log.jsonl", "append", log)]


def test_several_house_writes_are_one_ask_and_one_commit_holding_every_file():
    client = _client()
    w = _World()
    try:
        files = _cast_files()
        writes = [(w.commons / rel, verb, content) for rel, verb, content in files]
        bus = w.machine_bus()
        before = int(w.head_count())
        sha = client.write_all(writes, "a cast lands whole", bus=bus, house=w.commons)
        assert len(bus.requests) == 1, f"{len(bus.requests)} asks for one act"
        sent = bus.requests[0]["body"]["writes"]
        assert sent == [{"path": rel, "verb": verb, "content": content}
                        for rel, verb, content in files], sent
        assert sha == w.origin_head(), (sha, w.origin_head())
        assert int(w.head_count()) == before + 1, "the act landed as more than one commit"
        in_commit = set(_git(w.commons, "show", "--name-only", "--format=", sha).split())
        for rel, _, content in files:
            assert rel in in_commit, f"{rel} is not in the one commit {sorted(in_commit)}"
            assert (w.commons / rel).read_text(encoding="utf-8") == content
        assert _git(w.commons, "status", "--porcelain").strip() == "", "the act left dirt"
    finally:
        w.close()


def test_a_refusal_of_any_one_write_writes_and_commits_nothing():
    client = _client()
    w = _World()
    try:
        files = _cast_files()
        writes = [(w.commons / rel, verb, content) for rel, verb, content in files]
        # the last write carries no verb, which the machine's judge refuses by its index
        writes.append((w.commons / "ideas" / "abcdefabcdef-a-cast.extra.json", "", "{}\n"))
        bus = w.machine_bus()
        try:
            client.write_all(writes, "one bad write", bus=bus, house=w.commons)
            raise AssertionError("a refused act returned")
        except client.CommonsAskRefused as exc:
            assert "write 3" in str(exc), str(exc)
        assert len(bus.requests) == 1, f"{len(bus.requests)} asks for one act"
        for rel, _, _ in files:
            assert not (w.commons / rel).exists(), f"{rel} was written by a refused act"
        assert not (w.commons / "ideas" / "abcdefabcdef-a-cast.extra.json").exists()
        assert w.head_count() == "1", "a refused act committed"
        assert _git(w.commons, "status", "--porcelain").strip() == "", "a refused act left dirt"
        # and a refusal from the machine itself, with every path inside the root: off main
        _git(w.commons, "checkout", "-q", "-b", "a-builders-branch")
        good = [(w.commons / rel, verb, content) for rel, verb, content in files]
        bus = w.machine_bus()
        try:
            client.write_all(good, "off main", bus=bus, house=w.commons)
            raise AssertionError("a refused act returned")
        except client.CommonsAskRefused as exc:
            assert "main" in str(exc), str(exc)
        assert len(bus.requests) == 1, bus.requests
        for rel, _, _ in files:
            assert not (w.commons / rel).exists(), f"{rel} was written by a refused act"
        assert w.head_count() == "1", "a refused act committed"
    finally:
        w.close()


def test_writes_elsewhere_ride_the_door_and_only_after_the_ask_is_accepted():
    client = _client()
    w = _World()
    try:
        scratch = w.base / "elsewhere"
        local = [(scratch / "berth-a.json", "cast", "{\"a\": 1}\n"),
                 (scratch / "berth-b.json", "cast", "{\"b\": 2}\n")]
        # (a) only other roots: through the door, no ask, None
        none = _Bus(lambda kw: (_ for _ in ()).throw(AssertionError(f"asked: {kw}")))
        assert client.write_all(local, "scratch only", bus=none, house=w.commons) is None
        assert none.requests == []
        for p, _, content in local:
            assert p.read_text(encoding="utf-8") == content
            p.unlink()
        # (b) mixed, and the ask bounces: the local writes are not made either
        files = _cast_files()
        house = [(w.commons / rel, verb, content) for rel, verb, content in files]
        bounce = _Bus(lambda kw: {"body": {"accepted": False, "is_bounce": True,
                                           "reason": "no handler for machines/commons/queueme"}})
        try:
            client.write_all(local + house, "mixed, bounced", bus=bounce, house=w.commons)
            raise AssertionError("a bounced act returned")
        except client.CommonsAskRefused as exc:
            assert "no handler" in str(exc), str(exc)
        assert len(bounce.requests) == 1
        for p, _, _ in local:
            assert not p.exists(), f"{p} was written though the ask bounced"
        # (c) mixed, accepted: one ask holding only the house writes, then the local writes
        bus = w.machine_bus()
        sha = client.write_all(local + house, "mixed, accepted", bus=bus, house=w.commons)
        assert len(bus.requests) == 1, bus.requests
        assert [x["path"] for x in bus.requests[0]["body"]["writes"]] == [r for r, _, _ in files]
        assert sha == w.origin_head()
        for p, _, content in local:
            assert p.read_text(encoding="utf-8") == content
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["9e3cdcd69897"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['9e3cdcd69897']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
