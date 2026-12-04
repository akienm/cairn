"""Proof for ticket 51ce796a806b: codemother publishes the scratch-house answerer, so a proof in
another device lands a house write through her real commons machine without importing her machine.

Twelve proofs in eight components built this answerer themselves by importing
``cairn.devices.codemother.machines.commons.gate`` (measured 2026-12-04, dade8be3433f's gate-root
blast), and ``encapsulation_holds`` reds each importer at its next PROVED crossing (RULE 1).
``commons_client.house.answerer(commons)`` is that answerer, published beside the client; this
proof binds it at call time, so a hollow reading that takes ``house.py`` away reds every tooth.

The world: a scratch commons on ``main`` with a bare origin, and the artifact door pointed at it.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_a_scratch_house_is_answered_by_the_real_machine.py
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

PROVES = {"51ce796a806b": {
    "1": "test_a_house_write_through_the_answerer_is_one_ask_and_one_machine_commit_on_main",
    "2": "test_an_ask_of_any_other_door_is_refused_and_lands_nothing",
    "3": "test_the_machines_refusal_reaches_the_asker_and_lands_nothing",
}}

_TRAILER = "Commons-Writer: codemother"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _tool():
    # bound at call time, so a hollow reading that takes house.py away reds tooth by tooth
    from cairn.devices.codemother.tools.commons_client import client, house
    return client, house


class _World:
    def __init__(self) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-commons-house-answerer-proof-")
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

    def head(self) -> str:
        return _git(self.commons, "rev-parse", "HEAD").strip()

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_write_through_the_answerer_is_one_ask_and_one_machine_commit_on_main():
    client, house = _tool()
    w = _World()
    try:
        bus = house.answerer(w.commons)
        before = w.head()
        rel = "ideas/51ce00000001-an-idea.json"
        sha = client.write_all([(w.commons / rel, "cast", json.dumps({"id": "51ce00000001"}, indent=2) + "\n")],
                               "testing: the answerer lands a house write",
                               bus=bus, house=w.commons)
        assert len(bus.requests) == 1, f"{len(bus.requests)} asks for one write"
        assert sha == w.head() != before, f"the reply's sha {sha} is not the new HEAD {w.head()}"
        assert _git(w.commons, "rev-list", "--count", f"{before}..HEAD").strip() == "1"
        _git(w.commons, "fetch", "-q", "origin")
        assert sha == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        assert _TRAILER in _git(w.commons, "log", "-1", "--format=%B"), "not the machine's commit"
        assert rel in _git(w.commons, "show", "--name-only", "--format=", sha).split()
    finally:
        w.close()


def test_an_ask_of_any_other_door_is_refused_and_lands_nothing():
    client, house = _tool()
    w = _World()
    try:
        bus = house.answerer(w.commons)
        before = w.head()
        for to, verb in (("bus", house.VERB), (house.HOLDER, "machines/other/queueme")):
            try:
                bus.request(sender="proof", to=to, verb=verb, why="testing: a misaddressed ask",
                            body={"writes": [{"path": "ideas/x.json", "verb": "cast",
                                              "content": "{}\n"}], "why": "testing"})
            except house.MisaddressedAsk as exc:
                assert str(to) in str(exc) and verb in str(exc), exc
            else:
                raise AssertionError(f"an ask of {to} {verb} was answered")
        assert w.head() == before and not (w.commons / "ideas" / "x.json").exists()
    finally:
        w.close()


def test_the_machines_refusal_reaches_the_asker_and_lands_nothing():
    client, house = _tool()
    w = _World()
    try:
        bus = house.answerer(w.commons)
        before = w.head()
        writes = [(w.commons / "ideas/51ce00000002-a.json", "cast", "{}\n"),
                  (w.commons / "ideas/51ce00000002-b.json", "", "{}\n")]
        try:
            client.write_all(writes, "testing: one write carries no verb", bus=bus, house=w.commons)
        except client.CommonsAskRefused as exc:
            assert "refused" in str(exc), exc
        else:
            raise AssertionError("a write with no verb landed")
        assert len(bus.requests) == 1
        assert w.head() == before
        assert not (w.commons / "ideas/51ce00000002-a.json").exists(), "the first write landed"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["51ce796a806b"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['51ce796a806b']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
