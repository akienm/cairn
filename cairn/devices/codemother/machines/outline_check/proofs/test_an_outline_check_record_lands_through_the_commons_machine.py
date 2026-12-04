"""Proof for ticket 86f6c0ca7e86: an outline check's record lands through codemother's commons
machine.

Outline 9.4.15 names codemother's commons machine the one writer of the house commons (Law 6).
The outline check wrote its record under ``<commons>/outline_checks/`` with the artifact door, a
local write that nobody committed once the tester stopped committing its casts (bf21d1522d1c).
It now writes through codemother's own commons client: under the house commons one ask carrying
the record's path with verb ``outline_check``, and HEAD at the reply holds it on main; under a
scratch root the client writes locally and asks nothing; a refused ask raises
``CommonsAskRefused`` out of ``check()``.

Every tooth runs over a scratch commons with a bare origin and a scratch cairn holding a small
outline; the real ``CommonsGate`` answers behind a stub bus (the world
cairn/tools/base/proofs/test_a_ticket_log_line_is_a_commit_by_the_commons_machine.py builds).
The reader is a stub returning a recorded read, never the live one. Every patch is restored in
``close``.

    bin/cairn test --exec 'python3 cairn/devices/codemother/machines/outline_check/proofs/test_an_outline_check_record_lands_through_the_commons_machine.py'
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

PROVES = {"86f6c0ca7e86": {
    "1": "test_a_house_check_is_one_ask_of_its_record_and_head_holds_it_on_main",
    "2": "test_a_scratch_check_writes_its_record_locally_and_sends_no_ask",
    "3": "test_a_refused_ask_raises_out_of_check_and_reports_no_record",
}}

_VERB = "machines/commons/queueme"
TID = "86f6000000a1"
STEM = f"{TID}-a-fixture-ticket-the-outline-check-reads"
OUTLINE = """\
1 THE HOUSE
  1.1 The house has one door.
2 THE WIDGET
  2.1 The widget keeps no state of its own.
"""
READ = {"touches": ["1.1"], "conflicts": []}


def _oc():
    """The machine under proof, bound at call time: a hollow build takes outline_check.py away."""
    from cairn.devices.codemother.machines.outline_check import outline_check
    return outline_check


def _reader(text, schema_doc):
    return json.loads(json.dumps(READ)), {"model": "stub", "cost_usd": 0.0, "duration_ms": 1}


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
    raise AssertionError(f"the outline check asked the commons machine: {kw.get('body')}")


class _World:
    """A scratch git commons with a bare origin holding one fixture ticket, and a scratch cairn
    holding the outline; the artifact door, the client's house and ``bus_client.reach`` pointed
    at them until ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-outline-record-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.cairn = self.base / "cairn"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _git(self.base, "init", "-q", "-b", "main", str(self.commons))
        for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                     ("commit.gpgsign", "false")):
            _git(self.commons, "config", k, v)
        for d in ("tickets", "questions", "outline_checks"):
            (self.commons / d).mkdir()
        (self.commons / "outline_checks" / ".keep").write_text("", encoding="utf-8")
        (self.commons / "tickets" / f"{STEM}.json").write_text(json.dumps(
            {"id": TID, "title": "a fixture ticket the outline check reads", "questions": [],
             "how": "the house keeps one door"}, indent=2) + "\n", encoding="utf-8")
        _git(self.commons, "add", "tickets", "outline_checks")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")
        req = self.cairn / "cairn/devices/cairn/requirements"
        req.mkdir(parents=True)
        (req / "00-outline.md").write_text(OUTLINE, encoding="utf-8")
        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": self.cairn})
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def house(self, refuse: str | None = None) -> None:
        """The scratch commons is the house; the real machine answers over it, or refuses."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            if refuse:
                return {"body": {"accepted": False, "reason": refuse}}
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            return {"body": gate.queueme(envelope)}

        self._client.HOUSE = self.commons
        self.bus = _Bus(answer)

    def check(self) -> dict:
        return _oc().check(TID, reader=_reader, root=self.commons)

    def records(self) -> list[Path]:
        return sorted((self.commons / "outline_checks").glob(f"{TID}-*.json"))

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_check_is_one_ask_of_its_record_and_head_holds_it_on_main():
    w = _World("house")
    try:
        w.house()
        before = w.head_count()
        out = w.check()
        rel = Path(out["path"]).resolve().relative_to(w.commons.resolve()).as_posix()
        assert rel.startswith("outline_checks/"), rel
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one record"
        writes = w.bus.requests[0]["body"]["writes"]
        assert [(x["path"], x["verb"]) for x in writes] == [(rel, "outline_check")], writes
        assert w.head_count() == before + 1, f"one record landed as {w.head_count() - before} commits"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        _git(w.commons, "fetch", "-q", "origin")
        assert head == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        assert rel in _git(w.commons, "show", "--name-only", "--format=", head).split()
        rec = json.loads(_git(w.commons, "show", f"{head}:{rel}"))
        assert rec["ticket"] == TID and rec["ran"] is True and rec["touches"], rec
        dirt = _git(w.commons, "status", "--porcelain", "--", "outline_checks").strip()
        assert dirt == "", f"the record left the house commons dirty: {dirt}"
    finally:
        w.close()


def test_a_scratch_check_writes_its_record_locally_and_sends_no_ask():
    w = _World("scratch")
    try:
        # the client's house stays the real one, so this scratch commons is not under it
        before = w.head_count()
        out = w.check()
        assert w.bus.requests == [], f"a scratch check asked: {w.bus.requests}"
        assert [Path(out["path"]).resolve()] == [p.resolve() for p in w.records()], (out, w.records())
        rec = json.loads(Path(out["path"]).read_text(encoding="utf-8"))
        assert rec["ticket"] == TID and rec["ran"] is True, rec
        journal = w.commons / ".artifact-journal.jsonl"
        lines = [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines()]
        assert any(x.get("verb") == "outline_check" for x in lines), lines
        assert w.head_count() == before, "a scratch check committed"
    finally:
        w.close()


def test_a_refused_ask_raises_out_of_check_and_reports_no_record():
    from cairn.devices.codemother.tools.commons_client.client import CommonsAskRefused
    w = _World("refused")
    try:
        w.house(refuse="fixture refusal")
        before = w.head_count()
        try:
            out = w.check()
        except CommonsAskRefused as exc:
            assert "fixture refusal" in str(exc), exc
        else:
            raise AssertionError(f"a refused ask returned a record: {out.get('path')}")
        assert len(w.bus.requests) == 1, w.bus.requests
        assert w.head_count() == before, "a refused ask committed"
        assert w.records() == [], f"a refused ask left a record on disk: {w.records()}"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["86f6c0ca7e86"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['86f6c0ca7e86']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
