"""Proof for ticket d0008ea14504: saveslate lands its slate through codemother's commons machine.

Outline 9.4.15 names codemother's commons machine the one writer of the house commons (Law 6).
The saveslate door's ``_auto_commit_push`` ran ``git add -A``, commit and push over both repos at
every live boundary, so a slate swept every other writer's in-flight dirt into a "saveslate
boundary" commit. It now writes the slate through ``commons_client.write``: under the house
commons one ask carrying the slate's path alone, and the machine's commit holds that path alone (beside
the artifact door's journal line for it);
a dirty file beside it stays out of the commit and stays dirty; under a scratch slates dir the
client writes locally and asks nothing.

Teeth 1 and 2 fire the door's LIVE boundary (``slates_dir=None``), with the door's ``_REPO``,
``_COMMONS`` and ``_SLATES`` pointed at a scratch cairn repo and a scratch commons, each with a
bare origin; the real ``CommonsGate`` answers behind a stub bus. The world is the one
test_a_ticket_log_line_is_a_commit_by_the_commons_machine.py builds. Every patch is restored
in ``close``.

    bin/cairn test --exec 'python3 skills/saveslate/proofs/test_a_slate_is_a_commit_by_the_commons_machine.py'
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
if str(_REPO / "skills" / "saveslate") not in sys.path:
    sys.path.insert(0, str(_REPO / "skills" / "saveslate"))

PROVES = {"d0008ea14504": {
    "1": "test_a_house_slate_is_one_ask_of_its_own_path_and_the_commit_holds_it_alone",
    "2": "test_an_unrelated_dirty_file_stays_out_of_the_commit_and_stays_dirty",
    "3": "test_a_scratch_slate_writes_locally_and_sends_no_ask",
}}

_VERB = "machines/commons/queueme"
# The artifact door journals every record it writes, so the machine's commit carries the
# journal's line for the slate beside the slate: that line is the write's own record, not
# another writer's dirt (outline 9.4.15.1: the machine writes through the record's door).
_JOURNAL = ".artifact-journal.jsonl"


def _theirs(names: list[str], rel: str) -> list[str]:
    """What the commit holds beyond the slate and the door's journal line for it."""
    return [n for n in names if n not in (rel, _JOURNAL)]
HEADS = {"cairn": "aaa111", "CairnCommons": "bbb222"}


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _good(slate_id: str) -> dict:
    return {"slate_id": slate_id, "at_sea": "fixture voyage é", "next_direction": "fixture next",
            "open_threads": ["one thread"],
            "instruments_read": {"git_heads": dict(HEADS)},
            "bullets": [{"text": "fixture close", "stratum": "code"}],
            "exit": "routed_forward"}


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
    raise AssertionError(f"the door asked the commons machine: {kw.get('body')}")


