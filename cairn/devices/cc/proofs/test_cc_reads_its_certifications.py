"""Proof for ticket 0319b5806020 — cc reads its certifications one at a time and keeps what it read.

Measured 2026-12-16 on akiendelllinux: ~/.cairn/devices/cc/0/mail held 3,234 msg-*.json, 3,232 of
them 'certified' envelopes (ticket 32f500e517d7), against 5 'consumed' lines in the mail ledger. The
only way out was consume_mail (delete everything) or trash, and the face printed '?' for each line.

  1. CCShim.read_mail over a scratch mailbox of 6 messages (one not JSON) with limit=2 returns the
     first two in name order, moves exactly those two files byte for byte into the read berth, leaves
     4 unread and ledgers one 'consumed' line per read with its id and how='read'; with no limit it
     reads the rest except the unparseable one, which stays and is not ledgered;
  2. CCShim.mail_line renders a certification as 'certified <ticket> <component> <from> -> <to>', a
     record with a subject as that subject, and any other record as its id;
  3. cairn/devices/cc/0/bin/cc with HOME at a scratch home holding 3 certifications: no arguments
     prints 'pending mail: 3' and three certification lines; 'read 2' prints two certification lines
     and 'read: 2 · unread: 1' and the two files stand in the read berth; 'read all' reads the last.

Every tooth runs over a scratch mailbox from the scratch door; the live mailbox and ledger are never
touched (tooth 1 names its own ledger, tooth 3 points HOME at a scratch home).

    bin/cairn test cairn/devices/cc/proofs/test_cc_reads_its_certifications.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "0319b5806020": {
        "1": "test_read_mail_moves_what_it_read_and_ledgers_each",
        "2": "test_mail_line_names_a_certification",
        "3": "test_the_cc_read_verb_reads_and_the_face_shows_certifications",
    },
}

_FACE = _REPO / "cairn" / "devices" / "cc" / "0" / "bin" / "cc"


def _cert(i: int) -> dict:
    return {"id": f"msg-{i:02d}", "received": "2026-12-16T00:00:00+00:00",
            "envelope": {"id": f"e{i:02d}", "sender": "cairn", "addressee": "cc", "channel": "personal",
                         "kind": "record", "verb": "certified", "why": f"certified on t{i:02d}",
                         "body": {"ticket": f"t{i:02d}", "component": "cairn/tools/base",
                                  "from": "BUILDME", "to": "PROVEME", "direction": "forward",
                                  "probe": "cc", "message": f"certified on t{i:02d}"}}}


def _line(i: int) -> str:
    return f"certified t{i:02d} cairn/tools/base BUILDME -> PROVEME"


def _mailbox(root: Path, n: int, *, bad: int | None = None) -> Path:
    """``n`` certifications msg-00.. under ``root``; message ``bad``, if named, is not JSON."""
    root.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        text = "not json {" if i == bad else json.dumps(_cert(i))
        (root / f"msg-{i:02d}.json").write_text(text + "\n")
    return root


def _scratch(tag: str) -> Path:
    from cairn.tools.scratch import scratch
    return Path(scratch.scratch_dir(f"testing-0319b5806020-{tag}-"))


def _ledger_lines(p: Path) -> list[dict]:
    return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()] if p.exists() else []


def test_read_mail_moves_what_it_read_and_ledgers_each():
    from cairn.devices.cc.shim import CCShim
    base = _scratch("read")
    box, read, ledger = _mailbox(base / "mail", 6, bad=3), base / "mail_read", base / "mail_ledger.jsonl"
    before = {p.name: p.read_bytes() for p in box.glob("msg-*.json")}
    got = CCShim.read_mail(mail_dir=box, read_dir=read, limit=2, ledger=ledger)
    assert [m.get("id") for m in got] == ["msg-00", "msg-01"], f"read_mail(limit=2) read {got}"
    assert sorted(p.name for p in read.glob("*")) == ["msg-00.json", "msg-01.json"], (
        f"the read berth holds {sorted(p.name for p in read.glob('*'))}")
    for name in ("msg-00.json", "msg-01.json"):
        assert (read / name).read_bytes() == before[name], f"{name} was not moved byte for byte"
    assert CCShim.mail_count(mail_dir=box) == 4, f"{CCShim.mail_count(mail_dir=box)} left unread, not 4"
    lines = _ledger_lines(ledger)
    assert [(r.get("event"), r.get("id"), r.get("how")) for r in lines] == [
        ("consumed", "msg-00", "read"), ("consumed", "msg-01", "read")], f"the ledger says {lines}"
    rest = CCShim.read_mail(mail_dir=box, read_dir=read, ledger=ledger)
    assert [m.get("id") for m in rest] == ["msg-02", "msg-04", "msg-05"], f"read_mail() read {rest}"
    assert [p.name for p in box.glob("msg-*.json")] == ["msg-03.json"], "the unparseable message did not stay"
    assert "msg-03" not in {r.get("id") for r in _ledger_lines(ledger)}, "the unparseable message was ledgered"


def test_mail_line_names_a_certification():
    from cairn.devices.cc.shim import CCShim
    assert CCShim.mail_line(_cert(7)) == _line(7), CCShim.mail_line(_cert(7))
    assert CCShim.mail_line({"id": "m1", "subject": "hello"}) == "hello"
    assert CCShim.mail_line({"id": "m2", "envelope": {"verb": "ask", "body": {}}}) == "m2"


def _face(home: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["HOME"] = str(home)
    from cairn.tools.base.script_argv import bash_script_argv
    return subprocess.run(bash_script_argv(_FACE) + list(args), capture_output=True, text=True, env=env,
                          timeout=60)


def test_the_cc_read_verb_reads_and_the_face_shows_certifications():
    home = _scratch("face") / "home"
    inst = home / ".cairn" / "devices" / "cc" / "0"
    _mailbox(inst / "mail", 3)
    face = _face(home)
    assert face.returncode == 0, f"the face exited {face.returncode}: {face.stderr[-600:]}"
    lines = face.stdout.splitlines()
    assert "pending mail: 3" in lines, f"the face did not count 3: {face.stdout}"
    assert [ln[4:] for ln in lines if ln.startswith("  - ")] == [_line(i) for i in range(3)], (
        f"the face did not show the certifications: {face.stdout}")
    two = _face(home, "read", "2")
    assert two.returncode == 0, f"'read 2' exited {two.returncode}: {two.stderr[-600:]}"
    out = two.stdout.splitlines()
    assert [ln[4:] for ln in out if ln.startswith("  - ")] == [_line(0), _line(1)], f"'read 2' printed {out}"
    assert "read: 2 · unread: 1" in out, f"'read 2' did not report the counts: {out}"
    assert sorted(p.name for p in (inst / "mail_read").glob("*")) == ["msg-00.json", "msg-01.json"]
    last = _face(home, "read", "all")
    assert last.returncode == 0 and "read: 1 · unread: 0" in last.stdout.splitlines(), (
        f"'read all' did not read the last: {last.stdout} {last.stderr[-400:]}")


_TEETH = (test_read_mail_moves_what_it_read_and_ledgers_each,
          test_mail_line_names_a_certification,
          test_the_cc_read_verb_reads_and_the_face_shows_certifications)


if __name__ == "__main__":
    failed = 0
    for _fn in _TEETH:
        try:
            _fn()
            print(f"PASS {_fn.__name__}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
            failed += 1
            print(f"FAIL {_fn.__name__}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
