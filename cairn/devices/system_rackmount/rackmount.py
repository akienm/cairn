"""system_rackmount — THE SYSTEM DEVICE: owner of the host's resource predicates.

The one device that stands in for the SYSTEM underneath (converged with Akien 2026-07-18;
outline 5.5–5.6). It OWNS the host-resource data
— CPU, memory, disk — and ADVERTISES the probes it can serve against them. It is NOT a
central scheduler (that framing, and the ``interval/date/quantity/state`` trigger enum, were
the goof this rework deletes). Scheduling is the universal heartbeat + shim + probe
mechanism; this device is just the OWNER of one kind of data other devices want triggers on.

THE WORKED EXAMPLE, made physics — "alert me at 80% CPU":
  1. ADVERTISE. The system device publishes a menu: "I accept a ``cpu_threshold`` probe,
     takes a value" — one item in ``advertises()`` (part of its Form v0 #2 surface).
  2. SUBSCRIBE. A caller says "I'll take one of those — value 80, here's my address." It
     never learns the system device's internal method; it names a MENU ITEM, a value, and a
     poke address.
  3. RESOLVE INTERNALLY. The system device builds the predicate ITSELF — a ``Probe`` whose
     trigger closes over ``self._reading()["cpu"] >= 80``. The caller's ``object.object.method``
     ignorance is preserved.
  4. POKE. On each heartbeat pulse, the device's shim evaluates that probe. The reading is
     the system device's OWN data, sampled INSIDE the device (Law 6 — evaluated where its data
     is owned); the caller's raw CPU number NEVER crosses the bus. Only the POKE does — and its
     body says only THAT the caller's line was crossed, never the reading that crossed it.

So the advertise/subscribe/poke protocol + Law-6-local-evaluation are what "abstracts host
services device-independently" actually cashes out to: any device can ask the system device
for a resource trigger, and the host's metrics stay home.

TWO DOORS, ONE PREDICATE (the second added 2026-08-04, ratified by Akien). The menu above is
the POKE-ME-WHEN door: you subscribe and the shim wakes you. ``ask()`` is the MAY-I door: the
same advertised item, the same device-resolved predicate, pulled instead of pushed. It returns
a VERDICT — "your line is crossed", true or false — never the reading. That is the whole point:
a caller that receives the number receives the METRIC'S SEMANTICS too, and this device could
then never change how it measures without touching every caller. A caller that receives a
verdict is coupled to its own line and nothing else. The raw-number door ("tell me about
yourself" — introspection, for curiosity/self-exploration) is a THIRD shape, named and
deliberately NOT built: it has no customer yet, and unlike these two it exports semantics by
design, which is safe only because no gate would depend on it.

FILED EDGES (children of this stone, not faked):
  - ``disk`` is not sampled — same shape as the two below, mounts when a consumer asks.
    Privilege (sudo_relay) is a host service in this same family, built standalone first,
    migrating behind this device when a second consumer makes the seam pay.
  - A threshold subscription pokes once at the crossing (the shim's default, BaseShim keeps
    the was-true memory), not every pulse its line holds. ``presence`` (ticket 16315a377835) is
    the first CHANGE-triggered item: it pokes on every change of the verdict, present to absent
    AND back, so its trigger is "the verdict differs from the last one seen" fired with
    ``while_true``. Unsubscribe still waits on a real consumer's need.
  - ADVERTISE / SUBSCRIBE are direct calls today; expressing them as bus messages (like the
    poke already is) is a filed edge — the protocol's shape is here, its wire form grows with
    the bus's adapter.
  - The real host sampler (rich per-core CPU, memory, disk) is the OS-specific backing this
    device will own — a thin edge; the PREDICATE physics is proven by injecting a reading.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from cairn.tools.base.probe import Probe
from cairn.tools.base.device import BaseDevice
from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.base.shim import BaseShim


def _cpu_percent() -> float | None:
    """Host CPU pressure RIGHT NOW: the RUNNABLE count (field 4 of /proc/loadavg, the
    ``running/total`` pair) normalized by core count, as a percent.

    WHY NOT THE LOAD AVERAGE — MEASURED 2026-08-04. This device used to serve
    ``os.getloadavg()[0]``, which the kernel recomputes only every 5s as a ~60s exponentially
    decaying average. Four CPU burners on this 8-core box (truth ~50%) read: 5.5% at t=0, 9.1%
    at t=1s and unchanged through t=5s, 12.4% at t=8s, 15.4% at t=12s. Twelve seconds after the
    box was half-consumed the served metric still said 15%. An admission gate reading that
    number lets every builder in, because the previous builder is still invisible when the next
    one asks. The adjacent field went 2 -> 6 within one second of the same event. The gate needs
    to see a launch before the next asker arrives; only the instantaneous field does that.

    The reading process is itself runnable, so an idle box floors at ``1/cores``, not 0 — an
    honest offset, not a fudge, and small enough that no line worth setting sits under it."""
    try:
        with open("/proc/loadavg") as fh:
            runnable = int(fh.read().split()[3].split("/")[0])
    except (OSError, IndexError, ValueError):
        return None  # not a Linux /proc host — say so, don't fake a number (CP1)
    cores = os.cpu_count() or 1
    return round(runnable / cores * 100, 1)


def _memory_available_mb() -> float | None:
    """Memory a new process could actually claim, in MB — ``MemAvailable`` from /proc/meminfo.

    Instantaneous (no averaging anywhere in its derivation), so it carries none of the lag the
    CPU note above documents. ``MemAvailable``, not ``MemFree``: free memory on a warm box is
    near zero because the kernel holds reclaimable cache, and a gate reading MemFree would
    refuse every build on a perfectly healthy host."""
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except (OSError, IndexError, ValueError):
        return None
    return None  # the field is absent on kernels < 3.14 — honestly unavailable, never a guess


def _default_sampler() -> dict:
    """Best-effort, dependency-free host reading. The one part that needs the real host —
    injected in proofs so the predicate physics is provable without it. disk is a filed edge.
    ``presence`` is the presence tool's raw sample (unread off Windows); each subscriber's
    threshold is applied to it by the tool's one rule, ``presence.verdict``."""
    from cairn.devices.system_rackmount.tools.presence import presence
    return {"cpu": _cpu_percent(), "memory_available_mb": _memory_available_mb(),
            "presence": presence.sample()}


