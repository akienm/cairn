"""A clearance refusal that sends a house boat to FIXME lands its ticket write through codemother's commons machine.

WHAT IS BEING PROVED (ticket 53aad709eac7). Measured 2026-12-08: ``_send_to_fixme`` (clearance.py)
commits the boat's crossing records (2955a4a316d3) and then writes the ticket's new cursor and
its ``fixme`` list with ``ticket_file.rewrite_ticket``: a local write through the artifact door,
committed by nobody, so a refusal of a house boat leaves the house commons dirty. Outline 9.4.15:
codemother's commons machine is the one writer of the house commons. a624b1c9c844 moved the two
base callers; this is the clearance one, the second of the three bypasses the orchestrator queued.

The world is a624b1c9c844's: a scratch git commons with a bare origin and the live ticket
charter, the artifact door, the ticket store, the client's house and ``bus_client.reach``
pointed at it, restored in ``finally``; codemother's published answerer runs her real commons
machine over it. The boat's component lives in a second scratch repo, and ``_crossing_roots`` is
pointed at the scratch commons the way 2955a4a316d3's proof points it.

    bin/cairn test cairn/devices/codemother/machines/clearance/proofs/test_a_clearance_refusal_lands_its_ticket_through_the_commons_machine.py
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

PROVES = {"53aad709eac7": {
    "1": "test_a_house_refusal_lands_its_ticket_as_a_commons_machine_commit",
    "2": "test_a_scratch_commons_refusal_writes_locally_and_asks_nothing",
}}

_TID = "c1ea7f1x7e00"
_SLUG = "a-fixture-refused-boat"
_TRAILER = "Commons-Writer: codemother"
_WF = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> [PROVEME] -> PROVED"
_LACKS = [{"kind": "coverage", "why": "clause 2 has no tooth"}]
_FIXME = [{"n": 1, "kind": "coverage", "missing": "clause 2 has no tooth"}]


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _init(repo: Path) -> None:
    _git(repo.parent, "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "scratch"), ("user.email", "scratch@example.invalid"),
                 ("commit.gpgsign", "false")):
        _git(repo, "config", k, v)


class _Bus:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def request(self, **kw):
        self.requests.append(kw)
        raise AssertionError(f"asked the commons machine: {kw.get('body')}")


class _World:
    def __init__(self, label: str) -> None:
        from cairn.tools.base.ticket_log import _LIVE_CHARTER
        from cairn.tools.base import ticket_file as tf
        from cairn.tools.scratch.scratch import scratch_dir
        import cairn.devices.codemother.machines.clearance.clearance as cl
        self.base = scratch_dir(f"cairn-clearance-commons-proof-{label}-")
        self.origin = self.base / "origin.git"
        self.commons = self.base / "CairnCommons"
        self.tickets = self.commons / "tickets"
        _git(self.base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        _init(self.commons)
        self.tickets.mkdir()
        charter = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
            Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
        (self.tickets / "_charter+why.json").write_bytes(charter.read_bytes())
        self.plan = self.tickets / f"{_TID}-{_SLUG}.json"
        self.plan.write_text(json.dumps({"id": _TID, "title": "a fixture refused boat",
                                         "decisions": []}, indent=2) + "\n", encoding="utf-8")
        tf.state_path(self.plan).write_text(
            json.dumps({"workflow_and_state": _WF, "node_class": "code-seam"}, indent=2) + "\n",
            encoding="utf-8")
        _git(self.commons, "add", "-A")
        _git(self.commons, "commit", "-q", "-m", "seed")
        _git(self.commons, "remote", "add", "origin", str(self.origin))
        _git(self.commons, "push", "-q", "-u", "origin", "main")

        self.repo = self.base / "repo"
        _init(self.repo)
        (self.repo / "comp").mkdir()
        (self.repo / "comp" / "history.json").write_text("[]\n", encoding="utf-8")
        (self.repo / "comp" / "state.json").write_text("{}\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "baseline")

        from cairn.tools.artifact import artifact
        from cairn.tools import bus_client
        from cairn.devices.codemother.tools.commons_client import client
        artifact.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": _REPO,
                                       "trail": self.base / "trail"})
        self._tf, self._was_tickets = tf, tf._TICKETS
        tf._TICKETS = self.tickets
        self._cl, self._was_roots = cl, cl._crossing_roots
        cl._crossing_roots = lambda: {"commons": str(self.commons)}
        self._client, self._bus_client = client, bus_client
        self._house, self._reach = client.HOUSE, bus_client.reach
        self.bus = _Bus()
        bus_client.reach = lambda holder: self.bus

    def house(self) -> None:
        from cairn.devices.codemother.tools.commons_client import house
        self._client.HOUSE = self.commons
        self.bus = house.answerer(self.commons)

    def refuse(self) -> str:
        return self._cl._send_to_fixme(_WF, _TID, _LACKS, actor="codemother",
                                       history_path=str(self.repo / "comp" / "history.json"),
                                       state_path=str(self.repo / "comp" / "state.json"))

    def head_count(self) -> int:
        return int(_git(self.commons, "rev-list", "--count", "HEAD").strip())

    def dirty_tickets(self) -> list[str]:
        return [ln[3:].strip() for ln in _git(self.commons, "status", "--porcelain").splitlines()
                if ln[3:].strip().startswith("tickets/")]

    def ticket(self) -> dict:
        return self._tf.read_ticket(self.plan)

    def close(self) -> None:
        from cairn.tools.artifact import artifact
        artifact.set_diagnostic_roots(None)
        self._tf._TICKETS = self._was_tickets
        self._cl._crossing_roots = self._was_roots
        self._client.HOUSE, self._bus_client.reach = self._house, self._reach
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_house_refusal_lands_its_ticket_as_a_commons_machine_commit():
    """Clause 1: a refusal of a house boat leaves no ticket file uncommitted; every new commons
    commit carries the machine's trailer and stands on origin main; the ticket carries the FIXME
    cursor and the fixme list."""
    w = _World("house")
    try:
        w.house()
        before = w.head_count()
        said = w.refuse()
        assert "sent back to FIXME" in said, said
        assert w.dirty_tickets() == [], f"uncommitted ticket files {w.dirty_tickets()}"
        assert w.head_count() > before, f"no commons commit: {said}"
        body = _git(w.commons, "log", f"-{w.head_count() - before}", "--format=%B")
        assert body.count(_TRAILER) == w.head_count() - before, \
            f"a commons commit is not the machine's: {body!r}"
        assert _git(w.commons, "rev-parse", "HEAD") == _git(w.origin, "rev-parse", "main"), \
            "the commit did not land on main"
        doc = w.ticket()
        assert "[FIXME" in doc["workflow_and_state"], doc["workflow_and_state"]
        assert doc.get("fixme") == _FIXME, doc.get("fixme")
    finally:
        w.close()
    print("ok test_a_house_refusal_lands_its_ticket_as_a_commons_machine_commit")


def test_a_scratch_commons_refusal_writes_locally_and_asks_nothing():
    """Clause 2: with the house left the real one, the scratch commons is written locally and the
    commons machine is never asked."""
    w = _World("scratch")
    try:
        said = w.refuse()
        assert "sent back to FIXME" in said, said
        doc = w.ticket()
        assert "[FIXME" in doc["workflow_and_state"] and doc.get("fixme") == _FIXME, doc
        assert w.bus.requests == [], f"a scratch refusal asked: {w.bus.requests}"
    finally:
        w.close()
    print("ok test_a_scratch_commons_refusal_writes_locally_and_asks_nothing")


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
