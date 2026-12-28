"""CodeMother's CLEARANCE gate on her bus face — a ticket asks it to queue its fileref.

Outline 3.3.4.3 and 9.6 (Akien 2026-11-10, Q#80/Q#81): a ticket crosses a gate by asking that
gate to queue it, sending only its fileref: ``devices/codemother/0/machines/clearance/queueme
<fileref>``. The gate instantiates the ticket on its own side (``Ticket.at``), and that
instance processes the pass. ``cross`` left with the harbor's ``clear`` (9.4.1.5); this is
where the crossing is asked now.

WHAT THE GATE DERIVES, AND FROM WHAT. The fileref is the only input, so everything else is
read off the ticket and the disk, never taken from the asker:

  - the TARGET is the next step of the ticket's workflow after its cursor;
  - PROVEN_BY is, into PROVED, every proof the ticket's crossings named since its latest
    BUILDME (``crossings.proven_by_since_buildme``, the one rule hollow, proof_coverage and
    this gate read); toward any other step, every ``proofs/*.py`` whose ``PROVES`` names the
    ticket (``proof_coverage.declared``) — the proof declares what it proves, so no hand has
    to name it;
  - the JOURNAL is the owning intention's directory (Law 5: intent, state and proofs share
    an address).

THE GATE DECIDES NOTHING. ``clearance.clear`` decides (authority, proven-space, room,
retirement, coverage, rules and truth), and the gate hands it to the ticket as the door its
pass crosses through (``Ticket.passed(cross=...)``), so the crossing is journaled once. The
crossing is the ticket's own act (outline 9.6), so its HAND is the asker's: the envelope's sender
crosses whenever the boat's owning intention admits it (``hand_of``), and codemother, the holder,
crosses otherwise (ticket f76d01d3170c — a boat only CC may move could not cross when CC asked).
``clear`` still judges that hand against the owner, so the choice never widens authority. The
sender rides into the journal as ``asked_by`` either way. A refusal comes back as data carrying the exception's class name (Law 7); a
failure after the crossing stood is said as one, never as a refusal, because the boat moved.

A CROSSING ANSWERS LATER, OFF HER REQUEST THREAD (ticket 7c4138f7fa33, as e4714e460e32 did for the
chart stages). The shim holds one lock per device while a verb runs, and a crossing's records
commit under the pre-commit reseal: measured 2026-11-24, b03dce633aa8's PROVEME commit ran 7m56s
inside ``queueme`` while the asker timed out at 120 s and a hollow's ask to codemother at 300 s.
A ``deferred`` gate (the one the shim builds) checks the fileref, queues the envelope on the
gate's one FIFO and returns None, so the shim posts nothing and lets go. One worker per process
runs the crossing (``_run``, the body unchanged) and posts the dict it returns to the asker with
``reply_to`` set to the asking envelope's id, which is the reply the asker's ``request`` is
reading for. One FIFO and one worker per PROCESS, not per gate object, because her device builds
its gates afresh at each lookup: two crossings for one ticket run in the order sent, and two
commits never race for one index. A gate built without ``deferred`` answers in the call, as before.

Imports no device (RULE 1).
"""

from __future__ import annotations

import functools
import json
import os
import sys
import tempfile
import queue
import threading
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.system_word import fold

HOLDER = "codemother"
VERB = "queueme"
DOOR = "clearance"
_REPO = Path(__file__).resolve().parents[5]
_COMMONS = _REPO.parent / "CairnCommons"
_SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv"}

# the gate's one FIFO and the one worker draining it, for this process
_QUEUES: dict[str, queue.Queue] = {}
_WORKERS: dict[str, threading.Thread] = {}
_START = threading.Lock()
# park files already put back on the FIFO and not yet settled, for this process
_PARKED: set[str] = set()


