"""CodeMother's COMMONS machine on her bus face: the one writer of the house commons.

Outline 9.4.15 (ticket 1637f5de4e87, parent 696eac5779a5). The house commons tree (the Dell's
~/dev/src/CairnCommons) had N writers, so nobody gated it (Law 6). Measured 2026-11-28: three CC
sessions idled on each other's dirt there. Now a builder asks
``devices/codemother/0/machines/commons/queueme`` with::

    {"writes": [{"path": "<relative to the commons root>", "verb": "<artifact door verb>",
                 "content": "<the whole file's new text>"}],
     "why": "<one line, the commit subject>"}

and the machine lands it. It writes each path through the artifact door, so the record's own
refusals still judge it. It commits only those paths and the door's journal, pulls --rebase,
pushes, and answers ``{accepted, sha, paths, asked_by}``. The commit carries ``Asked-by:
<sender>`` and ``Commons-Writer: codemother``, the trailer the parent's one-writer check reads.

REFUSED, AND NOTHING WRITTEN: no writes, a path that resolves outside the commons root, or a
commons whose HEAD is not ``main``. The last one is the commons half of the class akiendell
measured at 184e13ec5, where a crossing's records committed onto whatever branch was checked
out. A failure after the commit stood is said as accepted with ``after_commit``, because the
records moved.

ONE FIFO AND ONE WORKER PER PROCESS, copied from the clearance gate (ticket 7c4138f7fa33):
her device builds its gates afresh at each lookup, so two asks run in arrival order and two
commits never race for one index. A ``deferred`` gate (the one the shim builds) queues the
envelope and returns None, so the shim posts nothing and lets go; the worker answers by
``reply_to``. A gate built without ``deferred`` answers in the call.

``roots`` is ``{"commons": <dir>}``, a proof's scratch world, or None for the live sibling
CairnCommons. The device builds it with none, so a bus caller cannot choose the root.

Imports no device (RULE 1).
"""

from __future__ import annotations

import os
import queue
import subprocess
import threading
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase

HOLDER = "codemother"
VERB = "queueme"
DOOR = "commons"
BRANCH = "main"
TRAILER = "Commons-Writer: codemother"
_REPO = Path(__file__).resolve().parents[5]
_COMMONS = _REPO.parent / "CairnCommons"

# the machine's one FIFO and the one worker draining it, for this process
_QUEUES: dict[str, queue.Queue] = {}
_WORKERS: dict[str, threading.Thread] = {}
_START = threading.Lock()


class Refused(ValueError):
    """An ask the machine will not land; nothing was written or committed."""


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} in {root}: {out.stderr.strip() or out.stdout.strip()}")
    return out.stdout