# ── the sleep: the host health check (ticket 52c245af0adc) ─────────────────────
# The cairn device's sleep rotation hands its token to every rack device whose announced verb
# menu carries "sleep" (cairn/devices/cairn/machines/sleep_cycle/token.py). The hand arrives
# VERB-LESS on personal and is answered to cairn under verb "sleep-token", body
# {sleep_token, device, answer}. Those three names are that contract's wire words, restated
# here because this device may not import the cairn device (RULE 1).
SLEEP_VERB = "sleep"
TOKEN_KEY = "sleep_token"
ANSWER_VERB = "sleep-token"
ROTATION = "cairn"

UPDATE_MAX_AGE = timedelta(hours=26)      # the daily 06:00 run, plus slack for a late start
REBOOT_FLAG = "/var/run/reboot-required"  # what apt leaves when a package wants a reboot
IDLE_THRESHOLD_S = 900                    # no input for 15 min and no full-screen app = idle
# The reboot handshake with cc (ticket 31c2f45d714d). The verbs are cc's wire words, restated
# here because this device reaches cc only as a bus address (RULE 1). cc answers readiness as
# {pending, since, sessions: {name: ready|idle|busy}, clear}.
CC = "cc"
PENDING_VERB = "reboot_pending"
READINESS_VERB = "reboot_readiness"
DONE_VERB = "reboot_done"
READINESS_TIMEOUT_S = 30
NOTICE_FILE = "reboot_notice.json"
_CLEAR_STATES = ("ready", "idle")
_OWN = object()   # "rebooter" left out: the device's own HostRebooter; None means no door
_FINISHED = re.compile(r"^Finished (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\b.*?overall:\s*(\w+)",
                       re.MULTILINE)


class _Host(DiagnosticBase):
    """The real host reader: the one place the sleep touches this box's files. Injected in
    proofs (no proof reads, updates or reboots the real host)."""

    def hostname(self) -> str:
        from cairn.devices.system_rackmount.tools.host.host import host_name
        return host_name()

    def update_log(self) -> str | None:
        """The daily update run's log, ``~/<hostname>/logs/updates.log``; None when this box
        keeps none (Windows has no update timer), which the step reads as unmeasured."""
        path = Path.home() / self.hostname() / "logs" / "updates.log"
        try:
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    def reboot_required(self) -> bool:
        return os.path.exists(REBOOT_FLAG)

    def boot_time(self) -> datetime | None:
        """When this host last booted, as local naive time (the clock's shape); None unread.
        Linux: /proc/stat btime. Windows: now less GetTickCount64's uptime."""
        try:
            if os.name == "nt":
                import ctypes
                tick = ctypes.windll.kernel32.GetTickCount64
                tick.restype = ctypes.c_ulonglong
                return datetime.now() - timedelta(milliseconds=tick())
            with open("/proc/stat") as fh:
                for line in fh:
                    if line.startswith("btime "):
                        return datetime.fromtimestamp(int(line.split()[1]))
        except (OSError, ValueError, AttributeError):
            return None
        return None


