"""cairn/device.py — the cairn system device.

The top-level device. Its machines (ground_loop, harbor_master, bus) are the
system's own infrastructure. BaseDevice.receive() records inbound mail to a
DataRecorder for later evaluation.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from datetime import datetime, timezone

from cairn.tools.base.device import BaseDevice


def beat_pane_data(home=None, now=None) -> dict:
    """The heartbeat's page: the ground loop's lock (``up``) and its beat record, read at request
    time through the loop's two public faces, ``guard.held`` and ``heartbeat.read_record`` —
    rendered, never derived. The ground loop has no shim and no verbs of its own (outline 5.6.3,
    5.6.5); a machine's panel is reached through its host device (2.3.8.5), so this is the cairn
    device's (ticket 229ee25ff6f0)."""
    from cairn.devices.cairn.machines.ground_loop import guard
    from cairn.devices.cairn.machines.ground_loop.heartbeat import default_home, read_record
    home = home if home is not None else default_home()
    now = now if now is not None else datetime.now(timezone.utc).astimezone()
    return {
        "reports": "the resident singleton's lock and beat record (instance 0), read from disk "
        "at request time — whatever process serves this page",
        "up": guard.held(home),
        **read_record(home, now),
    }


class CairnDevice(BaseDevice):

    def __init__(self, bus=None, roots=None, roster_root=None, metrics_table=None) -> None:
        super().__init__()
        self._device_id = "cairn"
        # Where the sleep cycle's standing state and roster are read (ticket bf146e9e3967,
        # D4/D7): None live, a fixture's roots and roster folder under a proof.
        self._roots = roots
        self._roster_root = roster_root
        # The one metrics table (ticket 3721d82be75c, outline 17.27, 5.3.6): None live, a scratch
        # table under a proof.
        self._metrics_table = metrics_table
        # INJECTED, never imported (ticket 9579a6f9cec6). This device held a
        # ``TroubleDevice()`` until 2026-09-07 and the isolation sieve was red about it
        # every run: no device may import another device (db_domain is the sole
        # exception). The shim that starts this device is the one thing that knows both
        # it and the bus, so the bus arrives from there — the same place every other
        # routing question for a device is answered (BaseShim's ruling, 2026-08-04).
        self._bus = bus
        # The asks this device has sent the tester and not yet heard answered: envelope id ->
        # {verb, tier}. An answer that refuses is raised by ``receive`` (ticket c811a8b1b8c7).
        self._asks: dict[str, dict] = {}
        self._asks_lock = threading.Lock()

    @property
    def device_id(self) -> str:
        return self._device_id

    def intention(self) -> dict:
        return {
            "what": "The cairn system device — top-level holder of ground_loop, "
                    "harbor_master, and bus; it carries the heartbeat's page.",
            "why": "Every device has a presence on the bus (Akien, 2026-08-11). "
                    "The system itself is a device and answers its own mail.",
        }

    def state(self) -> dict:
        return {}

    def settings(self) -> dict:
        from cairn.devices.cairn.machines.sleep_cycle import idle
        return {"idle_threshold_s": idle.IDLE_THRESHOLD_S,
                "idle_threshold_provenance": idle.IDLE_THRESHOLD_PROVENANCE,
                "sleep_clock": f"{idle.CLOCK_HOUR:02d}:00",
                "sleep_clock_provenance": idle.CLOCK_PROVENANCE}

    def declared_verbs(self) -> dict:
        """``sleep-token`` is a device's answer to the hand (ticket bf146e9e3967, D2(d));
        ``sleep-cycle`` is the operator's face on the rotation: mint or show; ``away`` holds
        Akien's declared absence, inside which sleep is due at once (ticket 9b6b392ebcfe)."""
        return {**super().declared_verbs(),
                "sleep-token": self._handle_sleep_token,
                "sleep-cycle": self._handle_sleep_cycle,
                "away": self._handle_away,
                "metrics": self._handle_metrics,
                "beat": self._handle_beat,
                "ask-tester-reseal-yellow": self._handle_ask_reseal_yellow,
                "ask-tester-run-every-proof": self._handle_ask_run_every_proof,
                "ask-tester-weekly-run": self._handle_ask_weekly_run,
                "sleep-check": self._handle_sleep_check}

    # --- the test tiers on Cairn's list (ticket c811a8b1b8c7, outline 9.4.2.3.7, 5.9) ---------

    TESTER = "tester"

    def _handle_ask_run_every_proof(self, envelope: dict) -> dict:
        """The daily tier (9.4.2.3.7.2, ticket 5f010cd07eae): ask the tester for every proof. The
        entry ``test-tier-daily`` (daily@23:00) in this instance's schedule.json pokes it. It
        used to ride sleep's mint; sleep fired on its own overrides and the hourly's lock, so the
        daily has its own clock now and sleep asks the tester nothing."""
        return self._ask_tester("run-every-proof", "daily", envelope)

    def _handle_ask_reseal_yellow(self, envelope: dict) -> dict:
        """Reseal yellow, on demand: ask the tester to reseal yellow. Cairn asks; the tester runs.
        No list entry pokes it since ticket 5f010cd07eae took the hourly off the list (it never
        finished inside its hour); the verb stays for a hand that wants it.

        ONE TIER PER SLOT (ticket 7f744cd1da4b). The daily and the hourly share the tester's one
        tier lock, so on 2026-12-14 00:00 the hourly took it and the daily was refused. Sleep is
        served first now (schedule.json order), and while a daily ask is still in flight in this
        process the hourly yields and asks nothing: the daily's set (every proof) holds every
        yellow, so the yielded hourly loses no reseal.

        AN HOURLY YIELDS TO AN HOURLY TOO (ticket 9091a747be36). Measured 2026-12-19: a 13:00
        reseal-yellow ran over 4 h and the hourly asked again at 14:00-17:00; the asks stacked in
        the bus behind the run, to run back-to-back. Any open tier ask, daily or hourly, is
        yielded to; the next run reseals every yellow, so a yielded hourly loses nothing. An ask
        open past the stale bound is dropped first, loudly (``_drop_stale_asks``)."""
        self._drop_stale_asks()
        with self._asks_lock:
            open_tiers = [(k, a.get("tier")) for k, a in self._asks.items()
                          if a.get("tier") in ("daily", "hourly")]
        running, tier = next(((k, t) for k, t in open_tiers if t == "daily"),
                             open_tiers[0] if open_tiers else (None, None))
        if running is not None:
            body = (envelope or {}).get("body") or {}
            self.emit("hourly_yielded", pointer=running,
                      values={"slot": body.get("slot"), "to_tier": tier})
            return {"asked": None, "tier": "hourly", "to": self.TESTER,
                    "scheduled": body.get("scheduled"), "slot": body.get("slot"),
                    "outcome": "yielded", f"to_{tier}": running}
        return self._ask_tester("reseal-yellow", "hourly", envelope)

    # An open tier ask older than this is taken for lost (ticket 9091a747be36). Measured
    # 2026-12-19: two hourly asks were delivered to a bus that was then replaced, and their
    # answers never came, so they would have stood open for good. CC's hypothesis (outline
    # 0.6.1): 12 h, above the longest measured tier run (the daily, about 9 h on 2026-12-19).
    TIER_ASK_STALE_S = 12 * 3600.0
    TIER_ASK_STALE_ENV = "CAIRN_TIER_ASK_STALE_S"

    def _tier_ask_stale_s(self) -> float:
        raw = os.environ.get(self.TIER_ASK_STALE_ENV)
        try:
            return float(raw) if raw else self.TIER_ASK_STALE_S
        except ValueError:
            return self.TIER_ASK_STALE_S

    def _drop_stale_asks(self) -> None:
        """Take every tier ask open past the stale bound out of the book, one trouble each
        (Law 7: a lost answer is said, never silently forgotten)."""
        bound = self._tier_ask_stale_s()
        now = time.monotonic()
        with self._asks_lock:
            stale = [(k, a) for k, a in self._asks.items()
                     if now - a.get("opened", now) > bound]
            for k, _a in stale:
                self._asks.pop(k, None)
        for k, a in stale:
            self.raise_trouble(
                f"tester-{a.get('tier')}-ask-stood-unanswered-past-its-bound",
                why=f"Cairn asked the tester for {a.get('verb')} ({a.get('tier')} tier) and no "
                    f"answer came within {bound:.0f}s; the ask is taken for lost and no longer "
                    f"holds the hourly off (ticket 9091a747be36)",
                detail={"verb": a.get("verb"), "tier": a.get("tier"), "envelope": k,
                        "bound_s": bound})

    def _handle_ask_weekly_run(self, envelope: dict) -> dict:
        """The weekly tier (9.4.2.3.7.4): ask the tester for its weekly run."""
        return self._ask_tester("weekly-run", "weekly", envelope)

    def _ask_tester(self, verb: str, tier: str, envelope: dict | None = None) -> dict:
        """Send ``verb`` to the tester ONCE and return at once: the post rides a one-shot thread.

        WHY A THREAD. ``bus.post`` runs the addressee's delivery inline, in the poster's thread, and
        the tester's tier verbs run for minutes to hours; a scheduled poke arrives on this device's
        own pulse, so an inline ask would hold Cairn's pulse for the tester's whole run. The thread
        is started, and this returns once it is about to post, so the ask has left before any later
        step (the sleep token's first hand) runs.

        THE ANSWER IS LOUD WHEN IT IS NOT A RUN (outcome 3). A bounce comes back to the shim's
        ``handle_bounce``, which raises; a reply that refuses reaches ``receive`` below, which
        raises; a post that throws is raised here. The result says ``asked``, never done."""
        body = (envelope or {}).get("body") or {}
        ask_id = uuid.uuid4().hex
        record = {"asked": verb, "tier": tier, "to": self.TESTER, "envelope": ask_id,
                  "scheduled": body.get("scheduled"), "slot": body.get("slot")}
        if self._bus is None:
            self.raise_trouble(f"cairn-cannot-ask-the-tester-for-{verb}",
                               why=f"the {tier} tier was due and this device holds no bus to ask on",
                               detail=record)
            return {**record, "outcome": "unwired"}
        with self._asks_lock:
            self._asks[ask_id] = {"verb": verb, "tier": tier, "opened": time.monotonic()}
        leaving = threading.Event()

        def _post() -> None:
            leaving.set()
            try:
                self._bus.post(sender=self.device_id, to=self.TESTER, channel="personal",
                               verb=verb, body={"tier": tier, "asked_by": self.device_id},
                               why=f"Cairn's list: the {tier} test tier is due (ticket c811a8b1b8c7)",
                               _id=ask_id)
            except Exception as exc:  # noqa: BLE001 — loud, never silent (Law 7)
                with self._asks_lock:
                    self._asks.pop(ask_id, None)
                self.raise_trouble(f"cairn-ask-to-tester-{verb}-failed",
                                   why=f"the {tier} ask could not be posted: {type(exc).__name__}: {exc}",
                                   detail=record)

        threading.Thread(target=_post, name=f"cairn-ask-{verb}", daemon=True).start()
        leaving.wait(5)
        self.emit("tester_asked", pointer=ask_id, values={"verb": verb, "tier": tier})
        return {**record, "outcome": "asked"}

    def receive(self, envelope: dict) -> dict:
        """Mail with no verb. A reply to one of this device's tester asks is read here: one that
        refuses (the tier lock is held, or the ask was not accepted) is raised as a trouble naming
        the tier, so a refused tier never reads as run (ticket c811a8b1b8c7, outcome 3). One that
        answers ``queued`` was accepted behind a run holding the tier lock: the ask stays open and
        closes on the run's result mail under the same reply_to (ticket 1ca434d1d73e)."""
        result = super().receive(envelope)
        reply_to = (envelope or {}).get("reply_to")
        body = (envelope or {}).get("body") or {}
        queued = bool(body.get("queued")) and "refused" not in body \
            and body.get("accepted") is not False
        with self._asks_lock:
            if not reply_to:
                ask = None
            elif queued:   # accepted behind a run holding the tier lock: the ask stays open
                ask = self._asks.get(reply_to)   # until the run's result mail (ticket 1ca434d1d73e)
            else:
                ask = self._asks.pop(reply_to, None)
        if ask is not None and queued:
            self.emit("tester_queued", pointer=reply_to,
                      values={"verb": ask["verb"], "tier": ask["tier"]})
        elif ask is not None:
            if "refused" in body or body.get("accepted") is False:
                self.raise_trouble(
                    f"tester-refused-the-{ask['tier']}-tier",
                    why=f"Cairn asked the tester for {ask['verb']} and it refused: "
                        f"{body.get('refused') or body.get('reason') or body}",
                    detail={"verb": ask["verb"], "tier": ask["tier"], "envelope": reply_to,
                            "answer": {k: v for k, v in body.items() if k != "stack"}})
            else:
                self.emit("tester_answered", pointer=reply_to,
                          values={"verb": ask["verb"], "tier": ask["tier"]})
        return result

    def _handle_sleep_check(self, envelope: dict) -> dict:
        """Sleep on Cairn's list (outline 5.3.3.1, 5.9.3.2): ask the sleep decision now. The
        decision (``idle.pulse``) keeps the 23:00 clock and its quiet and away overrides (5.3.3.4);
        when it is due it mints through this device's own ``sleep-cycle`` handler, never a bus
        of its own, so Cairn's own sleep runs before the hand."""
        from cairn.devices.cairn.machines.sleep_cycle import idle
        record = idle.pulse(roots=self._roots,
                            ask=lambda: self._handle_sleep_cycle({"body": {"act": "mint"}}))
        return {"due": record["due"], "why": record["why"], "minted": record["minted"]}

    def _handle_beat(self, envelope: dict) -> dict:
        """The heartbeat's page over the bus: a ``beat`` ask answered from the ground loop's lock
        and record (ticket 229ee25ff6f0). The answer leaves a breadcrumb on this device's own
        trail (emit, never the bus)."""
        data = beat_pane_data()
        self.emit("beat_answered", pointer=(envelope or {}).get("id"))
        return data

    def _handle_metrics(self, envelope: dict) -> dict:
        """Fill the metrics table from every holder's recorder, then answer the rows matching
        the body's name / source / since / until (ticket 3721d82be75c, outline 17.27.3); with
        ``totals`` true, answer one count and sum per name instead (ticket f4dbcea5a117)."""
        from cairn.devices.cairn import metrics
        body = envelope.get("body") or {}
        table = self._metrics_table or metrics.TABLE
        kw = {"name": body.get("name"), "source": body.get("source"), "since": body.get("since"),
              "until": body.get("until"), "roots": self._roots}
        if body.get("totals"):   # one count and sum per name (and per info[by]), ticket f4dbcea5a117
            return metrics.totals(table, by=body.get("by"), **kw)
        return metrics.report(table, **kw)

    def _handle_away(self, envelope: dict) -> dict:
        from cairn.devices.cairn.machines.sleep_cycle import idle
        body = envelope.get("body") or {}
        act = body.get("act")
        if act == "set":
            try:
                return {"away": idle.set_away(body.get("start"), body.get("end"),
                                              body.get("why") or "", roots=self._roots)}
            except ValueError as exc:
                return {"accepted": False, "reason": str(exc)}
        if act == "show":
            return {"away": idle.read_away(self._roots)}
        if act == "clear":
            return {"cleared": idle.clear_away(self._roots)}
        return {"accepted": False, "reason": f"away takes act set|show|clear, got {act!r}"}

    def _handle_sleep_token(self, envelope: dict) -> dict:
        from cairn.devices.cairn.machines.sleep_cycle import token
        result = token.receive_answer(self._bus, envelope.get("body") or {}, roots=self._roots)
        if not result.get("accepted"):
            # Loud, not silent (Law 7): a stale or out-of-turn answer is the one thing a
            # rotation can get wrong without anyone noticing.
            self.emit("sleep_token_refused", pointer=str(result.get("device")), values=dict(result))
        return result

    def _handle_sleep_cycle(self, envelope: dict) -> dict:
        from cairn.devices.cairn.machines.sleep_cycle import token
        act = (envelope.get("body") or {}).get("act")
        if act == "mint":
            # Cairn runs its own sleep first, then hands the token round the rack (outline
            # 5.3.3.1, ticket 4de7baf7e255): the sweep precedes the first hand.
            logs = self._forget_logs()
            # The daily tier no longer rides sleep: it is its own entry, test-tier-daily at 23:00
            # (outline 9.4.2.3.7.2; ticket 5f010cd07eae).
            cycle = token.mint(self._bus, roots=self._roots, roster_root=self._roster_root)
            return {"cycle": cycle, "logs": logs}
        if act == "show":
            return {"cycle": token.standing(self._roots)}
        return {"accepted": False, "reason": f"sleep-cycle takes act mint|show, got {act!r}"}

    def _forget_logs(self) -> dict:
        """The cairn device's own sleep work: forget the logs tree past 30 days (ticket
        ff881672ac57; Akien, open-9d9c0b1ac3a9: "cairn device's sleep cycle should be where that
        cleanup happens"). Run when this device MINTS a rotation, before token.mint hands to the
        first device: Cairn sleeps first, then hands on (outline 5.3.3.1, ticket 4de7baf7e255).
        The counts ride the verb's result and land on this device's own trail."""
        from cairn.devices.cairn.logs_sweep import sweep_logs
        counts = sweep_logs(older_than_days=30, roots=self._roots)
        self.emit("logs_swept", values=counts)
        return counts

    def declared_panes(self) -> list[dict]:
        return [
            {
                "kind": "trouble",
                "label": "troubles",
                "handler": self._trouble_pane_data,
            },
            {
                "kind": "beat",
                "label": "Heartbeat",
                "handler": beat_pane_data,
            },
        ]

    def _trouble_pane_data(self) -> list[dict]:
        """The live troubles, read as files through the tool trouble publishes (ticket
        ee04bb869795; Akien 2026-10-18: "TROUBLE TICKETS ARE A FILE ARTIFACT IN THE LOGGING
        TREE"). It asked verb ``live`` over the bus until then, and every reply stood as a bus
        row. Which rows are live is still trouble's: the tool reads the top of its store.

        RAISES rather than returning empty when the store is absent, and that is the whole
        point: ``BaseShim.active_page`` renders a raising handler as an ABSENT pane carrying
        the reason, where an empty list would render as the NORMAL OPERATING STATE. Those two
        must never look alike (Law 7)."""
        from cairn.devices.trouble.tools.store import store
        return [
            {
                "id": t.get("id", "?"),
                "standing": t.get("standing", "?"),
                "why": t.get("why", ""),
                "count": t.get("count", 0),
                "first_seen": t.get("first_seen", ""),
                "last_seen": t.get("last_seen", ""),
            }
            for t in store.live(self._roots)
        ]
