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

A write whose ``content`` is null is a REMOVAL (ticket f395dba8d24b): the path leaves in the same
one commit as the ask's other writes. Only a path outside the record door's jurisdiction may be
removed this way (the derived intentions-congruency-lab, ticket 09b1565a2045); a record's
removal goes through its own door and is refused here, as is a removal of a file that is not there.

REFUSED, AND NOTHING WRITTEN: no writes, a path that resolves outside the commons root, or a
commons whose HEAD is not ``main``. The last one is the commons half of the class akiendell
measured at 184e13ec5, where a crossing's records committed onto whatever branch was checked
out. A failure after the commit stood is said as accepted with ``after_commit``, because the
records moved.

A COMMIT THAT FAILS PUTS BACK WHAT IT WROTE (ticket 14f41609818f). The writes land before ``git
commit`` runs, so a refused commit (a hook, a lock) left them standing in the house tree under a reply
that said refused: the 23:00 run's red ticket d3e725534993, rescued by hand at 17d895294. Now the ask's
paths are unstaged and every path it wrote is put back as HEAD holds it, through the artifact door
(``remove`` for a path HEAD lacks, HEAD's bytes rewritten for one it holds), each rollback journaled
with the commit's own stderr. The journal index never loses a line: its newest entry for each path is
the rollback, and the next landed ask commits it (Law 7). The refusal is ``CommitFailed`` and its
reason carries git's words and the paths put back.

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
import time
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


# how long an add or commit waits for an index.lock another git process holds (ticket
# 40c5ec473f7a): past it the ask fails as before, and the machine never removes the lock
LOCK_WAIT_S = 30.0
_LOCK_POLL_S = 0.25


class Refused(ValueError):
    """An ask the machine will not land; nothing was written or committed."""


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} in {root}: {out.stderr.strip() or out.stdout.strip()}")
    return out.stdout