class NoLocalSession(Exception):
    """The Linux reboot is refused: no Active, local logind session for this user."""


class HostRebooter(DiagnosticBase):
    """The reboot door, filled inside the system device (ticket 31c2f45d714d, outcome 6): a
    host call as the device's own user, never through sudo_relay or any root door. Linux runs
    ``systemctl reboot`` only while logind says this user's session is Active and not Remote
    (polkit lets an active local session reboot without root); Windows runs
    ``shutdown /r /t 60``. ``run`` is the subprocess seam, injected in every proof."""

    def __init__(self, run=None, os_name: str | None = None) -> None:
        super().__init__()
        self._run = run or self._subprocess
        self._os = os_name or os.name

    @staticmethod
    def _subprocess(argv, **kw):
        from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
        return subprocess.run(argv, capture_output=True, text=True, timeout=30,
                              **windowless_kwargs())

    def session(self) -> dict:
        """logind's word on this user's session. ``auto`` is the caller's session, or when the
        caller has none (a service), the user's graphical or display session."""
        done = self._run(["loginctl", "show-session", "auto", "-p", "Active", "-p", "Remote"])
        pairs = dict(line.split("=", 1) for line in (done.stdout or "").splitlines()
                     if "=" in line)
        return {"active": pairs.get("Active") == "yes", "remote": pairs.get("Remote") != "no",
                "raw": (done.stdout or "").strip()}

    def __call__(self):
        if self._os == "nt":
            argv = ["shutdown", "/r", "/t", "60"]
        else:
            seen = self.session()
            if not seen["active"] or seen["remote"]:
                raise NoLocalSession(f"logind session not Active and local: {seen['raw']!r}")
            argv = ["systemctl", "reboot"]
        done = self._run(argv)
        if getattr(done, "returncode", 0) != 0:
            raise RuntimeError(f"{' '.join(argv)} returned {done.returncode}: "
                               f"{(getattr(done, 'stderr', '') or '').strip()[:300]}")
        return True


def _tester_cli_runner(argv: list[str]) -> int:
    """Run the tester's CLI (``cairn test --host-seam <path> --seal``) and return its code:
    0 green, 1 red, 2 not a host-seam. Reached as a command, never imported (RULE 1)."""
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    done = subprocess.run(argv, capture_output=True, text=True, timeout=120,
                          **windowless_kwargs())
    return done.returncode


def _cairn_cli() -> str:
    from cairn.tools.base.address import ROOTS
    name = "cairn.cmd" if sys.platform == "win32" else "cairn"
    return str(Path(ROOTS["repo"]) / "bin" / name)