def journal_of(ticket, *, roots=None) -> dict:
    """``{history_path, state_path}`` of the component that owns ``ticket``, or ValueError.

    The owning intention resolves under the repo, then the commons, then as an absolute path —
    ``roots`` (``{repo, commons, ...}``) for a proof's scratch world, None for the live one. Read
    by this gate's crossing and by every chart-stage gate's fail (``chart_gate``)."""
    repo, commons = ((Path(roots["repo"]), Path(roots["commons"])) if roots is not None
                     else (_REPO, _COMMONS))
    owning = ticket.doc().get("owning_intention") or ""
    if not owning:
        raise ValueError(f"ticket {ticket.id} names no owning_intention, so the component "
                         "whose journal the crossing writes is unknown")
    comp = next((r / owning for r in (repo, commons) if (r / owning).is_file()), None)
    if comp is None and Path(owning).is_absolute() and Path(owning).is_file():
        comp = Path(owning)
    if comp is None:
        raise ValueError(f"ticket {ticket.id}'s owning_intention {owning!r} resolves under "
                         f"neither {repo} nor {commons}")
    return {"history_path": str(comp.parent / "history.json"),
            "state_path": str(comp.parent / "state.json")}


class _StaleTee(DiagnosticBase):
    """sys.stderr while one crossing runs: forwards every write, keeps its own thread's STALE lines.

    THE RELAY REACHES THE ASKER (ticket 1baf6ab62b2c). ``commit_crossing_records`` relays its
    reseal's STALE lines on stderr as ``crossing records: STALE ...`` (ticket b8a2d32421ee), but
    at ``cairn codemother cross`` that commit runs in the bus process, whose stderr is
    ~/.cairn/logs/bus.log, which no surface reads (measured 2026-12-27). So the gate keeps the
    lines and answers them in ``reply['stale']``. It judges nothing and swallows nothing: every
    write reaches the stream that stood before. Only writes from the thread that entered the
    crossing are kept, so a line another thread writes meanwhile can neither enter this reply nor
    be lost. It reaches DiagnosticBase like every class with code (ticket 339a45cee6a1); the
    stream is bound first, so ``__getattr__``'s delegation never reads an unset ``_stream``.
    """

    _PREFIX = "crossing records: "

    def __init__(self, stream) -> None:
        self._stream = stream
        super().__init__()
        self._thread = threading.get_ident()
        self._partial = ""
        self.stale: list[str] = []

    def write(self, text):
        if threading.get_ident() == self._thread:
            self._partial += text
            *lines, self._partial = self._partial.split("\n")
            for line in lines:
                self._keep(line)
        return self._stream.write(text)

    def _keep(self, line: str) -> None:
        line = line.strip()
        if line.startswith(self._PREFIX + "STALE"):
            self.stale.append(line[len(self._PREFIX):])

    def done(self) -> list[str]:
        if self._partial:
            self._keep(self._partial)
            self._partial = ""
        return self.stale

    def flush(self) -> None:
        self._stream.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)


