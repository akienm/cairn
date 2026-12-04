"""Proof for ticket e1d118bf3aca: a chart stage's berth mirror lands through codemother's commons machine.

Outline 9.4.15 names codemother's commons machine the one writer of the house commons (Law 6).
``chain.carry_berth`` copied a claiming chart berth to ``<commons>/berths/chart/<name>`` straight
through the artifact door, so every chart stage left the house commons tree dirty with a file no
one committed. It now lands the same bytes through ``commons_client.write``: under the house
commons one ask and one commit on main; a berth outside the default store is never carried and
asks nothing; a refused ask raises from ``carry_berth`` and the stage's own berth stands.

The world is the one test_a_ticket_log_line_is_a_commit_by_the_commons_machine.py builds: a
scratch commons on ``main`` with a bare origin, the artifact door pointed at it, and the real
``CommonsGate`` over it behind a stub bus; here with a scratch default berth store that
``chain.BERTHS_ROOT`` is repointed to. Every patch is restored in ``finally``.

    bin/cairn test --exec 'python3 cairn/tools/chain/proofs/test_a_berth_mirror_is_a_commit_by_the_commons_machine.py'
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"e1d118bf3aca": {
    "1": "test_a_carried_berth_is_one_ask_and_the_reply_commit_carries_the_mirror",
    "2": "test_a_berth_outside_the_default_store_is_not_carried_and_asks_nothing",
    "3": "test_a_refused_ask_raises_from_carry_berth_and_the_stage_berth_stands",
}}

_VERB = "machines/commons/queueme"
_TICKET = "e1d100000001"
_NAME = "survey-20261130T000001-e1d100000001.json"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


class _Participant:
    def post(self, **kw):
        return {"id": "post"}


class _Bus:
    def __init__(self, answer) -> None:
        self.requests: list[dict] = []
        self._answer = answer

    def request(self, **kw):
        self.requests.append(kw)
        return self._answer(kw)


def _never(kw):
    raise AssertionError(f"carry_berth asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons with a bare origin and a scratch default berth store; the artifact
    door, ``chain.BERTHS_ROOT``, the client's house and ``bus_client.reach`` pointed at them
    until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-berth-mirror-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.mirror = self.commons / "berths" / "chart"
        self.store = self.base / "chart"
        self.packets = self.store / "0" / "packets"
        self.packets.mkdir(parents=True)
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        (self.commons / "README").write_text("scratch commons\n", encoding="utf-8")
        _git(self.commons, "add", "README")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.tools.chain import chain
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO})
        self._chain, self._client, self._bus_client = chain, client, bus_client
        self._root, self._house, self._reach = chain.BERTHS_ROOT, client.HOUSE, bus_client.reach
        chain.BERTHS_ROOT = os.path.realpath(str(self.store))
        client.HOUSE = self.commons
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def answer_with(self, answer) -> None:
        self.bus = _Bus(answer)

    def machine(self) -> None:
        """The real commons machine answers over the scratch commons."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            return {"body": gate.queueme(envelope)}

        self.answer_with(answer)

    def berth(self, where: Path, name: str = _NAME) -> Path:
        where.mkdir(parents=True, exist_ok=True)
        p = where / name
        p.write_text(json.dumps({"ticket": _TICKET, "fixture": "é berth"}, ensure_ascii=False,
                                indent=1) + "\n", encoding="utf-8")
        return p

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._chain.BERTHS_ROOT = self._root
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_carried_berth_is_one_ask_and_the_reply_commit_carries_the_mirror():
    from cairn.tools.chain import chain
    w = _World("house")
    try:
        w.machine()
        berth = w.berth(w.packets)
        before = w.head_count()
        dest = chain.carry_berth(berth)
        rel = f"berths/chart/{_NAME}"
        assert dest == str(w.mirror / _NAME), f"carry_berth returned {dest}"
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one berth"
        writes = w.bus.requests[0]["body"]["writes"]
        assert [(x["path"], x["verb"]) for x in writes] == [(rel, "chart")], writes
        assert writes[0]["content"] == berth.read_text(encoding="utf-8"), "the ask is not the berth"
        assert w.head_count() == before + 1, f"one berth landed as {w.head_count() - before} commits"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        _git(w.commons, "fetch", "-q", "origin")
        assert head == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        assert rel in _git(w.commons, "show", "--name-only", "--format=", head).split()
        assert _git(w.commons, "show", f"{head}:{rel}") == berth.read_text(encoding="utf-8")
        assert (w.mirror / _NAME).read_bytes() == berth.read_bytes(), "mirror is not byte-identical"
        dirt = _git(w.commons, "status", "--porcelain", "--", "berths").strip()
        assert dirt == "", f"the carried berth left the house tree dirty: {dirt}"
    finally:
        w.close()


def test_a_berth_outside_the_default_store_is_not_carried_and_asks_nothing():
    from cairn.tools.chain import chain
    w = _World("scratch")
    try:
        # the stub bus raises on any ask; the berth sits in a store that is not BERTHS_ROOT
        berth = w.berth(w.base / "elsewhere" / "chart" / "0" / "packets")
        got = chain.carry_berth(berth)
        assert got is None, f"a scratch-store berth was carried to {got}"
        assert w.bus.requests == [], f"a scratch-store berth asked: {w.bus.requests}"
        assert not (w.mirror / _NAME).exists(), "a scratch-store berth left a mirror"
        assert w.head_count() == 1, "a scratch-store berth committed"
    finally:
        w.close()


def test_a_refused_ask_raises_from_carry_berth_and_the_stage_berth_stands():
    from cairn.tools.chain import chain
    from cairn.devices.codemother.tools.commons_client.client import CommonsAskRefused
    w = _World("refused")
    try:
        w.answer_with(lambda kw: {"body": {"accepted": False, "reason": "the proof refuses"}})
        berth = w.berth(w.packets)
        want = berth.read_bytes()
        try:
            chain.carry_berth(berth)
        except CommonsAskRefused as exc:
            assert "the proof refuses" in str(exc), f"the refusal lost its reason: {exc}"
        else:
            raise AssertionError("a refused ask did not raise from carry_berth")
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks"
        assert berth.read_bytes() == want, "the stage's own berth did not stand"
        assert not (w.mirror / _NAME).exists(), "a refused ask still left a mirror"
        assert w.head_count() == 1, "a refused ask committed"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["e1d118bf3aca"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['e1d118bf3aca']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