class SystemRackmountDevice(BaseDevice):
    """The system device (carries CP1-CP6; reports intention/state/settings). It owns the
    host-resource data and serves threshold probes on it: ``advertises`` the menu,
    ``subscribe`` wires a caller's request into a device-local predicate, and the shim pokes
    the subscriber when the predicate holds — the reading never leaving the device (Law 6)."""

    # The menu this device advertises. Each entry names what a caller passes — never an internal
    # method — and which DOORS serve it: "subscribe" (poke me when) and "ask" (may I, right now).
    # Both doors run the SAME device-resolved predicate; disk is the same shape, filed until a
    # consumer asks. memory mounted 2026-08-04 when admission control became its first consumer.
    ADVERTISED: dict[str, dict] = {
        "cpu_threshold": {
            "takes": ["value"],
            "units": "percent of cores runnable",
            "doors": ["subscribe", "ask"],
            "why": "your line is crossed when CPU pressure is AT OR OVER your value — evaluated "
            "here, your value never leaves as a number (Law 6)",
        },
        "memory_floor": {
            "takes": ["value"],
            "units": "MB available",
            "doors": ["subscribe", "ask"],
            "why": "your line is crossed when available memory falls BELOW your value — the "
            "opposite direction from a threshold, which is why it is its own menu item and not "
            "a flag on one (a caller should never have to know which way a metric runs)",
        },
        "presence": {
            "takes": ["value"],
            "units": "seconds since the last input that still count as someone at the box",
            "doors": ["subscribe", "ask"],
            "why": "someone is at this box while a full-screen app runs or input came within "
            "your value; a subscriber is poked when that CHANGES (present to absent or back), "
            "the poke carrying only the new verdict, and ask answers it as a bool. Read from "
            "what Windows measures (tools/presence); unread elsewhere, which is never present "
            "(ticket 16315a377835)",
        },
    }

    def __init__(self, sampler=None, device_id: str = "system_rackmount", *, bus=None,
                 host=None, runner=None, rebooter=_OWN, clock=None, commons=None,
                 notice_dir=None) -> None:
        """``sampler`` is the resource reading; the rest are the sleep's seams (ticket
        52c245af0adc): ``bus`` answers the token (the shim hands over its own when wired),
        ``host`` reads the update log and the reboot flag, ``runner`` calls the tester's CLI,
        ``rebooter`` is the reboot door (left out: the device's own HostRebooter, ticket
        31c2f45d714d; None: there is none), ``clock`` is local now, ``commons`` holds
        intentions-not-beside-code, ``notice_dir`` holds the reboot notice (default: this
        device's instance space)."""
        super().__init__()
        self._sampler = sampler or _default_sampler
        self._device_id = device_id
        self._subs: dict[str, dict] = {}   # sub_id -> {name, address, value, why, probe}
        self._counter = 0
        self._bus = bus
        self._host = host or _Host()
        self._runner = runner or _tester_cli_runner
        self._rebooter = HostRebooter() if rebooter is _OWN else rebooter
        self._notice_dir = notice_dir
        self._clock = clock or datetime.now
        self._commons = commons

    @property
    def device_id(self) -> str:
        return self._device_id

    # --- (1) advertise the menu ---------------------------------------------

    def advertises(self) -> list[dict]:
        """The probes this device offers — a caller inspects this, then subscribes by menu
        name. Part of the Form v0 #2 surface (inspecting the device shows what it can serve)."""
        return [{"probe": name, **spec} for name, spec in self.ADVERTISED.items()]

    # --- (2)+(3) subscribe; resolve the method internally -------------------

    def subscribe(self, name: str, *, address: str, why: str, value,
                  channel: str = "personal") -> str:
        """Wire a caller's request into a device-local probe and return its subscription id.
        The caller names a MENU ITEM (`name`), a `value`, and a poke `address` — never an
        internal method. The device RESOLVES ITS OWN PREDICATE (`_resolve`) and bakes the
        caller's value into it. An unadvertised name is refused loudly (CP1). The poke body will
        say only THAT the line was crossed, carrying the caller's own value, never the reading."""
        if name not in self.ADVERTISED:
            raise KeyError(f"no advertised probe {name!r}; this device offers "
                           f"{sorted(self.ADVERTISED)} (inspect advertises())")
        self._counter += 1
        sub_id = f"{name}#{self._counter}"
        if name == "presence":
            # CHANGE-triggered: true on exactly the pulse the verdict differs from the last one
            # seen, so while_true pokes once per change, both directions, consecutive pulses
            # included (the shim's crossing memory would swallow a change on the next pulse).
            # The first pulse only learns the state. An unread host (None) is no change.
            seen = {"last": None}

            def trigger(now, context, _seen=seen, _value=value):
                cur = self._presence(_value)
                if cur is None:
                    return False
                if _seen["last"] is None or _seen["last"] == cur:
                    _seen["last"] = cur
                    return False
                _seen["last"] = cur
                return True

            probe = Probe(
                why=why, trigger=trigger, to=address, channel=channel, while_true=True,
                body={"alert": name, "threshold_s": value},
                carry=lambda context, _seen=seen: {"present": _seen["last"]},  # the verdict only
            )
        else:
            trigger = self._resolve(name, value)   # internal — the caller never sees this
            probe = Probe(
                why=why,
                trigger=trigger,
                to=address,
                channel=channel,
                body={"alert": name, "crossed": value},  # the caller's line, NOT the owned reading
            )
        self._subs[sub_id] = {"name": name, "address": address, "value": value,
                              "why": why, "probe": probe}
        # GATE CONTACT (DiagnosticBase, cairn/tools/base/diagnostic.py): a predicate was BORN — a rare,
        # low-frequency boundary crossing, worth a standing thin breadcrumb. NOT the per-pulse
        # evaluation (_over/_reading), which would be the firehose the discipline forbids. Thin by
        # design: it points to the subscription (pointer=sub_id) and stamps the time; the value and
        # address live in state() (Law 6 — the breadcrumb carries no owned reading). Held until a
        # receiver is wired (set_diagnostic_receiver), never silently dropped (Law 7). The
        # line-crossing/poke emit is a FILED EDGE, not faked: the poke fires in the shim's _fire
        # (BaseShim is not an emitter) and wants edge-detection — it grows when a real flake needs
        # watching (the targeted-and-temporary instrument discipline).
        self.emit("subscribe", pointer=sub_id)
        return sub_id

    # --- (2') ask: the same predicate, pulled ------------------------------

    def ask(self, name: str, value) -> bool:
        """THE MAY-I DOOR. Is the caller's line crossed RIGHT NOW? Returns the same verdict the
        poke would carry — a bool, never the reading (Law 6).

        No new machinery: it resolves the caller's line into the device's own predicate exactly
        as ``subscribe`` does, and evaluates it once instead of every pulse. That is the whole
        implementation, and it is the argument for the shape — an ask door that returned the
        NUMBER would have needed a second, different thing to exist.

        Deliberately NOT emitting a diagnostic breadcrumb: ``subscribe`` emits because a
        predicate being BORN is rare and low-frequency; an ask fires on every admission check,
        which is the firehose the instrument discipline forbids. It is the answer that matters
        and the caller records what it did with it."""
        if name not in self.ADVERTISED:
            raise KeyError(f"no advertised probe {name!r}; this device offers "
                           f"{sorted(self.ADVERTISED)} (inspect advertises())")
        return bool(self._resolve(name, value)(None, None))

    def _resolve(self, name: str, value):
        """Map an advertised menu name to the device's OWN predicate, closing over device-local
        data so the reading stays home (Law 6). This is the method-resolution the caller is kept
        ignorant of — it only ever named the menu item. Both doors resolve through here, so a
        subscription and an ask on the same item can never drift apart."""
        if name == "cpu_threshold":
            return lambda now, context: self._over("cpu", value)
        if name == "memory_floor":
            return lambda now, context: self._under("memory_available_mb", value)
        if name == "presence":
            return lambda now, context: bool(self._presence(value))
        raise KeyError(name)  # unreachable — subscribe/ask validated the name

    def _presence(self, idle_threshold_s) -> bool | None:
        """Is someone at the box, by the caller's threshold? The tool's one rule over the owned
        raw sample; None when the host is unread (off Windows), which ask reads as not present."""
        from cairn.devices.system_rackmount.tools.presence import presence
        return presence.verdict(self._reading().get("presence") or {}, idle_threshold_s)["present"]

    def _over(self, metric: str, value) -> bool:
        """Is the OWNED reading of ``metric`` at/over ``value``? Samples inside the device; a
        None reading (metric unavailable on this host) is honestly NOT-over, never a fake fire."""
        reading = self._reading().get(metric)
        return reading is not None and reading >= value

    def _under(self, metric: str, value) -> bool:
        """Is the OWNED reading of ``metric`` BELOW ``value``? The floor direction. A None
        reading is honestly NOT-below — same rule as ``_over``: an unavailable metric never
        manufactures a crossing, in either direction."""
        reading = self._reading().get(metric)
        return reading is not None and reading < value

    def _reading(self) -> dict:
        """The device's own, unexported host data. The sampler is injectable so the predicate
        physics is provable without the real host."""
        return self._sampler()

    def subscription_probes(self) -> list[Probe]:
        """The live subscriptions as probes — what this device's shim fires on each pulse."""
        return [sub["probe"] for sub in self._subs.values()]

    # --- the sleep: the host health check (ticket 52c245af0adc) -------------

    def declared_verbs(self) -> dict:
        """The base verbs plus ``sleep``: declaring it is what puts this device on the
        sleep rotation (the roster reads the announced menu)."""
        return {**super().declared_verbs(), SLEEP_VERB: self._handle_sleep}

    def _handle_sleep(self, envelope: dict) -> dict:
        """The verb door: run the check, answer the token if the envelope carries one, and
        return the steps. The result never carries the token key (the shim posts it back to
        the sender as a reply, which the rotation must not read as an answer)."""
        return self._sleep_and_answer(envelope.get("body") or {})

    def receive(self, envelope: dict) -> dict:
        """The rotation's hand is verb-less, so it lands here: a body carrying the token runs
        the sleep and answers it; any other mail takes the base path."""
        reply = super().receive(envelope)
        body = envelope.get("body")
        if isinstance(body, dict) and TOKEN_KEY in body:
            return {**reply, "sleep": self._sleep_and_answer(body)}
        return reply

    def _sleep_and_answer(self, body: dict) -> dict:
        result = self.sleep()
        token = body.get(TOKEN_KEY)
        if token is not None and self._bus is not None:
            self._bus.post(sender=self.device_id, to=ROTATION, channel="personal",
                           verb=ANSWER_VERB, why="sleep token answered",
                           body={TOKEN_KEY: token, "device": self.device_id, "answer": result})
        return result

    def sleep(self) -> dict:
        """The host health check, in order: cleanup, update, reboot, host-seam. Each step
        returns its result; a step that is red, or that raises, raises ONE trouble named
        ``sleep-health:<step>:<host>`` (Law 7) and the next step still runs, so the token
        is answered whatever happened."""
        host = self._safe_hostname()
        steps = []
        for name, run in (("cleanup", self._step_cleanup), ("update", self._step_update),
                          ("reboot", self._step_reboot), ("host-seam", self._step_host_seam)):
            identity = f"sleep-health:{name}:{host}"
            try:
                step = run(identity)
            except Exception as exc:  # noqa: BLE001 — a raising step is a result, never a stall
                error = f"{type(exc).__name__}: {exc}"
                self.raise_trouble(identity, why=f"the sleep's {name} step raised: {error}",
                                   detail={"traceback": traceback.format_exc()[-2000:]})
                step = {"result": "raised", "error": error}
            steps.append({"step": name, **step})
        return {"host": host, "at": self._clock().isoformat(), "steps": steps}

    def _safe_hostname(self) -> str:
        try:
            return self._host.hostname()
        except Exception:  # noqa: BLE001
            return "unknown-host"

    def _step_cleanup(self, identity: str) -> dict:
        return {"result": "stub", "why": "cleanup waits on ticket d87f262cbb99's sweep door"}

    def _step_update(self, identity: str) -> dict:
        """The daily update run's record: the last Finished line is within 26 h and reads
        SUCCESS, else red. No record at all is unmeasured, never a fault (Windows keeps none)."""
        text = self._host.update_log()
        if text is None:
            return {"result": "unmeasured", "why": "this box keeps no update log"}
        found = _FINISHED.findall(text)
        if not found:
            why = "the update log has no Finished line: the run never completed"
        else:
            stamp, overall = found[-1]
            age = self._clock() - datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
            if overall.upper() == "SUCCESS" and age <= UPDATE_MAX_AGE:
                return {"result": "green", "finished": stamp}
            why = (f"the last update run finished {stamp} ({age} ago) with overall "
                   f"{overall}: needs SUCCESS within {UPDATE_MAX_AGE}")
        self.raise_trouble(identity, why=why, detail={"tail": text[-1000:]})
        return {"result": "red", "why": why}

    def _step_reboot(self, identity: str) -> dict:
        """Reboot only when the host asks for one AND nobody is at the box AND, when wired to a
        bus, cc answers clear (ticket 31c2f45d714d): the first such sleep posts reboot_pending
        and writes the notice, every such sleep asks cc reboot_readiness, and only clear=true
        reboots. No reboot door is a trouble, never a silent skip."""
        if not self._host.reboot_required():
            return {"result": "not required"}
        if self._rebooter is None:
            why = "reboot required, no door: sudo_relay publishes no reboot interface"
            self.raise_trouble(identity, why=why, detail={"flag": REBOOT_FLAG})
            return {"result": "red", "why": why}
        if self._bus is None:
            if self._presence(IDLE_THRESHOLD_S):
                return {"result": "deferred: someone is at the box"}
            return self._reboot(identity)
        host = self._safe_hostname()
        notice = self._read_notice()
        standing = notice is not None
        if not standing:
            notice = self._announce(host)
        if self._presence(IDLE_THRESHOLD_S):
            return {"result": "deferred: someone is at the box"}
        answer = self._readiness()
        if answer is None:
            why = "cc did not answer reboot_readiness: not rebooting"
            self.raise_trouble(f"sleep-health:reboot-unanswered:{host}", why=why,
                               detail={"timeout_s": READINESS_TIMEOUT_S})
            return {"result": "unanswered", "why": why}
        if answer.get("clear") is True:
            return self._reboot(identity)
        sessions = answer.get("sessions") or {}
        waiting = sorted(n for n, st in sessions.items() if st not in _CLEAR_STATES)
        if standing and not notice.get("blocked_raised"):
            self.raise_trouble(f"sleep-health:reboot-blocked:{host}",
                               why=f"reboot pending since {notice.get('at')}, cc still not "
                                   f"clear; sessions neither ready nor idle: "
                                   f"{', '.join(waiting) or 'none named'}",
                               detail={"sessions": sessions, "notice": notice})
            self._write_notice({**notice, "blocked_raised": True})
        return {"result": f"waiting on cc: {', '.join(waiting) or 'not clear'}",
                "sessions": sessions}

    def _reboot(self, identity: str) -> dict:
        host = self._safe_hostname()
        try:
            self._rebooter()
        except NoLocalSession as exc:
            self.raise_trouble(f"sleep-health:reboot-no-session:{host}", why=str(exc))
            return {"result": "no session", "why": str(exc)}
        return {"result": "rebooting"}

    def _notice_path(self) -> Path:
        if self._notice_dir is not None:
            return Path(self._notice_dir) / NOTICE_FILE
        from cairn.tools.base.address import instance_path
        return instance_path(self._device_id, 0) / NOTICE_FILE

    def _read_notice(self) -> dict | None:
        import json
        try:
            doc = json.loads(self._notice_path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        return doc if isinstance(doc, dict) else None

    def _write_notice(self, doc: dict) -> None:
        import json
        path = self._notice_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc), encoding="utf-8")

    def _announce(self, host: str) -> dict:
        """One reboot_pending to cc per notice; the notice file is what marks it out."""
        reason = f"the host reports a reboot is required ({REBOOT_FLAG})"
        self._bus.post(sender=self.device_id, to=CC, channel="personal", verb=PENDING_VERB,
                       why="this host needs a reboot", body={"host": host, "reason": reason})
        notice = {"at": self._clock().isoformat(), "host": host}
        self._write_notice(notice)
        return notice

    def _readiness(self) -> dict | None:
        """cc's reboot_readiness body, or None when nothing answered (timeout, no bus
        listening, no receiver, or a body without a clear verdict)."""
        try:
            reply = self._bus.request(sender=self.device_id, to=CC, verb=READINESS_VERB,
                                      why="may this host reboot now?", body={},
                                      timeout=READINESS_TIMEOUT_S)
        except OSError:   # TimeoutError, FileNotFoundError, ConnectionRefusedError
            return None
        body = reply.get("body") if isinstance(reply, dict) else None
        if not isinstance(body, dict) or not isinstance(body.get("clear"), bool):
            return None
        return body

    def after_boot(self) -> dict | None:
        """The first pulse after a boot later than the notice: post reboot_done to cc and drop
        the notice (ticket 31c2f45d714d, outcome 4). No notice, no bus or no boot reading:
        nothing."""
        if self._bus is None:
            return None
        notice = self._read_notice()
        if notice is None:
            return None
        booted = self._host.boot_time()
        try:
            at = datetime.fromisoformat(notice.get("at") or "")
        except ValueError:
            at = None
        if booted is None or at is None or booted <= at:
            return None
        host = self._safe_hostname()
        self._bus.post(sender=self.device_id, to=CC, channel="personal", verb=DONE_VERB,
                       why="this host rebooted", body={"host": host})
        self._notice_path().unlink(missing_ok=True)
        return {"host": host, "booted": booted.isoformat()}

    def _step_host_seam(self, identity: str) -> dict:
        """Every host-seam intention's verify, re-measured and sealed through the tester's
        CLI; each red raises a trouble naming its intention."""
        from cairn.tools.base.address import ROOTS
        import json
        folder = Path(self._commons or ROOTS["commons"]) / "intentions-not-beside-code"
        seams = []
        for path in sorted(folder.glob("*.json")):
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if doc.get("node_class") == "host-seam" and (doc.get("verify") or {}).get("command"):
                seams.append(path)
        red = []
        for path in seams:
            rc = self._runner([_cairn_cli(), "test", "--host-seam", str(path), "--seal"])
            if rc != 0:
                red.append(str(path))
                self.raise_trouble(identity, why=f"host-seam verify red: {path.name} (rc {rc})",
                                   detail={"intention": str(path), "rc": rc})
        return {"result": "red" if red else "green", "ran": len(seams), "red": red}

    # --- Form v0 #2 surface -------------------------------------------------

    def intention(self) -> dict:
        return {
            "what": "The system device — owner of the host's resource predicates (CPU, memory, "
            "disk). It advertises the threshold probes it can serve, and answers on two doors: "
            "it pokes a subscriber when their line is crossed, and it answers an asker whether "
            "their line is crossed right now — evaluating the predicate locally in both cases, "
            "so the host's raw metrics never leave the device.",
            "why": "So any device can get a trigger on a host resource WITHOUT the host's data "
            "being exported and without coupling to the OS (Law 6): the reading stays home, only "
            "the wake-up crosses the bus. This is 'abstract host services device-independently' "
            "made concrete — and it is NOT a central scheduler (that was the goof); scheduling is "
            "the universal heartbeat + shim + probe mechanism.",
        }

    def state(self) -> dict:
        return {
            # Subscriptions WITHOUT the reading — who is waiting on which line, never the metric.
            "subscriptions": [
                {"id": sid, "name": s["name"], "value": s["value"], "to": s["address"]}
                for sid, s in self._subs.items()
            ],
            "advertised": sorted(self.ADVERTISED),
        }

    def settings(self) -> dict:
        return {
            "advertises": self.advertises(),
            "evaluation": "LOCAL — a threshold predicate reads the host metric INSIDE this device "
            "(Law 6); only the poke crosses the bus, never the reading",
            "doors": "TWO, one predicate: subscribe (poke me when your line is crossed) and ask "
            "(is my line crossed right now?). Both return a VERDICT; neither returns a reading. "
            "A raw-number introspection door is named and NOT built — no consumer yet",
            "sampler": "dependency-free /proc: CPU as the RUNNABLE count over cores (instantaneous "
            "— the decaying load average it replaced lagged a real load change by ~60s, measured), "
            "memory as MemAvailable. disk is a filed edge — the predicate physics is proven by "
            "injection, not by the host",
            "not": "NOT a central scheduler and NOT a service registry — the interval/date/"
            "quantity/state enum was deleted; a trigger is any predicate (cairn/tools/base/probe.py)",
        }