class ClearanceGate(DiagnosticBase):
    """The gate a ticket's crossing asks.

    ``roots`` is ``{repo, commons, instance}`` — a proof's scratch world — or None for the live
    one. The device constructs it with none, so a bus caller cannot choose the evidence.
    ``deferred`` queues the crossing on the gate's worker and answers by ``reply_to``; the shim
    builds it so, and a gate built without it answers in the call."""

    def __init__(self, *, participant=None, roots=None, deferred: bool = False) -> None:
        super().__init__()
        if participant is None:
            from cairn.devices.codemother.machines.watchme.gate import Voice
            participant = Voice()
        self._participant = participant
        self._roots = roots
        self._deferred = deferred
        if roots is not None:
            self.set_diagnostic_roots(roots)

    def declared_verbs(self) -> dict:
        return {VERB: self.queueme}

    def _where(self) -> tuple[Path, Path, Path]:
        from cairn.tools.base import ticket_file
        if self._roots is not None:
            commons = Path(self._roots["commons"])
            return commons / "tickets", Path(self._roots["repo"]), commons
        return Path(ticket_file._TICKETS), _REPO, _COMMONS

    # --- what the gate reads off the ticket ---------------------------------

    def crossing_of(self, ticket) -> dict:
        """``{target, proven_by, history_path, state_path}`` for ``ticket``, or ValueError."""
        from cairn.tools.base.workflow_grammar import parse_workflow
        wf = parse_workflow(ticket.workflow)
        if wf.cursor + 1 >= len(wf.path):
            raise ValueError(f"ticket {ticket.id} stands at {wf.here}, the last step of its "
                             "workflow: there is no next step to cross to")
        target = wf.path[wf.cursor + 1]
        proven_by = (self.host_seam_proof(ticket) if fold(wf.node_class) == "host-seam"
                     else self.proven_by(ticket.id, target))
        return {"target": target, "proven_by": proven_by,
                "validation": self.validation_of(wf, proven_by),
                **journal_of(ticket, roots=self._roots)}

    def validation_of(self, wf, proven_by: list[str]) -> str | None:
        """The quorum VALIDATION a human-proved class's crossing out of PROVEME names, or None.

        The chokepoint's quorum seat reads ``emit(..., validation=<path>)`` (transitions.py
        ``_quorum_gate``); the asker sends only a fileref, so the gate derives it the way the
        seal derived it: beside the piece the crossings named (``validations_path_for_artifact``,
        ``<dir>/x.md`` -> ``<dir>/validations/x.json``). Measured 2026-11-12: concept-piece
        0682e51ab011, sealed by quorum, was refused at clearance because "the crossing names no
        validation". The first piece whose seal is on disk is named; the seat still reads the
        file and trusts nothing about it it did not read. Any other class or step: None."""
        if wf.here != "PROVEME":
            return None
        from cairn.tools.base import transitions
        if not transitions._is_human_proved(transitions.load_class_def(wf.node_class)):
            return None
        from cairn.tools.validation_store.validation_store import validations_path_for_artifact
        _, repo, commons = self._where()
        for one in proven_by:
            for piece in ([Path(one)] if Path(one).is_absolute() else [repo / one, commons / one]):
                seal = Path(validations_path_for_artifact(str(piece)))
                if seal.is_file():
                    return str(seal)
        return None

    def host_seam_proof(self, ticket) -> list[str]:
        """A HOST-SEAM'S PROOF IS ITS INTENTION'S VERIFY (ticket b5d439fd6608): the tester seals
        it box-local beside the intention (dfe6c1432fc8), and no ``proofs/*.py`` declares it, so
        ``declaring()`` finds nothing and the crossing named no proof at all. The gate names the
        ticket's owning intention, resolved where ``journal_of`` resolves it; rule 2's
        ``standing()`` reads this box's seal of it."""
        _, repo, commons = self._where()
        owning = ticket.doc().get("owning_intention") or ""
        for root in (repo, commons):
            if owning and (root / owning).is_file():
                return [str(root / owning)]
        return [owning] if owning and Path(owning).is_absolute() else []

    def proven_by(self, tid: str, target: str) -> list[str]:
        if target == "PROVED":
            from cairn.tools.base.crossings import proven_by_since_buildme
            from cairn.devices.codemother.machines.clearance import clearance
            # The live gate reads the crossing world the door reads (``clearance._crossing_roots``),
            # so the proofs it hands the door are derived from the journals the door checks.
            roots = self._roots if self._roots is not None else clearance._crossing_roots()
            named = proven_by_since_buildme(tid, roots)
            if named:
                return named
        return self.declaring(tid)

    def declaring(self, tid: str) -> list[str]:
        """Every ``proofs/*.py`` under the repo and the commons whose ``PROVES`` names ``tid``,
        repo-relative where it lies under the repo."""
        from cairn.tools.proof_coverage import declared
        _, repo, commons = self._where()
        out: list[str] = []
        for root in (repo, commons):
            if not root.is_dir():
                continue
            for here, dirs, files in os.walk(root):
                dirs[:] = sorted(d for d in dirs if d not in _SKIP)
                if Path(here).name != "proofs":
                    continue
                for name in sorted(files):
                    if not name.endswith(".py"):
                        continue
                    p = Path(here) / name
                    try:
                        if tid not in p.read_text(encoding="utf-8", errors="replace"):
                            continue
                    except OSError:
                        continue
                    if tid in declared(p):
                        out.append(p.relative_to(repo).as_posix() if root == repo else p.as_posix())  # ticket a4892e762b70
        return out

    def hand_of(self, tid: str, asked_by: str) -> str:
        """The hand the crossing is made with: ``asked_by`` when the boat's owner admits it,
        else the holder. An owner that cannot be read leaves the holder's hand, and ``clear``
        refuses the crossing in its own words."""
        from cairn.devices.codemother.machines.clearance import clearance
        tickets, repo, commons = self._where()
        try:
            owner = clearance.boat_owner_of(tid, tickets_dir=str(tickets), cairn_root=str(repo),
                                            commons_root=str(commons))
        except clearance.OwnerUnresolvable:
            return HOLDER
        # CASE FOLDED AT THE COMPARISON (ticket a738aabc7bf7): the hand a mouth measures is
        # lowercase (artifact.caller() reads 'cc', 'akien') and the charters spell 'CC', 'Akien'.
        # The hand returned is the owner's own spelling, so ``clear`` judges a hand gated_by holds
        # verbatim; two hands differing only by case leave the fold no choice, and the holder's.
        if not asked_by:
            return HOLDER
        matched = [h for h in owner.hands if isinstance(h, str) and h.casefold() == asked_by.casefold()]
        return matched[0] if len(matched) == 1 else HOLDER

    # --- the verb -----------------------------------------------------------

    def queueme(self, envelope: dict) -> dict | None:
        """Answer ``queueme <fileref>``. A deferred gate returns None once the envelope is queued
        and replies by ``reply_to`` when the crossing (and its records' commit) is done; a fileref
        it cannot read is refused now."""
        fileref = (envelope.get("body", {}) or {}).get("fileref")
        if not self._deferred or not isinstance(fileref, str) or not fileref:
            return self._run(envelope)
        self._enqueue(envelope)
        return None

    def _enqueue(self, envelope: dict) -> None:
        with _START:
            fifo = _QUEUES.setdefault(DOOR, queue.Queue())
            fifo.put((self, envelope))
            worker = _WORKERS.get(DOOR)
            if worker is None or not worker.is_alive():
                worker = _WORKERS[DOOR] = threading.Thread(
                    target=_work, args=(fifo,), daemon=True, name="codemother-clearance-gate")
                worker.start()

    def _settle(self, envelope: dict) -> None:
        """Run one queued crossing and reply to its asker, whatever the crossing does; then put
        back on the FIFO every parked BUILDME whose blockers have all reached PROVED."""
        try:
            got = self._run(envelope)
        except Exception as exc:  # the asker hears every failure; nothing dies silently
            got = {"accepted": False, "verb": VERB, "device": HOLDER, "door": DOOR,
                   "fileref": (envelope.get("body") or {}).get("fileref"),
                   "refusal": type(exc).__name__, "reason": str(exc)}
        self._reply(envelope, got)
        park = envelope.get("_park")
        if park:
            with _START:
                _PARKED.discard(park)
            if not got.get("queued"):
                Path(park).unlink(missing_ok=True)
        try:
            self._release_parks()
        except Exception as exc:  # noqa: BLE001 — the worker lives on; the failure is said
            print(f"clearance: releasing parked crossings failed: {type(exc).__name__}: {exc}",
                  file=sys.stderr)

    # --- parked BUILDMEs (ticket 6e39b0ae47eb) -------------------------------

    def _parked_dir(self) -> Path:
        """``<instance>/devices/codemother/0/machines/clearance/parked`` — instance-space, so a
        park outlives the process that wrote it."""
        from cairn.tools.base import address
        roots = {"instance": Path(self._roots["instance"])} if self._roots is not None else None
        return address.instance_path(HOLDER, 0, roots=roots) / "machines" / DOOR / "parked"

    def _park(self, envelope: dict, ticket, behind: list[str]) -> Path:
        d = self._parked_dir()
        d.mkdir(parents=True, exist_ok=True)
        from datetime import datetime, timezone
        doc = {"ticket": ticket.id, "fileref": ticket.fileref, "behind": behind,
               "sender": envelope.get("sender") or "", "envelope_id": envelope.get("id"),
               "parked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        path = d / f"{ticket.id}.json"
        fd, tmp = tempfile.mkstemp(dir=d, prefix=f".{ticket.id}.", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(doc, indent=2) + "\n")
        os.replace(tmp, path)
        return path

    def _release_parks(self) -> None:
        d = self._parked_dir()
        if not d.is_dir():
            return
        from cairn.tools.base import transitions
        tickets, repo, _ = self._where()
        for f in sorted(d.glob("*.json")):
            key = str(f)
            with _START:
                if key in _PARKED:
                    continue
            try:
                park = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            # The gate's own predicate, not a proxy for it (ticket bf56adba7e32): a park waits on
            # whatever red_first_in_the_way names NOW. A blocker's red-first sealing green, the
            # blocker DROPPED, or the blocker PROVED all empty it; waiting on PROVED alone held
            # 04545be8e035 behind 22ed27bf2fa8 after its block had cleared (measured 2026-12-26).
            tid = str(park.get("ticket") or "")
            waiting = {b["ticket"] for b in
                       transitions.red_first_in_the_way(tid, repo=repo, tickets_dir=tickets)}
            if waiting - set(self._cycle_peers(str(park.get("ticket") or ""), waiting)):
                continue
            with _START:
                if key in _PARKED:
                    continue
                _PARKED.add(key)
            self._enqueue({"id": park.get("envelope_id"), "sender": park.get("sender"),
                           "body": {"fileref": park.get("fileref") or park.get("ticket")},
                           "_park": key})

    def _cycle_peers(self, tid: str, blockers: set[str]) -> list[str]:
        """The blockers that sit on a red-first wait-cycle with ``tid`` (ticket c8ccb2a192e6): a
        blocker whose own in-the-way walk reaches ``tid`` back. Each peer waits on the other to reach
        PROVED, so no turn comes by waiting; measured 2026-12-16 with 83eb0e01ec78 and bf5bc0caa322.
        """
        if not tid or not blockers:
            return []
        from cairn.tools.base import transitions
        tickets_dir, repo, _ = self._where()
        ways: dict[str, set[str]] = {}

        def way(t: str) -> set[str]:
            if t not in ways:
                ways[t] = {b["ticket"] for b in
                           transitions.red_first_in_the_way(t, repo=repo, tickets_dir=tickets_dir)}
            return ways[t]

        peers = []
        for b in sorted(blockers):
            seen, todo = {b}, [b]
            while todo:
                nxt = way(todo.pop())
                if tid in nxt:
                    peers.append(b)
                    break
                todo.extend(n for n in nxt - seen)
                seen |= nxt
        return peers

    def _reply(self, envelope: dict, got: dict) -> None:
        sender = envelope.get("sender")
        if not sender or not envelope.get("id"):
            return
        from cairn.tools.base import testing_mark
        mark = testing_mark.mark_of(envelope.get("body") or {})
        if mark is not None and mark["kind"] == testing_mark.PERFORM and testing_mark.FIELD not in got:
            got = {**got, testing_mark.FIELD: mark}
        self._participant.post(to=sender, verb="", body=got, reply_to=envelope["id"],
                               why=f"{VERB} reply: the clearance gate ran {got.get('ticket')}")

    def _run(self, envelope: dict) -> dict:
        """The crossing itself: today's body, unchanged, answering the dict the asker reads."""
        def answer(accepted: bool, **more) -> dict:
            return {"accepted": accepted, "verb": VERB, "device": HOLDER, "door": DOOR, **more}

        body = envelope.get("body", {}) or {}
        asked_by = envelope.get("sender") or ""
        fileref = body.get("fileref")
        if not isinstance(fileref, str) or not fileref:
            return answer(False, reason="queueme needs a fileref: the ticket's plan path or id, "
                                        "and nothing else (outline 3.3.4.3)")
        tickets, _, _ = self._where()
        from cairn.machines.ticket.ticket import Ticket
        try:
            ticket = Ticket.at(fileref, tickets_dir=tickets, roots=self._roots)
            crossing = self.crossing_of(ticket)
        except (OSError, ValueError) as exc:
            return answer(False, fileref=fileref, reason=f"{type(exc).__name__}: {exc}")
        from cairn.devices.codemother.machines.clearance import clearance
        tid, target, proofs = ticket.id, crossing["target"], crossing["proven_by"]
        cycle: dict = {}
        if target == "BUILDME":
            # A BUILDME waits its turn behind another ticket's red-first (ticket 6e39b0ae47eb):
            # a busy gate queues, it does not refuse (outline 19.8).
            from cairn.tools.base import transitions
            tickets_dir, repo, _ = self._where()
            in_way = transitions.red_first_in_the_way(tid, repo=repo, tickets_dir=tickets_dir)
            # A blocker on the same wait-cycle is not in the way (ticket c8ccb2a192e6): each peer's
            # build greens its own red-first, and waiting would deadlock them.
            peers = self._cycle_peers(tid, {b["ticket"] for b in in_way})
            if peers:
                cycle = {"cycle_peers": peers}
                in_way = [b for b in in_way if b["ticket"] not in peers]
            if in_way:
                behind = sorted({b["ticket"] for b in in_way})
                park = self._park(envelope, ticket, behind)
                first = in_way[0]
                return answer(True, ticket=tid, fileref=ticket.fileref, target=target,
                              asked_by=asked_by, queued=True, behind=behind, park=str(park),
                              in_the_way=in_way,
                              reason=(f"waits for {', '.join(behind)} to reach PROVED; its "
                                      f"red-first proof {first['proof']} reds "
                                      f"{first['component']} at PROVED"))
        crossed: dict = {}

        def door(workflow, to, **kw):
            if crossing.get("validation"):
                kw["validation"] = crossing["validation"]
            crossed["workflow"] = clearance.clear(workflow, to, boat_id=tid, proven_by=proofs, **kw)
            return crossed["workflow"]

        said = {"ticket": tid, "fileref": ticket.fileref, "target": target, "proven_by": proofs,
                "asked_by": asked_by, **cycle}
        before = sys.stderr
        tee = sys.stderr = _StaleTee(before)
        try:
            new = ticket.passed(target, participant=self._participant,
                                history_path=crossing["history_path"],
                                state_path=crossing["state_path"],
                                actor=self.hand_of(tid, asked_by),
                                why=f"{tid} queued at clearance by {asked_by or 'an unnamed sender'}",
                                cross=door, asked_by=asked_by)
        except Exception as exc:  # noqa: BLE001 — a refusal IS the answer, said as data
            if "workflow" in crossed:
                return answer(True, **said, workflow=crossed["workflow"], stale=tee.done(),
                              after_crossing=f"{type(exc).__name__}: {exc}")
            return answer(False, **said, refusal=type(exc).__name__, reason=str(exc))
        finally:
            sys.stderr = before
        return answer(True, **said, workflow=new, stale=tee.done())


def _work(fifo: queue.Queue) -> None:
    """The gate's one worker: settle each queued crossing in turn, by the gate that queued it."""
    while True:
        gate, envelope = fifo.get()
        try:
            gate._settle(envelope)
        finally:
            fifo.task_done()


def settled() -> None:
    """Block until every crossing queued at clearance in this process has been answered."""
    fifo = _QUEUES.get(DOOR)
    if fifo is not None:
        fifo.join()