def _git_past_the_lock(root: Path, *args: str) -> str:
    """``_git``, but a failure over an index.lock that still stands is retried until it is
    released or ``LOCK_WAIT_S`` runs out; then the failure is raised as it came."""
    deadline = time.monotonic() + LOCK_WAIT_S
    while True:
        try:
            return _git(root, *args)
        except RuntimeError as exc:
            held = "index.lock" in str(exc) and (root / ".git" / "index.lock").exists()
            if not held or time.monotonic() >= deadline:
                raise
            time.sleep(_LOCK_POLL_S)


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
        """Answer ``queueme {writes, why}`` or ``queueme {commits, why}``. A deferred gate returns
        None once the envelope is queued and replies by ``reply_to`` when the commit is pushed; a
        body with nothing to land is refused now."""
        body = envelope.get("body") or {}
        asked = body.get("commits") if "commits" in body else body.get("writes")
        if not self._deferred or not isinstance(asked, list) or not asked:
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
                    and (content is None or isinstance(content, str))):
                raise Refused(f"write {i} needs a path, a verb and its content as text "
                              "(or content null, a removal)")
            p = (top / rel).resolve()
            if p == top or top not in p.parents:
                raise Refused(f"write {i} path {rel!r} resolves to {p}, outside the commons "
                              f"root {top}; nothing written")
            out.append((p, verb, content))
        # A REMOVAL is a write whose content is null (ticket f395dba8d24b). The machine removes
        # only a path outside the record door's jurisdiction (the derived lab, 09b1565a2045); a
        # record's removal stays with its own door, so it is refused here, whole.
        from cairn.tools.artifact import artifact
        for i, (p, verb, content) in enumerate(out):
            if content is not None:
                continue
            if not p.is_file():
                raise Refused(f"write {i} removes {p.relative_to(top).as_posix()!r}, which is not "
                              "a file there; nothing written")
            if artifact.locate(p) is not None:
                raise Refused(f"write {i} removes {p.relative_to(top).as_posix()!r}, a record: its "
                              "removal goes through its own door, not the commons machine; "
                              "nothing written")
        head = _git(root, "symbolic-ref", "--short", "-q", "HEAD").strip() if (root / ".git").exists() else ""
        if head != BRANCH:
            raise Refused(f"the commons at {root} has HEAD {head or '(detached)'}, not {BRANCH}; "
                          "the machine commits only onto main, so nothing written")
        # Every write is judged by the artifact door's own refusals before ``_run`` writes the
        # first, so one refused write refuses the ask and nothing lands (ticket dd91c1b39456; a
        # retire record stood orphaned on 2026-12-06 when its ticket was refused second).
        for p, verb, content in out:
            if content is None:
                continue
            try:
                artifact.judge(p, content, verb=verb)
            except artifact.Refused as exc:
                raise Refused(str(exc)) from None
        return out

    def _judge_commits(self, root: Path, commits) -> list[str]:
        """The paths a commit-only ask lands, each relative to the commons root, or Refused.

        A commit-only ask lands a record its own writer already wrote through the artifact door,
        where only that writer may write it (a certificate: ``TransitionGate.certify``,
        jurisdiction.json, Akien 2026-10-27). The machine writes nothing: it commits a path only
        when the file's sha is the journal's last ``sha_after`` for it, written with the verb
        the ask names, by the writer it names (the frame the door recorded first in the entry's
        stack). One mismatch refuses the whole ask and nothing is committed (outline 9.4.15.2)."""
        if not isinstance(commits, list) or not commits:
            raise Refused("a commit-only ask needs commits: a list of {path, verb, writer} "
                          "(outline 9.4.15.2)")
        import hashlib
        from cairn.tools.artifact import artifact
        top = root.resolve()
        entries = artifact.read_journal(top)
        out: list[str] = []
        for i, one in enumerate(commits):
            if not isinstance(one, dict):
                raise Refused(f"commit {i} is not an object of {{path, verb, writer}}")
            rel, verb, writer = one.get("path"), one.get("verb"), one.get("writer")
            if not all(isinstance(x, str) and x for x in (rel, verb, writer)) or ":" not in writer:
                raise Refused(f"commit {i} needs a path, a verb and a writer "
                              "'<repo path>:<qualname>'")
            p = (top / rel).resolve()
            if p == top or top not in p.parents:
                raise Refused(f"commit {i} path {rel!r} resolves to {p}, outside the commons "
                              f"root {top}; nothing committed")
            if not p.is_file():
                raise Refused(f"commit {i}: {rel} does not stand; nothing committed")
            rel = p.relative_to(top).as_posix()
            last = next((e for e in reversed(entries) if e.get("path") == rel), None)
            if last is None:
                raise Refused(f"commit {i}: {rel} has no journal line; nothing committed")
            if not artifact.stands_at(top, rel, last.get("sha_after")):
                have = hashlib.sha256(p.read_bytes()).hexdigest()
                raise Refused(f"commit {i}: {rel} stands at {have[:12]}, not the journal's last "
                              f"sha_after {str(last.get('sha_after'))[:12]}; nothing committed")
            if last.get("verb") != verb:
                raise Refused(f"commit {i}: {rel} was journaled with verb {last.get('verb')!r}, "
                              f"not {verb!r}; nothing committed")
            if not _written_by(last, writer):
                raise Refused(f"commit {i}: {rel} was journaled from "
                              f"{(last.get('stack') or ['no stack'])[0]}, not {writer}; "
                              "nothing committed")
            out.append(rel)
        head = _git(root, "symbolic-ref", "--short", "-q", "HEAD").strip() if (root / ".git").exists() else ""
        if head != BRANCH:
            raise Refused(f"the commons at {root} has HEAD {head or '(detached)'}, not {BRANCH}; "
                          "the machine commits only onto main, so nothing committed")
        return out

    def _run(self, envelope: dict) -> dict:
        def answer(accepted: bool, **more) -> dict:
            return {"accepted": accepted, "verb": VERB, "device": HOLDER, "door": DOOR, **more}

        body = envelope.get("body") or {}
        sender = envelope.get("sender") or "an unnamed sender"
        why = body.get("why") or "a commons write"
        root = self.root()
        from cairn.tools.artifact import artifact
        top = root.resolve()
        paths: list[str] = []
        try:
            if "commits" in body:
                if "writes" in body:
                    raise Refused("an ask carries writes or commits, not both; nothing committed")
                paths = self._judge_commits(root, body.get("commits"))
            else:
                planned = self._judge(root, body.get("writes"))
        except Refused as exc:
            return answer(False, asked_by=sender, refusal="Refused", reason=str(exc))

        if "commits" not in body:
            for p, verb, content in planned:
                rel = p.relative_to(top).as_posix()
                if content is None:
                    # an untracked file leaves no change to stage, and naming it to git add
                    # would fail the pathspec, so only a tracked removal joins the commit
                    tracked = bool(_git(root, "ls-files", "--", rel).strip())
                    artifact.remove(p, why=f"{why} (asked by {sender})")
                    if tracked:
                        paths.append(rel)
                    continue
                artifact.write(p, content, verb=verb, why=f"{why} (asked by {sender})")
                paths.append(rel)
        journal = artifact.journal_path(top)
        if journal.exists():
            paths.append(journal.relative_to(top).as_posix())
        said = {"paths": paths, "asked_by": sender}
        staged = _git(root, "status", "--porcelain", "--", *paths).strip()
        if not staged:
            return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip(),
                          unchanged=True)
        try:
            _git_past_the_lock(root, "add", "-A", "--", *paths)
            _git_past_the_lock(root, "commit", "-q", "-m", why, "-m", f"Asked-by: {sender}",
                               "-m", TRAILER, "--", *paths)
        except RuntimeError as exc:
            back, stuck = _put_back(root, [] if "commits" in body else planned, paths, why, sender,
                                    str(exc))
            reason = (f"the commit failed, so nothing landed; put back as HEAD holds them: "
                      f"{', '.join(back) or 'none'}")
            if stuck:
                reason += f"; COULD NOT put back: {'; '.join(stuck)}"
            return answer(False, **said, refusal="CommitFailed", reason=f"{reason} — {exc}",
                          put_back=back)
        try:
            _git(root, "pull", "-q", "--rebase", "--autostash")
            _git(root, "push", "-q")
        except RuntimeError as exc:
            return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip(),
                          after_commit=str(exc))
        return answer(True, **said, sha=_git(root, "rev-parse", "HEAD").strip())


