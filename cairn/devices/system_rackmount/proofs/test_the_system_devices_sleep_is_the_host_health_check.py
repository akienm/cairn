"""The system device's sleep is the host health check (ticket 52c245af0adc).

Each box's system device declares the ``sleep`` verb, so the cairn device's sleep rotation
(cairn/devices/cairn/machines/sleep_cycle/token.py: the roster is every rack device whose
newest announced verb menu carries ``sleep``) hands it the token. Its sleep is a host health
check: cleanup, the update run's record, a reboot when the host needs one and nobody is at
the box, and every host-seam intention's verify. Each failed step raises one trouble named
``sleep-health:<step>:<host>``, and the token is answered either way.

EVERY HOST TOUCH IS AN INJECTED SEAM (the ticket's first constraint): the host reader (update
log, reboot-required flag, hostname), the runner that calls the tester's CLI, the rebooter,
the clock, the commons root holding the intentions, and the presence sample. No proof here
reboots, updates or seals the real host. The token arrives over a fixture bus and is answered
over it; nothing here imports the cairn device (RULE 1), so the roster's rule is restated as
the shape it reads: the newest announce record carrying a ``verbs`` list.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.devices.system_rackmount.rackmount import (  # noqa: E402
    SystemRackmountDevice, SystemRackmountShim)

PROVES = {"52c245af0adc": {
    "1": "test_the_verb_menu_carries_sleep_so_the_roster_lists_it",
    "2": "test_a_stale_or_failed_update_record_raises_and_an_absent_one_is_unmeasured",
    "3": "test_a_required_reboot_happens_only_when_idle_and_no_door_raises",
    "4": "test_each_red_host_seam_verify_raises_naming_its_intention",
    "5": "test_the_token_is_answered_with_every_step_even_when_one_raises",
}}

# Measured wall on akienyoga9i 2026-12-25: well under 2 s for all five; x1.5 floored at 30 s.
PROOF_TIMEOUT_S = 30

HOST = "fixturebox"
NOW = datetime(2026, 12, 25, 23, 30, 0)
ABSENT = {"read": True, "full_screen": False, "idle_s": 99999}
PRESENT = {"read": True, "full_screen": False, "idle_s": 3}


class _Bus:
    """A fixture bus: keeps every post; reads back by (to, channel)."""

    def __init__(self):
        self.posts: list[dict] = []

    def post(self, **kw):
        kw.setdefault("id", f"env{len(self.posts)}")
        self.posts.append(kw)
        return kw

    def read(self, to=None, channel=None):
        return [p for p in self.posts if p.get("to") == to and p.get("channel") == channel]

    def wire_delivery(self, *_a, **_kw):
        return None


class _Host:
    """The host reader seam: the update log's text (None = no record), the reboot flag."""

    def __init__(self, update_log=None, reboot_required=False):
        self._log, self._reboot = update_log, reboot_required

    def hostname(self):
        return HOST

    def update_log(self):
        return self._log

    def reboot_required(self):
        return self._reboot


def _ok_log(when="2026-12-25 06:00:22", overall="SUCCESS"):
    return (f"Started {when[:10]} 06:00:01 MST\n...\n"
            f"Finished {when} MST, overall: {overall}\nNo reboot required.\n")


def _commons(seams: dict[str, bool]) -> Path:
    """A fixture commons root: one host-seam intention per name (verify.command declared),
    plus one concept-piece that must never be run."""
    root = Path(scratch_dir("sleep52c2-"))
    d = root / "intentions-not-beside-code"
    d.mkdir()
    for name in seams:
        (d / f"{name}.json").write_text(json.dumps(
            {"node_class": "host-seam", "verify": {"command": f"check {name}"}}), "utf-8")
    (d / "a-concept.json").write_text(json.dumps({"node_class": "concept-piece"}), "utf-8")
    return root


def _device(*, host=None, presence=ABSENT, runner=None, rebooter=None, seams=None, bus=None):
    """A system device with every host touch injected, and its troubles kept in a list."""
    seams = seams or {}

    def default_runner(argv):
        name = Path(argv[argv.index("--host-seam") + 1]).stem
        return 0 if seams.get(name, True) else 1

    dev = SystemRackmountDevice(
        sampler=lambda: {"cpu": 1.0, "memory_available_mb": 4096.0, "presence": presence},
        bus=bus, host=host or _Host(update_log=_ok_log()), runner=runner or default_runner,
        rebooter=rebooter, clock=lambda: NOW, commons=_commons(seams))
    dev.troubles = []
    dev.raise_trouble = (lambda identity, *, why, detail=None, now=None:
                         dev.troubles.append({"identity": identity, "why": why,
                                              "detail": detail}) or {"poke": "kept"})
    return dev


def _step(result: dict, name: str) -> dict:
    return next(s for s in result["steps"] if s["step"] == name)


# ── 1 ───────────────────────────────────────────────────────────────────────
def test_the_verb_menu_carries_sleep_so_the_roster_lists_it():
    bus = _Bus()
    dev = _device(bus=bus)
    assert "sleep" in dev.declared_verbs(), sorted(dev.declared_verbs())
    shim = SystemRackmountShim(dev, bus)
    shim._announce_menu()
    menus = [r["body"]["verbs"] for r in bus.read(to=dev.device_id, channel="announce")
             if isinstance(r.get("body"), dict) and isinstance(r["body"].get("verbs"), list)]
    assert menus, "the shim announced no verb menu"
    assert "sleep" in menus[-1], menus[-1]   # the roster's rule: the newest menu carries sleep