class CommonsGate(DiagnosticBase):
    """The machine a builder's commons write asks."""

    def __init__(self, *, participant=None, roots=None, deferred: bool = False) -> None:
        super().__init__()
        if participant is None:
            from cairn.devices.codemother.machines.watchme.gate import Voice
            participant = Voice()
        self._participant = participant
        self._roots = roots
        self._deferred = deferred

    def declared_verbs(self) -> dict:
        return {VERB: self.queueme}

    def root(self) -> Path:
        return Path(self._roots["commons"]) if self._roots is not None else _COMMONS

    # --- the verb -----------------------------------------------------------

    def queueme(self, envelope: dict) -> dict | None:
        """Answer ``queueme {writes, why}``. A deferred gate returns None once the envelope is
        queued and replies by ``reply_to`` when the commit is pushed; a body with no writes is
        refused now."""
        writes = (envelope.get("body") or {}).get("writes")
        if not self._deferred or not isinstance(writes, list) or not writes:
            return self._run(envelope)
        with _START:
            fifo = _QUEUES.setdefault(DOOR, queue.Queue())
            fifo.put((self, envelope))
            worker = _WORKERS.get(DOOR)
            if worker is None or not worker.is_alive():
                worker = _WORKERS[DOOR] = threading.Thread(
                    target=_work, args=(fifo,), daemon=True, name="codemother-commons-gate")
                worker.start()
        return None

    def _settle(self, envelope: dict) -> None:
        """Run one queued ask and reply to its asker, whatever the ask does."""
        try:
            got = self._run(envelope)
        except Exception as exc:  # the asker hears every failure; nothing dies silently
            got = {"accepted": False, "verb": VERB, "device": HOLDER, "door": DOOR,
                   "refusal": type(exc).__name__, "reason": str(exc)}
        self._reply(envelope, got)

    def _reply(self, envelope: dict, got: dict) -> None:
        sender = envelope.get("sender")
        if not sender or not envelope.get("id"):
            return
        from cairn.tools.base import testing_mark
        mark = testing_mark.mark_of(envelope.get("body") or {})
        if mark is not None and mark["kind"] == testing_mark.PERFORM and testing_mark.FIELD not in got:
            got = {**got, testing_mark.FIELD: mark}
        self._participant.post(to=sender, verb="", body=got, reply_to=envelope["id"],
                               why=f"{VERB} reply: the commons machine landed {got.get('paths')}")

    # --- the landing --------------------------------------------------------

    def _judge(self, root: Path, writes) -> list[tuple[Path, str, str]]:
        """``[(absolute path, verb, content)]`` for an ask the machine will land, or Refused."""
        if not isinstance(writes, list) or not writes:
            raise Refused("queueme needs writes: a list of {path, verb, content} "
                          "(outline 9.4.15)")
        out = []
        top = root.resolve()
        for i, one in enumerate(writes):
            if not isinstance(one, dict):
                raise Refused(f"write {i} is not an object of {{path, verb, content}}")
            rel, verb, content = one.get("path"), one.get("verb"), one.get("content")
            if not (isinstance(rel, str) and rel and isinstance(verb, str) and verb
                    and isinstance(content, str)):
                raise Refused(f"write {i} needs a path, a verb and its content as text")
            p = (top / rel).resolve()
            if p == top or top not in p.parents:
                raise Refused(f"write {i} path {rel!r} resolves to {p}, outside the commons "
                              f"root {top}; nothing written")
            out.append((p, verb, content))
        head = _git(root, "symbolic-ref", "--short", "-q", "HEAD").strip() if (root / ".git").exists() else ""
        if head != BRANCH:
            raise Refused(f"the commons at {root} has HEAD {head or '(detached)'}, not {BRANCH}; "
                          "the machine commits only onto main, so nothing written")
        return out

    def _run(self, envelope: dict) -> dict:
        def answer(accepted: bool, **more) -> dict:
            return {"accepted": accepted, "verb": VERB, "device": HOLDER, "door": DOOR, **more}

        body = envelope.get("body") or {}
        sender = envelope.get("sender") or "an unnamed sender"
        why = body.get("why") or "a commons write"
        root = self.root()
        try:
            planned = self._judge(root, body.get("writes"))
        except Refused as exc:
            return answer(False, asked_by=sender, refusal="Refused", reason=str(exc))

        from cairn.tools.artifact import artifact
        top = root.resolve()
        paths: list[str] = []
        for p, verb, content in planned:
            artifact.write(p, content, verb=verb, why=f"{why} (asked by {sender})")
            paths.append(p.relative_to(top).as_posix())
        journal = artifact.journal_path(top)
        if journal.exists():
            paths.append(journal.relative_to(top).as_posix())
        said = {"paths": paths, "asked_by": sender}
        staged = _git(root, "status", "--porcelain", "--", *paths).strip()
        if not staged:
            return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip(),
                          unchanged=True)
        _git(root, "add", "--", *paths)
        _git(root, "commit", "-q", "-m", why, "-m", f"Asked-by: {sender}", "-m", TRAILER,
             "--", *paths)
        try:
            _git(root, "pull", "-q", "--rebase", "--autostash")
            _git(root, "push", "-q")
        except RuntimeError as exc:
            return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip(),
                          after_commit=str(exc))
        return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip())


def _work(fifo: queue.Queue) -> None:
    """The machine's one worker: settle each queued ask in turn, by the gate that queued it."""
    while True:
        gate, envelope = fifo.get()
        try:
            gate._settle(envelope)
        finally:
            fifo.task_done()


def settled() -> None:
    """Block until every ask queued at the commons machine in this process has been answered."""
    fifo = _QUEUES.get(DOOR)
    if fifo is not None:
        fifo.join()
