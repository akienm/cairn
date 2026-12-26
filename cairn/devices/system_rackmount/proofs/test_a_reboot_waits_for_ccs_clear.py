"""The system device announces a reboot and waits for cc's clear (ticket 31c2f45d714d).

52c245af0adc's sleep reboots a box that needs it once nobody is at the keyboard, but it tells no
CC session: a session mid-work is either rebooted over or keeps the box from ever going idle.
Akien, 2026-12-25: "announcing it's needed is one of the things SYSTEM DEVICE should send you a
message about." So, while the device is wired to a bus, the reboot step posts reboot_pending to
cc once per notice (a notice file beside the device's instance marks it out), asks cc
reboot_readiness, and reboots only on clear=true. A sleep that finds the box still blocked
raises a trouble once per notice, and the first pulse after the boot posts reboot_done.

EVERY HOST TOUCH IS INJECTED (the ticket's third constraint): the bus, the reboot seam, the
reboot-required reading, the boot time, the clock, the notice directory, and the subprocess
the device's own rebooter runs. No proof here reboots, posts to the real bus or reads logind.
cc is reached only as a bus address (RULE 1); its answer is restated as the shape it sends:
{pending, since, sessions: {name: ready|idle|busy}, clear}.

    bin/cairn test cairn/devices/system_rackmount/proofs/test_a_reboot_waits_for_ccs_clear.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"31c2f45d714d": {
    "1": "test_a_required_reboot_posts_one_notice_and_writes_the_notice_file",
    "2": "test_the_box_reboots_only_when_cc_answers_clear",
    "3": "test_an_unanswered_readiness_never_reboots_and_raises",
    "4": "test_the_first_pulse_after_the_boot_posts_done_and_drops_the_notice",
    "5": "test_a_notice_still_blocked_at_a_later_sleep_raises_once",
    "6": "test_the_rebooter_is_the_devices_own_host_call_and_never_sudo",
}}

# Measured on akienyoga9i 2026-12-25: teeth 1.2 s, tester wall 84 s cold (startup, not the proof);
# x1.5 of the proof run, floored at 30 s.
PROOF_TIMEOUT_S = 30

HOST = "fixturebox"
NOW = datetime(2026, 12, 25, 23, 30, 0)
ABSENT = {"read": True, "full_screen": False, "idle_s": 99999}
OK_LOG = f"Started 2026-12-25 06:00:01 MST\n...\nFinished 2026-12-25 06:04:00 MST, overall: SUCCESS\n"


def _readiness(clear: bool, sessions: dict[str, str]) -> dict:
    """What cc's reboot_readiness answers, as the envelope bus.request returns."""
    return {"id": "reply1", "body": {"pending": True, "since": NOW.isoformat(),
                                     "sessions": sessions, "clear": clear}}


BLOCKED = _readiness(False, {"fixturebox_cc_0": "busy", "fixturebox_cc_1": "idle",
                             "fixturebox_cc_2": "ready"})
CLEAR = _readiness(True, {"fixturebox_cc_0": "ready", "fixturebox_cc_1": "idle"})


class _Bus:
    """A fixture bus: keeps every post and every request; a request answers ``answer`` (an
    exception instance is raised, as the wire raises TimeoutError)."""

    def __init__(self, answer=None):
        self.posts: list[dict] = []
        self.requests: list[dict] = []
        self.answer = answer

    def post(self, **kw):
        kw.setdefault("id", f"env{len(self.posts)}")
        self.posts.append(kw)
        return kw

    def request(self, **kw):
        self.requests.append(kw)
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer

    def read(self, to=None, channel=None):
        return [p for p in self.posts if p.get("to") == to and p.get("channel") == channel]

    def wire_delivery(self, *_a, **_kw):
        return None

    def to_cc(self, verb: str) -> list[dict]:
        return [p for p in self.posts if p.get("to") == "cc" and p.get("verb") == verb]


class _Host:
    """The host reader seam: reboot-required and the boot time (52c2's seam plus 31c2's)."""

    def __init__(self, reboot_required=True, boot_time=None):
        self._reboot, self.boot = reboot_required, boot_time

    def hostname(self):
        return HOST

    def update_log(self):
        return OK_LOG

    def reboot_required(self):
        return self._reboot

    def boot_time(self):
        return self.boot


