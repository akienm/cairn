"""Proof for ticket 5ffe256efdfb — a delivered reply leaves no unread copy in cc's mailbox.

Measured 2026-12-16: ~/.cairn/devices/cc/0/mail held 17,519 msg-*.json; 14,297 were codemother
replies (reply_to set), which their asker had already taken off the bus by reply_to. Nothing read
them; the face printed their subjects as "?".

  1. CCShim.deliver of an envelope with reply_to set (and no is_bounce) writes no msg-*.json and
     ledgers one 'answered' line naming the envelope and its reply_to; an envelope with no reply_to
     still berths, and a bounce (reply_to set, body.is_bounce) still berths;
  2. CCShim.answered_mail over a scratch mailbox returns exactly the berthed replies (not the
     bounce, not the plain letter, not the unparseable file) and removes nothing.

Every tooth runs over a temporary directory: shim._MAIL_DIR and shim._LEDGER are pointed there; the
live ~/.cairn/devices/cc/0/mail is never read or written.

    bin/cairn test cairn/devices/cc/proofs/test_a_delivered_reply_leaves_no_unread_copy.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "5ffe256efdfb": {
        "1": "test_a_reply_is_ledgered_answered_and_not_berthed",
        "2": "test_answered_mail_names_the_berthed_replies_and_removes_none",
    },
}


@contextmanager
def _sandbox():
    """Point the shim at a temporary mail dir and ledger; restore after."""
    from cairn.devices.cc import shim
    saved = (shim._MAIL_DIR, shim._LEDGER)
    with tempfile.TemporaryDirectory(prefix="testing-5ffe256efdfb-") as tmp:
        root = Path(tmp)
        shim._MAIL_DIR = root / "mail"
        shim._LEDGER = root / "mail_ledger.jsonl"
        try:
            yield shim, root
        finally:
            shim._MAIL_DIR, shim._LEDGER = saved


def _lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def _berthed(root: Path) -> list[Path]:
    d = root / "mail"
    return sorted(d.glob("msg-*.json")) if d.is_dir() else []


def test_a_reply_is_ledgered_answered_and_not_berthed():
    with _sandbox() as (shim, root):
        reply = {"id": "env-reply", "from": "codemother", "reply_to": "env-ask",
                 "kind": "record", "body": {"ok": True}}
        shim.CCShim().deliver(reply)
        assert _berthed(root) == [], f"a reply berthed a copy: {[p.name for p in _berthed(root)]}"
        answered = [x for x in _lines(shim._LEDGER) if x.get("event") == "answered"]
        assert len(answered) == 1, f"one 'answered' ledger line expected: {_lines(shim._LEDGER)}"
        assert answered[0].get("reply_to") == "env-ask" and answered[0].get("envelope") == "env-reply", answered[0]

        shim.CCShim().deliver({"id": "env-letter", "from": "tester", "body": {"text": "hello"}})
        assert len(_berthed(root)) == 1, "a letter with no reply_to did not berth"

        shim.CCShim().deliver({"id": "env-bounce", "from": "bus", "reply_to": "env-ask",
                               "body": {"is_bounce": True}})
        assert len(_berthed(root)) == 2, "a bounce did not berth; a returned letter must reach its sender"


def test_answered_mail_names_the_berthed_replies_and_removes_none():
    from cairn.devices.cc.shim import CCShim
    with tempfile.TemporaryDirectory(prefix="testing-5ffe256efdfb-") as tmp:
        box = Path(tmp) / "mail"
        box.mkdir()
        recs = {
            "msg-01": {"envelope": {"id": "a", "reply_to": "q1", "body": {}}},
            "msg-02": {"envelope": {"id": "b", "body": {"text": "letter"}}},
            "msg-03": {"envelope": {"id": "c", "reply_to": "q2", "body": {"is_bounce": True}}},
            "msg-04": {"envelope": {"id": "d", "reply_to": "q3", "body": "plain"}},
        }
        for name, rec in recs.items():
            (box / f"{name}.json").write_text(json.dumps(rec) + "\n")
        (box / "msg-05.json").write_text("not json {\n")
        got = [p.name for p in CCShim.answered_mail(mail_dir=box)]
        assert got == ["msg-01.json", "msg-04.json"], f"answered_mail named {got}"
        assert len(list(box.glob("msg-*.json"))) == 5, "answered_mail removed a file"
        assert CCShim.answered_mail(mail_dir=box / "absent") == [], "a missing mailbox named something"


_TEETH = (test_a_reply_is_ledgered_answered_and_not_berthed,
          test_answered_mail_names_the_berthed_replies_and_removes_none)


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
