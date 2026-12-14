"""Proof for ticket de3881d49dee: an unmeasured hollow the weekly run meets is ticketed, once.

Trouble weekly-run-unmeasured-hollows-are-reported-never-ticketed; outline 9.4.2.3.7.5 (reds
don't get lost: each run writes a ticket for what it finds, unless one is already open for it).
The weekly run (tiers.weekly_run, ticket 346c75c2f8b7) names a hollow it could not read as
``unmeasured`` and, before this ticket, filed it nowhere. Now each one is a ticketer item of kind
``unmeasured``, keyed ``unmeasured:<ticket>`` on the hollow's first proof; it is never a red key, and
the ticketer dedups it against open tickets on that proof like every other item.

Fixture: a scratch git repo with cairn/a (its seal carries a hollow of ticket aaaaaaaaaaaa) and
cairn/c (no hollow). The tester, hollower and ticketer of tooth 1 are stand-ins; tooth 2 drives
red_tickets.ticket_what_is_new with its cast, its outline check and its open-ticket reading
replaced, so nothing lands anywhere.

    bin/cairn test cairn/devices/tester/proofs/test_an_unmeasured_hollow_is_ticketed_once.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROOF_TIMEOUT_S = 600

PROVES = {"de3881d49dee": {
    "1": "test_the_weekly_run_hands_an_unmeasured_hollow_to_the_ticketer",
    "2": "test_the_ticketer_casts_an_unmeasured_hollow_once_unless_one_is_open"}}

A_PROOF = "cairn/a/proofs/test_a.py"
C_PROOF = "cairn/c/proofs/test_c.py"
HOLLOWED = "aaaaaaaaaaaa"


def _git(repo: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=env).stdout


def _record(proof: Path, verdict: str = "green", hollow: dict | None = None) -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    evidence = {"source_fingerprint": source_fingerprint(str(proof)),
                "returncode": 0 if verdict == "green" else 1}
    if hollow:
        evidence["hollow"] = hollow
    return {"claim": f"{proof.name} passes", "caller": "unmeasured-hollow fixture",
            "date": datetime.now().isoformat(timespec="microseconds"),
            "method": "fixture", "verdict": verdict, "evidence": evidence,
            "falsifier": "fixture", "horizon": "fixture"}


def _component(root: Path, name: str, hollow: dict | None = None) -> None:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / f"{name}.py").write_text(f"# built {name}\n", encoding="utf-8")
    proof = c / "proofs" / f"test_{name}.py"
    proof.write_text(f"# proof {name}\n", encoding="utf-8")
    if hollow:
        (c / "validations").mkdir()
        (c / "validations" / f"test_{name}.json").write_text(
            json.dumps([_record(proof, hollow=hollow)]), encoding="utf-8")


def _world(tag: str) -> Path:
    root = Path(scratch_dir(f"testing-umh-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "unmeasured-hollow proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    _component(root, "a", {HOLLOWED: {"cairn/a/a.py": ["test_a_tooth"]}})
    _component(root, "c")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


class _Tester:
    def __init__(self, repo: Path):
        self.repo = repo

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        return _record(Path(proof_path))


class _Hollower:
    def __init__(self, mode: str):
        self.mode = mode

    def __call__(self, tid, proofs):
        if self.mode == "raises":
            raise RuntimeError(f"fixture: {tid} cannot be measured")
        if self.mode == "unran":
            return {"ticket": tid, "verdict": "red", "hollow": [], "reasons": ["fixture: unran"]}
        return {"ticket": tid, "verdict": "green", "hollow": []}


class _Raiser:
    def raise_trouble(self, identity, *, why, detail=None):
        pass

    def clear_trouble(self, identity, *, by, what_changed):
        pass


class _Ticketer:
    def __init__(self):
        self.calls = []

    def __call__(self, results, **kw):
        self.calls.append((list(results), kw))
        return []


def _weekly(repo: Path, hollower, ticketer) -> dict:
    from cairn.devices.tester.tiers import weekly_run
    return weekly_run(root=repo / "cairn", tester=_Tester(repo), raiser=_Raiser(),
                      ticketer=ticketer, hollower=hollower,
                      home=Path(scratch_dir("testing-umh-home-")))


def test_the_weekly_run_hands_an_unmeasured_hollow_to_the_ticketer():
    from cairn.devices.tester.red_tickets import red_keys
    for mode, said in (("raises", "cannot be measured"), ("unran", "unran")):
        repo = _world(mode)
        ticketer = _Ticketer()
        reply = _weekly(repo, _Hollower(mode), ticketer)
        a = [h for h in reply["hollows"] if h["ticket"] == HOLLOWED]
        assert a and a[0]["verdict"] == "unmeasured", f"{mode}: not unmeasured: {reply['hollows']}"
        assert len(ticketer.calls) == 1, f"{mode}: the ticketer was not asked once: {ticketer.calls}"
        results, kw = ticketer.calls[0]
        items = kw.get("unmeasured")
        assert items and len(items) == 1, f"{mode}: the unmeasured hollow never reached the ticketer: {kw}"
        item = items[0]
        assert item["kind"] == "unmeasured" and item["path"] == A_PROOF, f"{mode}: wrong item: {item}"
        assert item["keys"] == [f"unmeasured:{HOLLOWED}"], f"{mode}: wrong key: {item['keys']}"
        assert item["ticket"] == HOLLOWED and said in (item.get("why") or ""), (
            f"{mode}: the item does not name its ticket and its why: {item}")
        assert A_PROOF not in {e["path"] for e in red_keys(results, repo.resolve())}, (
            f"{mode}: an unmeasured hollow was handed in as a red")
    # a hollow that reads green hands the ticketer no unmeasured item
    repo = _world("green")
    ticketer = _Ticketer()
    _weekly(repo, _Hollower("green"), ticketer)
    assert not ticketer.calls[0][1].get("unmeasured"), (
        f"a measured hollow was handed in as unmeasured: {ticketer.calls[0][1]}")


def _item(path: str = A_PROOF, ticket: str = HOLLOWED) -> dict:
    return {"kind": "unmeasured", "path": path, "keys": [f"unmeasured:{ticket}"], "ticket": ticket,
            "proofs": [path], "why": "RuntimeError: fixture: cannot be measured"}


def test_the_ticketer_casts_an_unmeasured_hollow_once_unless_one_is_open(monkeypatch):
    from cairn.devices.tester import red_tickets
    repo = _world("ticketer")
    cast = []
    monkeypatch.setattr(red_tickets, "_cast",
                        lambda item, repo, run_record, tickets_dir: (cast.append(item) or
                                                                     (repo / "plan.json", repo)))
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: None)
    monkeypatch.setattr(red_tickets, "_commons_top", lambda tickets_dir, repo: repo)
    open_fixes: set = set()
    monkeypatch.setattr(red_tickets, "carried", lambda repo, tickets_dir=None: (set(open_fixes), set()))
    tickets_dir = repo / "tickets"
    tickets_dir.mkdir()

    # two hollows on one proof in one run: one cast, and it is the unmeasured kind
    red_tickets.ticket_what_is_new([], repo_root=repo, tickets_dir=tickets_dir,
                                   unmeasured=[_item(), _item(ticket="bbbbbbbbbbbb")])
    assert [i["kind"] for i in cast] == ["unmeasured"] and cast[0]["path"] == A_PROOF, (
        f"an unmeasured hollow was not cast exactly once: {cast}")
    # its words name the ticket, the proof and the why
    title, saw, _falsifier, _aim = red_tickets._wording(cast[0])
    assert HOLLOWED in title and A_PROOF in title, f"the title does not name the hollow: {title}"
    assert "could not measure" in saw and "cannot be measured" in saw, f"the saw does not say why: {saw}"
    # a ticket already open on that proof: nothing new
    cast.clear()
    open_fixes.add(A_PROOF)
    red_tickets.ticket_what_is_new([], repo_root=repo, tickets_dir=tickets_dir, unmeasured=[_item()])
    assert cast == [], f"an unmeasured hollow with an open ticket was cast again: {cast}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
