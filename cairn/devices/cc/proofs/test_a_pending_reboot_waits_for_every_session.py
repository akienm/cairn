"""PROOF — a pending reboot waits for every CC session on the box (ticket 67edff8efd4d).

Akien, 2026-12-25: *"the ability to tell you when the box you're running on needs a reboot
(for updates) and then you can pause and save state when you reach a good stopping point."*
The system device sends the notice; the cc device holds a flag, every session sees one line
in mailcheck, each answers ready, and a reboot_readiness request reads whether all have.

What a hollow build cannot pass (Law 8):
  - deliver() that berths every envelope as mail writes no flag (1), answers no readiness
    request over the bus (4) and never drops the flag on reboot_done (5).
  - a mailcheck that prints only mail says nothing while the flag stands (2).
  - a reboot-ready that records any name, or records with no flag, is refused here (3).

Every tooth runs over a temporary directory: the shim's instance root, flag, mail dir,
ledger, sessions dir and claude command point inside it and are restored after; mailcheck
and the reboot-ready launcher run as subprocesses under a scratch HOME. The shim is imported
inside the teeth, never at module level — this build adds what they bind.

    python3 cairn/devices/cc/proofs/test_a_pending_reboot_waits_for_every_session.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "67edff8efd4d": {
        "1": "test_a_reboot_notice_raises_the_flag_and_pokes",
        "2": "test_mailcheck_names_the_pending_reboot",
        "3": "test_reboot_ready_marks_a_known_session",
        "4": "test_readiness_is_answered_over_the_bus",
        "5": "test_reboot_done_drops_the_flag",
    },
}

_MAILCHECK = _REPO_ROOT / "bin" / "cmd" / "mailcheck"
_REBOOT_READY = _REPO_ROOT / "cairn" / "devices" / "cc" / "0" / "bin" / "reboot-ready"
_TARGET = "proofbox_cc_0"   # the session name the idle poke aims at, pinned for the proof


class _Bus:
    """A bus that records what is posted to it."""

    def __init__(self):
        self.posts = []

    def post(self, **kw):
        self.posts.append(kw)
        return {"id": f"posted-{len(self.posts)}"}


@contextmanager
def _sandbox():
    """Point the shim at a scratch instance root; restore every name after."""
    from cairn.devices.cc import shim
    names = ("_INSTANCE_ROOT", "_MAIL_DIR", "_READ_DIR", "_LEDGER", "_SESSIONS_DIR",
             "_CLAUDE_CMD", "_REBOOT_FLAG")
    saved = {n: getattr(shim, n, None) for n in names}
    saved_target = shim.CCShim.__dict__["poke_target"]
    with tempfile.TemporaryDirectory(prefix="cc-reboot-proof-") as tmp:
        root = Path(tmp)
        inst = root / ".cairn" / "devices" / "cc" / "0"
        inst.mkdir(parents=True)
        (root / ".claude" / "sessions").mkdir(parents=True)
        shim._INSTANCE_ROOT = inst
        shim._MAIL_DIR = inst / "mail"
        shim._READ_DIR = inst / "mail_read"
        shim._LEDGER = inst / "mail_ledger.jsonl"
        shim._SESSIONS_DIR = root / ".claude" / "sessions"
        shim._CLAUDE_CMD = [sys.executable, "-c", "pass"]   # the poke launches nothing real
        shim._REBOOT_FLAG = inst / "reboot_pending.json"
        shim.CCShim.poke_target = staticmethod(lambda: _TARGET)
        try:
            yield shim, root
        finally:
            for n, v in saved.items():
                setattr(shim, n, v)
            shim.CCShim.poke_target = saved_target


def _session(root: Path, pid: int, name: str, status: str) -> None:
    (root / ".claude" / "sessions" / f"{pid}.json").write_text(
        json.dumps({"pid": pid, "name": name, "status": status}))


def _flag(shim) -> dict:
    return json.loads(Path(shim._REBOOT_FLAG).read_text())


def _ledger(shim) -> list[dict]:
    p = Path(shim._LEDGER)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _notice(host="proofbox", reason="updates"):
    return {"id": "env-notice", "sender": "system_rackmount", "verb": "reboot_pending",
            "body": {"host": host, "reason": reason}}


def _mailcheck(root: Path) -> str:
    env = {**os.environ, "HOME": str(root)}
    out = subprocess.run([sys.executable, str(_MAILCHECK)], env=env, capture_output=True,
                         text=True, timeout=60)
    assert out.returncode == 0, (out.returncode, out.stderr)
    return out.stdout


# --- teeth ------------------------------------------------------------------

def test_a_reboot_notice_raises_the_flag_and_pokes():
    """Outcome 1: the notice writes {at, host, reason, ready: {}} and pokes an idle session;
    a second notice keeps the first 'at' and its ready marks. It is never berthed as mail."""
    with _sandbox() as (shim, root):
        _session(root, 11, _TARGET, "idle")
        got = shim.CCShim().deliver(_notice())
        assert Path(shim._REBOOT_FLAG).is_file(), f"no flag after a reboot notice: {got}"
        flag = _flag(shim)
        assert set(flag) == {"at", "host", "reason", "ready"}, flag
        assert (flag["host"], flag["reason"], flag["ready"]) == ("proofbox", "updates", {}), flag
        assert not list(Path(shim._MAIL_DIR).glob("msg-*.json")), "the notice was berthed as mail"
        assert any(e.get("event") == "poked" for e in _ledger(shim)), \
            f"an idle session was not poked: {_ledger(shim)}"
        first_at = flag["at"]
        flag["ready"] = {_TARGET: "2026-12-25T00:00:00+00:00"}
        Path(shim._REBOOT_FLAG).write_text(json.dumps(flag))
        shim.CCShim().deliver(_notice(reason="again"))
        again = _flag(shim)
        assert again["at"] == first_at, (first_at, again)
        assert again["ready"] == {_TARGET: "2026-12-25T00:00:00+00:00"}, again


def test_mailcheck_names_the_pending_reboot():
    """Outcome 2: while the flag stands mailcheck prints one line naming the host and 'at' and
    the reboot-ready command, mail or no mail; with no flag it adds nothing."""
    with _sandbox() as (shim, root):
        assert _mailcheck(root) == "", "mailcheck spoke with no flag and no mail"
        shim.CCShim().deliver(_notice())
        at = _flag(shim)["at"]
        out = _mailcheck(root)
        lines = [x for x in out.splitlines() if "reboot" in x.lower()]
        assert len(lines) == 1, out
        assert "proofbox" in lines[0] and at in lines[0], lines[0]
        assert "cairn cc reboot-ready" in lines[0], lines[0]
        shim.CCShim().deliver({"from": "proof", "body": "hello"})
        out = _mailcheck(root)
        assert len([x for x in out.splitlines() if "reboot" in x.lower()]) == 1, out
        assert "waiting message" in out, out


def test_reboot_ready_marks_a_known_session():
    """Outcome 3: reboot-ready records ready[name]; an unknown name and a missing flag are
    refused, and the launcher reaches the same door."""
    with _sandbox() as (shim, root):
        _session(root, 21, "boxa_cc_0", "busy")
        assert shim.reboot_ready_main(["boxa_cc_0"]) != 0, "ready recorded with no reboot pending"
        assert not Path(shim._REBOOT_FLAG).exists()
        shim.CCShim().deliver(_notice())
        assert shim.reboot_ready_main(["nobody_cc_9"]) != 0, "an unknown session name was recorded"
        assert "nobody_cc_9" not in _flag(shim)["ready"]
        assert shim.reboot_ready_main(["boxa_cc_0"]) == 0
        assert "boxa_cc_0" in _flag(shim)["ready"], _flag(shim)
    assert _REBOOT_READY.is_file() and os.access(_REBOOT_READY, os.X_OK), "no reboot-ready launcher"
    with tempfile.TemporaryDirectory(prefix="cc-reboot-bin-") as tmp:
        out = subprocess.run([str(_REBOOT_READY), "anyone_cc_0"], capture_output=True, text=True,
                             env={**os.environ, "HOME": tmp}, timeout=60)
        assert out.returncode != 0 and "no reboot pending" in (out.stdout + out.stderr), \
            (out.returncode, out.stdout, out.stderr)
    from cairn.devices.cc import shim
    assert "reboot-ready" in Path(shim.__file__).read_text(), "reboot-ready is not in the verbs table"


def test_readiness_is_answered_over_the_bus():
    """Outcome 4: the reading, and a reboot_readiness request answered over the bus, reply_to
    its id, never berthed as mail."""
    with _sandbox() as (shim, root):
        off = shim.reboot_readiness()
        assert off["pending"] is False and off["clear"] is False, off
        _session(root, 31, "boxa_cc_0", "busy")
        _session(root, 32, "boxb_cc_0", "idle")
        shim.CCShim().deliver(_notice())
        r = shim.reboot_readiness()
        assert r["pending"] is True and r["since"] == _flag(shim)["at"], r
        assert r["sessions"] == {"boxa_cc_0": "busy", "boxb_cc_0": "idle"}, r
        assert r["clear"] is False, f"clear with a busy session unmarked: {r}"
        assert shim.reboot_ready_main(["boxa_cc_0"]) == 0
        r = shim.reboot_readiness()
        assert r["sessions"]["boxa_cc_0"] == "ready" and r["clear"] is True, r
        bus = _Bus()
        got = shim.CCShim(bus=bus).deliver({"id": "env-ask", "sender": "system_rackmount",
                                            "verb": "reboot_readiness", "body": {}})
        assert len(bus.posts) == 1, (bus.posts, got)
        post = bus.posts[0]
        assert post.get("to") == "system_rackmount" and post.get("reply_to") == "env-ask", post
        assert post.get("body") == shim.reboot_readiness(), post
        assert not list(Path(shim._MAIL_DIR).glob("msg-*.json")), "the request was berthed as mail"


def test_reboot_done_drops_the_flag():
    """Outcome 5: reboot_done ledgers the flag as done and removes it, so mailcheck goes quiet;
    with no flag standing it changes nothing."""
    with _sandbox() as (shim, root):
        shim.CCShim().deliver({"id": "env-done0", "sender": "system_rackmount",
                               "verb": "reboot_done", "body": {"host": "proofbox"}})
        assert not Path(shim._REBOOT_FLAG).exists() and _ledger(shim) == [], _ledger(shim)
        assert not list(Path(shim._MAIL_DIR).glob("msg-*.json")), "reboot_done berthed as mail"
        shim.CCShim().deliver(_notice())
        flag = _flag(shim)
        shim.CCShim().deliver({"id": "env-done", "sender": "system_rackmount",
                               "verb": "reboot_done", "body": {"host": "proofbox"}})
        assert not Path(shim._REBOOT_FLAG).exists(), "the flag stands after reboot_done"
        done = [e for e in _ledger(shim) if e.get("event") == "reboot_done"]
        assert len(done) == 1 and done[0].get("flag") == flag, _ledger(shim)
        assert not list(Path(shim._MAIL_DIR).glob("msg-*.json")), "reboot_done berthed as mail"
        assert "reboot" not in _mailcheck(root).lower(), "mailcheck still names the reboot"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