class SystemRackmountShim(BaseShim):
    """The system device's shim — always on, subscribed to the heartbeat. On each pulse it fires
    the device's live subscription-probes (each sampling the device's own reading, Law 6) and
    pokes the subscribers whose line is crossed, onto the bus. This is where the system device's
    'scheduling' actually happens: not in a bespoke scheduler, but in the universal shim-fires-
    probes-on-the-beat mechanism every device shares."""

    def __init__(self, device: SystemRackmountDevice | None = None, bus=None) -> None:
        """``device`` is left out when the bus builds this shim from ``shim.py`` with ``bus=``
        alone, which is how a ground-loop pulse first holds it (ticket 267cdaed07d4); the shim
        then builds its own device, instance 0, reading this box."""
        super().__init__(bus=bus)
        if device is None:
            device = SystemRackmountDevice(bus=bus)
        self._sysdev = device
        if device._bus is None:   # the sleep answers its token over the shim's own bus
            device._bus = bus

    @property
    def device_id(self) -> str:
        return self._sysdev.device_id

    def probes(self) -> list[Probe]:
        return self._sysdev.subscription_probes()

    def on_pulse(self, now, context: dict | None = None) -> dict:
        """Each pulse first closes a reboot that happened (reboot_done, ticket 31c2f45d714d),
        then fires the probes. A failure there is a trouble, never a lost pulse."""
        try:
            self._sysdev.after_boot()
        except Exception as exc:  # noqa: BLE001 — the probes still fire
            self._sysdev.raise_trouble(
                f"sleep-health:reboot:{self._sysdev._safe_hostname()}",
                why=f"closing the reboot notice raised: {type(exc).__name__}: {exc}",
                detail={"traceback": traceback.format_exc()[-2000:]})
        return super().on_pulse(now, context)

    def _start_device(self):
        """The device is held in-process from construction, so starting it hands it over.
        Without this, BaseShim's loud default refused, which silently dropped the verb menu
        at wiring (``_announce_menu`` swallows it) and kept this device off the sleep roster
        (ticket 52c245af0adc, measured)."""
        return self._sysdev