def _device(*, bus, host=None, rebooter=None, notice_dir=None):
    from cairn.devices.system_rackmount.rackmount import SystemRackmountDevice
    dev = SystemRackmountDevice(
        sampler=lambda: {"cpu": 1.0, "memory_available_mb": 4096.0, "presence": ABSENT},
        bus=bus, host=host or _Host(), runner=lambda argv: 0,
        rebooter=rebooter or (lambda: None), clock=lambda: NOW,
        commons=_empty_commons(), notice_dir=notice_dir or Path(scratch_dir("reboot31c2-")))
    dev.troubles = []
    dev.raise_trouble = (lambda identity, *, why, detail=None, now=None:
                         dev.troubles.append({"identity": identity, "why": why,
                                              "detail": detail}) or {"poke": "kept"})
    return dev


def _empty_commons() -> Path:
    root = Path(scratch_dir("reboot31c2-commons-"))
    (root / "intentions-not-beside-code").mkdir()
    return root


def _reboot_step(dev) -> dict:
    return next(s for s in dev.sleep()["steps"] if s["step"] == "reboot")


def _ids(dev) -> list[str]:
    return [t["identity"] for t in dev.troubles]


# ── 1 ───────────────────────────────────────────────────────────────────────
def test_a_required_reboot_posts_one_notice_and_writes_the_notice_file():
    bus = _Bus(BLOCKED)
    notices = Path(scratch_dir("reboot31c2-"))
    dev = _device(bus=bus, notice_dir=notices)
    _reboot_step(dev)
    pending = bus.to_cc("reboot_pending")
    assert len(pending) == 1, bus.posts
    assert pending[0]["sender"] == "system_rackmount", pending[0]
    assert pending[0]["body"]["host"] == HOST and pending[0]["body"].get("reason"), pending[0]
    notice = json.loads((notices / "reboot_notice.json").read_text(encoding="utf-8"))
    assert notice["host"] == HOST and notice["at"] == NOW.isoformat(), notice
    _reboot_step(dev)
    assert len(bus.to_cc("reboot_pending")) == 1, "a standing notice was announced again"

    quiet = _Bus(BLOCKED)
    clean = _device(bus=quiet, host=_Host(reboot_required=False))
    assert _reboot_step(clean)["result"] == "not required"
    assert quiet.posts == [] and quiet.requests == [], (quiet.posts, quiet.requests)


# ── 2 ───────────────────────────────────────────────────────────────────────
def test_the_box_reboots_only_when_cc_answers_clear():
    calls = []
    bus = _Bus(CLEAR)
    dev = _device(bus=bus, rebooter=lambda: calls.append("reboot"))
    assert _reboot_step(dev)["result"] == "rebooting"
    assert calls == ["reboot"]
    ask = bus.requests[-1]
    assert (ask["to"], ask["verb"], ask["sender"], ask["body"]) == (
        "cc", "reboot_readiness", "system_rackmount", {}), ask
    assert ask.get("why") and ask.get("timeout"), ask

    calls.clear()
    blocked = _device(bus=_Bus(BLOCKED), rebooter=lambda: calls.append("reboot"))
    step = _reboot_step(blocked)
    assert calls == [], "rebooted while cc was not clear"
    assert step["result"].startswith("waiting on cc"), step
    assert "fixturebox_cc_0" in step["result"], step
    assert "fixturebox_cc_1" not in step["result"] and "fixturebox_cc_2" not in step["result"], step


# ── 3 ───────────────────────────────────────────────────────────────────────
def test_an_unanswered_readiness_never_reboots_and_raises():
    for answer in (TimeoutError("timed out"), None, {"id": "x", "body": None}):
        calls = []
        dev = _device(bus=_Bus(answer), rebooter=lambda: calls.append("reboot"))
        _reboot_step(dev)
        assert calls == [], f"rebooted on an unanswered readiness ({answer!r})"
        assert _ids(dev).count(f"sleep-health:reboot-unanswered:{HOST}") == 1, (answer, dev.troubles)