def _head_bytes(root: Path, rel: str) -> bytes | None:
    """``rel`` as HEAD holds it, or None when HEAD has no such path."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True,
                         env=env)
    return out.stdout if out.returncode == 0 else None


def _put_back(root: Path, planned, paths: list[str], why: str, sender: str,
              failure: str) -> tuple[list[str], list[str]]:
    """After a failed commit: unstage ``paths`` and put every planned write back as HEAD holds it,
    through the artifact door so the journal keeps the write and its rollback (ticket
    14f41609818f). Returns (put back, could not put back with why)."""
    from cairn.tools.artifact import artifact
    top = root.resolve()
    stuck: list[str] = []
    try:
        _git(root, "reset", "-q", "--", *paths)
    except RuntimeError as exc:
        stuck.append(f"unstage: {exc}")
    said = f"rolled back: the commit of '{why}' (asked by {sender}) failed: {failure}"
    back: list[str] = []
    for p, verb, content in planned:
        rel = p.relative_to(top).as_posix()
        try:
            head = _head_bytes(root, rel)
            now = p.read_bytes() if p.exists() else None
            if now == head:
                continue
            if head is None:
                artifact.remove(p, why=said)
            else:
                artifact.write(p, head, verb="write" if content is None else verb, why=said)
            back.append(rel)
        except Exception as exc:  # noqa: BLE001 — every path is tried; each failure is said
            stuck.append(f"{rel}: {type(exc).__name__}: {exc}")
    return back, stuck


def _written_by(entry: dict, writer: str) -> bool:
    """The journal entry's first stack frame (``<file>:<line>:<function>``, innermost first) is
    the writer ``<repo path>:<qualname>`` names: the same file under the repo and the
    qualname's last part as its function."""
    stack = entry.get("stack") or []
    if not stack:
        return False
    where, _, qual = writer.rpartition(":")
    fname, _, rest = stack[0].rpartition(":")
    fname = fname.rpartition(":")[0]
    try:
        fname = Path(fname).resolve().relative_to(_REPO).as_posix()
    except ValueError:
        pass
    return fname == where and rest == qual.rpartition(".")[2]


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