def _repo(base: Path, name: str) -> Path:
    origin = base / f"{name}.git"
    repo = base / name
    _git(base, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(base, "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                 ("commit.gpgsign", "false")):
        _git(repo, "config", k, v)
    (repo / "README").write_text(f"scratch {name}\n", encoding="utf-8")
    _git(repo, "add", "README")
    _git(repo, "commit", "-q", "-m", "seed")
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "-u", "origin", "main")
    return repo


class _World:
    """A scratch cairn repo and a scratch commons, each with a bare origin; the door's live roots,
    the artifact door, the client's house and ``bus_client.reach`` pointed at them until
    ``close``."""

    def __init__(self, label: str) -> None:
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir(f"cairn-slate-commons-proof-{label}-")
        self.cairn = _repo(self.base, "cairn")
        self.commons = _repo(self.base, "CairnCommons")
        self.slates = self.commons / "slates"
        self.slates.mkdir()
        self.sessions = self.base / "sessions"
        self.sessions.mkdir()
        import door
        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": self.cairn})
        self._door, self._client, self._bus_client = door, client, bus_client
        self._roots = (door._REPO, door._COMMONS, door._SLATES)
        self._house, self._reach = client.HOUSE, bus_client.reach
        door._REPO, door._COMMONS, door._SLATES = self.cairn, self.commons, self.slates
        client.HOUSE = self.commons
        self.bus = _Bus(_never)
        bus_client.reach = lambda holder: self.bus

    def machine(self) -> None:
        """The real commons machine answers over the scratch commons."""
        from cairn.devices.codemother.machines.commons.gate import CommonsGate
        gate = CommonsGate(participant=_Participant(), roots={"commons": str(self.commons)})

        def answer(kw):
            assert kw.get("to") == "codemother" and kw.get("verb") == _VERB, kw
            envelope = {"id": f"ask-{len(self.bus.requests)}", "sender": kw.get("sender"),
                        "verb": kw["verb"], "body": kw.get("body")}
            return {"body": gate.queueme(envelope)}

        self.bus = _Bus(answer)

    def fire(self, slate_id: str, *, slates_dir=None) -> dict:
        return self._door.fire(_good(slate_id), session="sid-proof", heads=HEADS,
                               slates_dir=slates_dir, berths=self.base / "berths",
                               trace_root=self.base / "traces", sessions_dir=self.sessions)

    def head_count(self, repo: Path) -> int:
        return int(_git(repo, "rev-list", "--count", "HEAD").strip())

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._door._REPO, self._door._COMMONS, self._door._SLATES = self._roots
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_slate_is_one_ask_of_its_own_path_and_the_commit_holds_it_alone():
    w = _World("house")
    try:
        w.machine()
        before = w.head_count(w.commons)
        r = w.fire("2026-11-30-fixture-house")
        rel = "slates/2026-11-30-fixture-house.json"
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one slate"
        writes = w.bus.requests[0]["body"]["writes"]
        assert [(x["path"], x["verb"]) for x in writes] == [(rel, "slate")], writes
        assert w.head_count(w.commons) == before + 1, \
            f"one slate landed as {w.head_count(w.commons) - before} commits"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        assert r.get("commit") == head, f"the result's commit {r.get('commit')} is not {head}"
        _git(w.commons, "fetch", "-q", "origin")
        assert head == _git(w.commons, "rev-parse", "origin/main").strip(), "the commit is not on main"
        names = _git(w.commons, "show", "--name-only", "--format=", head).split()
        assert rel in names and _theirs(names, rel) == [], f"the slate's commit holds {names}"
        rec = json.loads(_git(w.commons, "show", f"{head}:{rel}"))
        assert rec["id"] == "2026-11-30-fixture-house" and rec["at_sea"] == "fixture voyage é", rec
        assert w.head_count(w.cairn) == 1, "the slate committed the cairn repo"
        dirt = _git(w.commons, "status", "--porcelain").strip()
        assert dirt == "", f"the slate left the house commons dirty: {dirt}"
    finally:
        w.close()


def test_an_unrelated_dirty_file_stays_out_of_the_commit_and_stays_dirty():
    w = _World("dirty")
    try:
        w.machine()
        (w.commons / "README").write_text("another writer's edit in flight\n", encoding="utf-8")
        (w.commons / "theirs.json").write_text("{\"in\": \"flight\"}\n", encoding="utf-8")
        (w.cairn / "README").write_text("a builder's edit in flight\n", encoding="utf-8")
        w.fire("2026-11-30-fixture-dirty")
        rel = "slates/2026-11-30-fixture-dirty.json"
        assert len(w.bus.requests) == 1, f"{len(w.bus.requests)} asks for one slate"
        head = _git(w.commons, "rev-parse", "HEAD").strip()
        names = _git(w.commons, "show", "--name-only", "--format=", head).split()
        assert rel in names and _theirs(names, rel) == [], f"the slate's commit swept in {names}"
        for log in (_git(w.commons, "log", "--format=%s"), _git(w.cairn, "log", "--format=%s")):
            assert "saveslate boundary" not in log, f"an auto-commit landed: {log}"
        status = _git(w.commons, "status", "--porcelain")
        assert " M README" in status and "?? theirs.json" in status, \
            f"another writer's dirt did not stay dirty: {status!r}"
        assert " M README" in _git(w.cairn, "status", "--porcelain"), "the cairn dirt was committed"
        assert w.head_count(w.cairn) == 1, "the slate committed the cairn repo"
    finally:
        w.close()


def test_a_scratch_slate_writes_locally_and_sends_no_ask():
    w = _World("scratch")
    try:
        # the stub bus raises on any ask; the slates dir is outside the house commons
        elsewhere = w.base / "elsewhere" / "slates"
        elsewhere.mkdir(parents=True)
        r = w.fire("2026-11-30-fixture-scratch", slates_dir=elsewhere)
        assert w.bus.requests == [], f"a scratch slate asked: {w.bus.requests}"
        assert "commit" not in r, f"a scratch slate reported a commit: {r.get('commit')}"
        rec = json.loads(Path(r["slate"]).read_text(encoding="utf-8"))
        assert Path(r["slate"]).parent == elsewhere and rec["id"] == "2026-11-30-fixture-scratch", r
        assert w.head_count(w.commons) == 1, "a scratch slate committed the commons"
    finally:
        w.close()


def main() -> int:
    failed = 0
    for name in PROVES["d0008ea14504"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['d0008ea14504']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
