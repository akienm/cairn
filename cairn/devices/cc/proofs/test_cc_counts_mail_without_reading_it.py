"""Proof for ticket 136b7a517e17 — cairn cc counts its mail without reading it.

Measured 2026-12-16: `cairn/devices/cc/0/bin/cc` took 8.91 s to print 'pending mail: 17480' and five
lines, because pending_mail json-parses every message to count them and the face then shows five.

  1. CCShim.mail_count over a scratch mailbox of 40 msg-*.json returns 40 and opens none of them
     (Path.read_text is called 0 times); over a missing directory it returns 0;
  2. CCShim.pending_mail(dir, limit=5) returns the first five messages in sorted name order and opens
     exactly five files; with no limit it returns all 40, as today;
  3. cairn/devices/cc/0/bin/cc with no arguments, run with HOME at a scratch home whose cc mailbox
     holds 40 messages (the last 35 not JSON), prints 'pending mail: 40' and the five subjects of the
     first five, in order.

Every tooth runs over a scratch mailbox from the scratch door; the live ~/.cairn/devices/cc/0/mail is
never read (the face's tooth points HOME at the scratch home, and address.ROOTS reads Path.home()).

    bin/cairn test cairn/devices/cc/proofs/test_cc_counts_mail_without_reading_it.py
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {
    "136b7a517e17": {
        "1": "test_mail_count_opens_no_message",
        "2": "test_pending_mail_with_a_limit_opens_only_that_many",
        "3": "test_the_cc_face_counts_every_message_and_shows_five",
    },
}

_FACE = _REPO / "cairn" / "devices" / "cc" / "0" / "bin" / "cc"
_N = 40


def _mailbox(root: Path, *, good: int = _N) -> Path:
    """``_N`` msg-*.json under ``root``, the first ``good`` JSON with subject s00.., the rest not JSON."""
    root.mkdir(parents=True, exist_ok=True)
    for i in range(_N):
        text = json.dumps({"id": f"m{i:02d}", "subject": f"s{i:02d}"}) if i < good else "not json {"
        (root / f"msg-{i:02d}.json").write_text(text + "\n")
    return root


def _scratch(tag: str) -> Path:
    from cairn.tools.scratch import scratch
    return Path(scratch.scratch_dir(f"testing-136b7a517e17-{tag}-"))


@contextmanager
def _opens():
    """Count Path.read_text calls made inside the block."""
    real = pathlib.Path.read_text
    seen: list[str] = []

    def counting(self, *a, **kw):
        seen.append(str(self))
        return real(self, *a, **kw)

    pathlib.Path.read_text = counting
    try:
        yield seen
    finally:
        pathlib.Path.read_text = real


def test_mail_count_opens_no_message():
    from cairn.devices.cc.shim import CCShim
    box = _mailbox(_scratch("count") / "mail")
    with _opens() as seen:
        got = CCShim.mail_count(mail_dir=box)
    assert got == _N, f"mail_count over {_N} messages said {got}"
    opened = [s for s in seen if s.startswith(str(box))]
    assert opened == [], f"mail_count opened {len(opened)} messages: {opened[:3]}"
    assert CCShim.mail_count(mail_dir=box.parent / "no-such-mail") == 0, "a missing mailbox did not count 0"


def test_pending_mail_with_a_limit_opens_only_that_many():
    from cairn.devices.cc.shim import CCShim
    box = _mailbox(_scratch("limit") / "mail")
    with _opens() as seen:
        got = CCShim.pending_mail(mail_dir=box, limit=5)
    assert [m.get("subject") for m in got] == [f"s{i:02d}" for i in range(5)], (
        f"pending_mail(limit=5) did not return the first five in name order: {got}")
    opened = [s for s in seen if s.startswith(str(box))]
    assert len(opened) == 5, f"pending_mail(limit=5) opened {len(opened)} messages"
    every = CCShim.pending_mail(mail_dir=box)
    assert len(every) == _N, f"pending_mail with no limit returned {len(every)} of {_N}"


def test_the_cc_face_counts_every_message_and_shows_five():
    home = _scratch("face") / "home"
    _mailbox(home / ".cairn" / "devices" / "cc" / "0" / "mail", good=5)
    env = {k: v for k, v in os.environ.items()}
    env["HOME"] = str(home)
    from cairn.tools.base.script_argv import bash_script_argv
    got = subprocess.run(bash_script_argv(_FACE), capture_output=True, text=True, env=env, timeout=60)
    assert got.returncode == 0, f"the face exited {got.returncode}: {got.stderr[-600:]}"
    lines = got.stdout.splitlines()
    assert f"pending mail: {_N}" in lines, (
        f"the face did not count every message, the 35 unparseable ones included: {got.stdout}")
    shown = [ln.strip()[2:] for ln in lines if ln.startswith("  - ")]
    assert shown == [f"s{i:02d}" for i in range(5)], f"the face did not show the first five subjects: {shown}"


_TEETH = (test_mail_count_opens_no_message,
          test_pending_mail_with_a_limit_opens_only_that_many,
          test_the_cc_face_counts_every_message_and_shows_five)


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
