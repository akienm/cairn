#!/usr/bin/env python3
"""Proof for ticket 96e7372af1a4 — the mailcheck Stop hook reads only the mail that arrived since
its last run, so a full mailbox no longer pushes it past its 5 s budget.

Measured 2026-12-12 on akiendelllinux: bin/cmd/mailcheck parsed every msg-*.json in
~/.cairn/devices/cc/0/mail on every Stop. With 15,739 waiting files one run took 2.28-2.37 s,
and in 8 days the hook hit its 5 s timeout 31 times out of 662 runs (trouble
mailcheck-stop-hook-runs-past-its-5-s-budget). The build has the hook remember each message's
sender between runs (mailcheck_seen.json beside the mailbox) and open only names it has not
seen before.

TEETH A HOLLOW BUILD COULD NOT PASS (Law 8):
  1. A second run over 300 remembered messages and 1 new one opens exactly the 1 new file.
     The old hook opens all 301.
  2. The notice still counts every message and names every sender. After 100 messages are
     consumed, the next run drops them from the count and drops their sender, and it opens
     no file. A cache that never forgets a consumed message, or a hook that opens files
     again, goes red here.

Every tooth runs over a scratch mailbox: the hook's _MAIL_DIR points inside it, so the live
mailbox is never read or written.

    bin/cairn test bin/proofs/test_mailcheck_reads_only_the_mail_that_arrived_since.py
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import json
import pathlib
import sys
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
MAILCHECK = REPO / "bin" / "cmd" / "mailcheck"

PROVES = {"96e7372af1a4": {"1": "test_a_second_run_opens_only_the_new_message"}}


def _load():
    """A fresh copy of the hook, loaded at call time."""
    loader = importlib.machinery.SourceFileLoader("mailcheck_under_proof", str(MAILCHECK))
    spec = importlib.util.spec_from_loader("mailcheck_under_proof", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _mailbox():
    """A scratch instance dir holding an empty mailbox."""
    from cairn.tools.scratch.scratch import scratch_dir
    root = Path(scratch_dir("mailcheck-proof-"))
    (root / "mail").mkdir()
    return root / "mail"


def _drop(mail: Path, n: int, sender: str, start: int = 0) -> None:
    for i in range(start, start + n):
        rec = {"envelope": {"from": sender, "verb": "notify"}, "body": {"i": i}}
        (mail / f"msg-{sender}-{i:05d}.json").write_text(json.dumps(rec), encoding="utf-8")


@contextmanager
def _counting_reads(mail: Path):
    """Count read_text calls on files inside the scratch mailbox; restore Path after."""
    opened: list[str] = []
    real = pathlib.Path.read_text

    def counted(self, *a, **k):
        if Path(self).parent == mail:
            opened.append(Path(self).name)
        return real(self, *a, **k)

    pathlib.Path.read_text = counted
    try:
        yield opened
    finally:
        pathlib.Path.read_text = real


def _run(hook, mail: Path) -> tuple[str, list[str]]:
    hook._MAIL_DIR = mail
    buf = io.StringIO()
    with _counting_reads(mail) as opened, redirect_stdout(buf):
        rc = hook.main()
    assert rc == 0, f"the hook returned {rc}"
    return buf.getvalue().strip(), list(opened)


def test_a_second_run_opens_only_the_new_message():
    mail = _mailbox()
    _drop(mail, 100, "alpha")
    _drop(mail, 100, "beta")
    _drop(mail, 100, "gamma")
    hook = _load()
    _run(hook, mail)
    _drop(mail, 1, "delta")
    out, opened = _run(_load(), mail)
    assert opened == ["msg-delta-00000.json"], (
        f"the second run opened {len(opened)} file(s), not just the 1 new one: {opened[:5]}")
    assert out.startswith("You have 301 waiting messages from: alpha, beta, delta, gamma."), out
    print(f"second run opened {opened}; notice: {out[:70]}")


def test_the_notice_counts_every_message_and_forgets_the_consumed():
    mail = _mailbox()
    _drop(mail, 100, "alpha")
    _drop(mail, 50, "beta")
    _run(_load(), mail)
    for p in mail.glob("msg-alpha-*.json"):
        p.unlink()
    out, opened = _run(_load(), mail)
    assert out.startswith("You have 50 waiting messages from: beta."), out
    assert opened == [], f"the run after a consume opened {len(opened)} file(s): {opened[:5]}"
    for p in mail.glob("msg-beta-*.json"):
        p.unlink()
    out, opened = _run(_load(), mail)
    assert out == "" and opened == [], f"an empty mailbox printed {out!r} and opened {opened[:5]}"
    print(f"after the consume: {out[:60] or '(silent)'}")


TEETH = (test_a_second_run_opens_only_the_new_message,
         test_the_notice_counts_every_message_and_forgets_the_consumed)


def main() -> int:
    print(__doc__.strip().splitlines()[0])
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print(f"  PASS  {tooth.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            failed += 1
            print(f"  FAIL  {tooth.__name__}")
            print(f"        {type(exc).__name__}: {str(exc)[:300]}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
