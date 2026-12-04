"""Proof for ticket 70676c742da0: a commons write under the house commons is an ask of codemother's
commons machine, never a hand write.

Outline 9.4.15 (Akien 2026-11-28): "we just give codemother a handler path to a machine that takes
care of cairn commons." Her commons machine (ticket 1637f5de4e87) is the one writer of the house
commons. This tool, ``cairn.devices.codemother.tools.commons_client.client``, is how a builder's
code reaches it: ``write(path, verb, content, why)`` asks
``devices/codemother/0/machines/commons/queueme`` when ``path`` lies under the house commons, and
writes through the artifact door anywhere else, so a scratch proof stays git-free.

The world. A scratch commons is a git repo on ``main`` with a bare origin, and the artifact door is
pointed at it (``set_diagnostic_roots``), as the machine's own proof builds it. The machine is the
real ``CommonsGate`` over that scratch root, built undeferred so it answers in the call. The bus is
a stub that records each request and hands its body to the gate as an envelope, the way codemother's
bus face would. The client is told the scratch commons is the house with ``house=``; tooth 2 leaves
``house`` unset, so the house is the live sibling CairnCommons and the scratch commons is "a scratch
root the caller set", which must be written directly. Nothing here touches the live commons.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_a_commons_write_is_an_ask_of_the_machine.py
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

PROVES = {"70676c742da0": {
    "1": "test_a_house_write_is_one_queueme_ask_and_returns_the_machines_sha",
    "2": "test_a_write_under_any_other_root_lands_through_the_door_and_asks_nothing",
    "3": "test_a_refusal_a_bounce_or_a_timeout_raises_and_leaves_the_tree_unchanged",
}}

_JOURNAL = ".artifact-journal.jsonl"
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
    """The gate's voice: records the posts it would make (an undeferred gate makes none)."""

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
    """A scratch commons on main with a bare origin, the artifact door pointed at it."""

    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-client-proof-")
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
        """A bus whose codemother is the real commons machine over this scratch commons."""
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


def _content(doc: dict) -> str:
    return json.dumps(doc, indent=2) + "\n"


def test_a_house_write_is_one_queueme_ask_and_returns_the_machines_sha():
    client = _client()
    w = _World()
    try:
        rel = "ideas/2026-11-30-asked.json"
        content = _content({"id": "asked", "text": "a"})
        # (a) the caller writes nothing: a bus that only records, answering a sha of its own
        quiet = _Bus(lambda kw: {"body": {"accepted": True, "sha": "f" * 40, "paths": [rel]}})
        sha = client.write(w.commons / rel, "idea", content, "a builder records an idea",
                           bus=quiet, house=w.commons)
        assert sha == "f" * 40, f"the sha is the machine's reply's, got {sha!r}"
        assert len(quiet.requests) == 1, quiet.requests
        sent = quiet.requests[0]
        assert sent["to"] == "codemother" and sent["verb"] == _VERB, sent
        assert sent["body"]["writes"] == [{"path": rel, "verb": "idea", "content": content}], sent
        assert sent["body"]["why"] == "a builder records an idea", sent
        assert not (w.commons / rel).exists(), "the caller wrote the house tree itself"
        assert _git(w.commons, "status", "--porcelain").strip() == "", "the caller dirtied the tree"
        # (b) the real machine lands it, and the sha returned is the one on origin/main
        bus = w.machine_bus()
        sha = client.write(w.commons / rel, "idea", content, "a builder records an idea",
                           bus=bus, house=w.commons)
        assert len(bus.requests) == 1, bus.requests
        assert sha == w.origin_head(), (sha, w.origin_head())
        assert (w.commons / rel).read_text(encoding="utf-8") == content
        body = _git(w.commons, "show", "-s", "--format=%B", sha)
        assert "Commons-Writer: codemother" in body, body
    finally:
        w.close()


def test_a_write_under_any_other_root_lands_through_the_door_and_asks_nothing():
    client = _client()
    w = _World()
    try:
        bus = _Bus(lambda kw: (_ for _ in ()).throw(AssertionError(f"asked: {kw}")))
        # the scratch commons the caller set; the house is the live sibling (house left unset)
        rel = "ideas/2026-11-30-scratch.json"
        content = _content({"id": "scratch"})
        before = w.head_count()
        got = client.write(w.commons / rel, "idea", content, "a proof writes its scratch", bus=bus)
        assert got is None, f"a direct write has no commit to name, got {got!r}"
        assert bus.requests == [], bus.requests
        assert (w.commons / rel).read_text(encoding="utf-8") == content
        lines = (w.commons / _JOURNAL).read_text(encoding="utf-8").splitlines()
        assert any(rel in line for line in lines), "the write did not ride the artifact door"
        assert w.head_count() == before, "a direct write committed"
        # and a root no commons claims at all
        plain = w.base / "elsewhere" / "note.txt"
        assert client.write(plain, "idea", "text\n", "a scratch file", bus=bus) is None
        assert plain.read_text(encoding="utf-8") == "text\n" and bus.requests == []
    finally:
        w.close()


def test_a_refusal_a_bounce_or_a_timeout_raises_and_leaves_the_tree_unchanged():
    client = _client()
    w = _World()
    try:
        rel = "ideas/2026-11-30-refused.json"
        content = _content({"id": "refused"})

        def unchanged(why: str) -> None:
            assert not (w.commons / rel).exists(), f"{why}: the file was written"
            assert w.head_count() == "1", f"{why}: something committed"

        # (a) the machine's refusal: a commons off main
        _git(w.commons, "checkout", "-q", "-b", "a-builders-branch")
        try:
            client.write(w.commons / rel, "idea", content, "off main", bus=w.machine_bus(),
                         house=w.commons)
            raise AssertionError("a refused ask returned")
        except client.CommonsAskRefused as exc:
            assert "main" in str(exc), str(exc)
        unchanged("refusal")
        _git(w.commons, "checkout", "-q", "main")
        # (b) a bounce: no handler took it
        bounce = _Bus(lambda kw: {"body": {"accepted": False, "is_bounce": True,
                                           "reason": "no handler for machines/commons/queueme"}})
        try:
            client.write(w.commons / rel, "idea", content, "bounced", bus=bounce, house=w.commons)
            raise AssertionError("a bounced ask returned")
        except client.CommonsAskRefused as exc:
            assert "no handler" in str(exc), str(exc)
        unchanged("bounce")

        # (c) a timeout: the bus's own wait ran out
        def late(kw):
            raise TimeoutError("no reply to envelope " + "0" * 32 + " within 120 s")

        try:
            client.write(w.commons / rel, "idea", content, "late", bus=_Bus(late), house=w.commons)
            raise AssertionError("a timed-out ask returned")
        except client.CommonsAskRefused as exc:
            assert "no reply" in str(exc), str(exc)
        unchanged("timeout")
        assert _git(w.commons, "status", "--porcelain").strip() == "", "the tree is dirty"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["70676c742da0"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['70676c742da0']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