# ── 4 ───────────────────────────────────────────────────────────────────────
def test_the_first_pulse_after_the_boot_posts_done_and_drops_the_notice():
    from cairn.devices.system_rackmount.rackmount import SystemRackmountShim
    notices = Path(scratch_dir("reboot31c2-"))
    host = _Host(boot_time=NOW - timedelta(days=2))
    bus = _Bus(BLOCKED)
    dev = _device(bus=bus, host=host, notice_dir=notices)
    _reboot_step(dev)                                   # the notice goes out
    shim = SystemRackmountShim(dev, bus)
    shim.on_pulse(NOW)                                  # booted before the notice: not yet
    assert bus.to_cc("reboot_done") == [] and (notices / "reboot_notice.json").exists()
    host.boot = NOW + timedelta(minutes=3)              # the box came back up
    shim.on_pulse(NOW + timedelta(minutes=5))
    done = bus.to_cc("reboot_done")
    assert len(done) == 1 and done[0]["body"]["host"] == HOST, bus.posts
    assert not (notices / "reboot_notice.json").exists(), "the notice outlived the boot"
    shim.on_pulse(NOW + timedelta(minutes=6))
    assert len(bus.to_cc("reboot_done")) == 1, "reboot_done posted twice"

    none = _Bus(BLOCKED)
    SystemRackmountShim(_device(bus=none, host=_Host(boot_time=NOW)), none).on_pulse(NOW)
    assert none.to_cc("reboot_done") == [], "reboot_done posted with no notice out"


# ── 5 ───────────────────────────────────────────────────────────────────────
def test_a_notice_still_blocked_at_a_later_sleep_raises_once():
    dev = _device(bus=_Bus(BLOCKED))
    blocked = f"sleep-health:reboot-blocked:{HOST}"
    _reboot_step(dev)                                   # the sleep that writes the notice
    assert blocked not in _ids(dev), dev.troubles
    _reboot_step(dev)                                   # the notice stands, still not clear
    raised = [t for t in dev.troubles if t["identity"] == blocked]
    assert len(raised) == 1, dev.troubles
    assert "fixturebox_cc_0" in raised[0]["why"], raised[0]
    assert "fixturebox_cc_1" not in raised[0]["why"] and "fixturebox_cc_2" not in raised[0]["why"]
    _reboot_step(dev)
    assert _ids(dev).count(blocked) == 1, "raised again for the same notice"


# ── 6 ───────────────────────────────────────────────────────────────────────
class _Done:
    def __init__(self, stdout="", returncode=0):
        self.stdout, self.returncode, self.stderr = stdout, returncode, ""


def _runner(session: str):
    argvs: list[list[str]] = []

    def run(argv, **_kw):
        argvs.append(list(argv))
        return _Done(session if argv[0] == "loginctl" else "")
    return run, argvs


def test_the_rebooter_is_the_devices_own_host_call_and_never_sudo():
    from cairn.devices.system_rackmount.rackmount import HostRebooter, SystemRackmountDevice

    run, argvs = _runner("Active=yes\nRemote=no\n")
    _reboot_step(_device(bus=_Bus(CLEAR), rebooter=HostRebooter(run=run, os_name="posix")))
    assert ["systemctl", "reboot"] in argvs, argvs

    for session in ("Active=no\nRemote=no\n", "Active=yes\nRemote=yes\n", ""):
        run, argvs = _runner(session)
        dev = _device(bus=_Bus(CLEAR), rebooter=HostRebooter(run=run, os_name="posix"))
        _reboot_step(dev)
        assert not [a for a in argvs if a[0] == "systemctl"], (session, argvs)
        assert _ids(dev).count(f"sleep-health:reboot-no-session:{HOST}") == 1, (session, dev.troubles)

    run, argvs = _runner("")
    _reboot_step(_device(bus=_Bus(CLEAR), rebooter=HostRebooter(run=run, os_name="nt")))
    assert argvs == [["shutdown", "/r", "/t", "60"]], argvs
    assert not [a for a in argvs if any("sudo" in part for part in a)], argvs

    plain = SystemRackmountDevice(sampler=lambda: {}, bus=None, host=_Host(), clock=lambda: NOW)
    assert isinstance(plain._rebooter, HostRebooter), "the device's default rebooter is not its own"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