# ── 2 ───────────────────────────────────────────────────────────────────────
def test_a_stale_or_failed_update_record_raises_and_an_absent_one_is_unmeasured():
    fresh = _device(host=_Host(update_log=_ok_log()))
    assert _step(fresh.sleep(), "update")["result"] == "green"
    assert not [t for t in fresh.troubles if t["identity"].startswith("sleep-health:update")]

    for log in (_ok_log(when="2026-12-24 06:00:22"),             # 41.5 h old: over 26 h
                _ok_log(overall="FAILED"),                        # fresh but not SUCCESS
                "Started 2026-12-25 06:00:01 MST\nhalfway\n"):    # no Finished line at all
        dev = _device(host=_Host(update_log=log))
        assert _step(dev.sleep(), "update")["result"] == "red", log
        ids = [t["identity"] for t in dev.troubles]
        assert ids.count(f"sleep-health:update:{HOST}") == 1, ids

    none = _device(host=_Host(update_log=None))
    assert _step(none.sleep(), "update")["result"] == "unmeasured"
    assert none.troubles == [], none.troubles


# ── 3 ───────────────────────────────────────────────────────────────────────
def test_a_required_reboot_happens_only_when_idle_and_no_door_raises():
    calls = []
    idle = _device(host=_Host(update_log=_ok_log(), reboot_required=True),
                   presence=ABSENT, rebooter=lambda: calls.append("reboot") or True)
    assert _step(idle.sleep(), "reboot")["result"] == "rebooting"
    assert calls == ["reboot"]

    calls.clear()
    busy = _device(host=_Host(update_log=_ok_log(), reboot_required=True),
                   presence=PRESENT, rebooter=lambda: calls.append("reboot") or True)
    assert _step(busy.sleep(), "reboot")["result"] == "deferred: someone is at the box"
    assert calls == [], "rebooted a box someone is using"
    assert busy.troubles == []

    nodoor = _device(host=_Host(update_log=_ok_log(), reboot_required=True), presence=ABSENT)
    assert _step(nodoor.sleep(), "reboot")["result"] == "red"
    t = [t for t in nodoor.troubles if t["identity"] == f"sleep-health:reboot:{HOST}"]
    assert len(t) == 1 and "no door" in t[0]["why"], nodoor.troubles

    clean = _device(host=_Host(update_log=_ok_log(), reboot_required=False))
    assert _step(clean.sleep(), "reboot")["result"] == "not required"


# ── 4 ───────────────────────────────────────────────────────────────────────
def test_each_red_host_seam_verify_raises_naming_its_intention():
    argvs = []
    seams = {"host-good": True, "host-bad-one": False, "host-bad-two": False}

    def runner(argv):
        argvs.append(argv)
        return 0 if seams[Path(argv[argv.index("--host-seam") + 1]).stem] else 1

    dev = _device(runner=runner, seams=seams)
    step = _step(dev.sleep(), "host-seam")
    assert step["result"] == "red", step
    ran = sorted(Path(a[a.index("--host-seam") + 1]).stem for a in argvs)
    assert ran == sorted(seams), ran                        # the concept-piece never ran
    for a in argvs:
        assert a[-1] == "--seal" and a[1:3] == ["test", "--host-seam"], a
        assert Path(a[0]).name.startswith("cairn"), a        # through the tester's CLI
    hs = [t for t in dev.troubles if t["identity"] == f"sleep-health:host-seam:{HOST}"]
    assert len(hs) == 2, dev.troubles
    named = sorted(Path(t["detail"]["intention"]).stem for t in hs)
    assert named == ["host-bad-one", "host-bad-two"], named

    green = _device(seams={"host-good": True})
    assert _step(green.sleep(), "host-seam")["result"] == "green"
    assert green.troubles == []


# ── 5 ───────────────────────────────────────────────────────────────────────
def test_the_token_is_answered_with_every_step_even_when_one_raises():
    bus = _Bus()

    def broken(_argv):
        raise RuntimeError("the tester's CLI is gone")

    dev = _device(bus=bus, runner=broken, seams={"host-x": True})
    hand = {"id": "hand1", "sender": "cairn", "to": dev.device_id, "channel": "personal",
            "verb": "", "body": {"sleep_token": "cyc42", "position": 0, "of": 1}}
    dev.receive(hand)
    answers = [p for p in bus.posts if p.get("to") == "cairn" and p.get("verb") == "sleep-token"]
    assert len(answers) == 1, bus.posts
    body = answers[0]["body"]
    assert body["sleep_token"] == "cyc42" and body["device"] == dev.device_id, body
    steps = [s["step"] for s in body["answer"]["steps"]]
    assert steps == ["cleanup", "update", "reboot", "host-seam"], steps
    hs = next(s for s in body["answer"]["steps"] if s["step"] == "host-seam")
    assert hs["result"] == "raised" and "RuntimeError" in hs["error"], hs
    assert f"sleep-health:host-seam:{HOST}" in [t["identity"] for t in dev.troubles]

    # the verb door answers too: a verbed sleep returns the same steps, never the token key
    out = dev.declared_verbs()["sleep"]({"id": "v1", "sender": "cairn", "verb": "sleep",
                                         "body": {}})
    assert [s["step"] for s in out["steps"]] == steps and "sleep_token" not in out, out


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
