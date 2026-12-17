"""codemother's commons client: a house-commons write is an ask of her commons machine.

Outline 9.4.15 (Akien 2026-11-28): "we just give codemother a handler path to a machine that takes
care of cairn commons. all this who's got the card goes away" (ticket 70676c742da0, first child of
696eac5779a5). Her commons machine (``machines/commons``, ticket 1637f5de4e87) is the one writer of
the house commons (Law 6). This is the one call a builder's code makes in its place:

    from cairn.devices.codemother.tools.commons_client import client
    sha = client.write(path, verb, content, why)
    sha = client.write_all([(path, verb, content), ...], why)   # one act: one ask, one commit
    sha = client.commit_all([(path, verb, writer), ...], why)   # commit what its writer wrote

An act that writes several records (a cast: its plan, state, log and the berths it carries) calls
``write_all`` so they land as one commit or not at all (outline 9.4.15.1, ticket 9e3cdcd69897).

UNDER THE HOUSE COMMONS (``house()``: the box's house, whatever checkout this code runs from; or
``house=`` / ``HOUSE`` a proof names) the write is
one ask of ``devices/codemother/0/machines/commons/queueme`` over ``bus_client.reach('codemother')``
with ``{writes: [{path relative to the commons root, verb, content}], why}``. The caller writes
nothing to the tree; the machine writes it through the artifact door, commits, pushes, and the sha
its reply carries is returned.

ANYWHERE ELSE, a scratch commons a proof pointed the artifact door at with ``set_diagnostic_roots``
included, the write goes through ``artifact.write`` as it did before, asks nothing, and returns None:
a scratch proof stays git-free.

A refusal or a bounce raises ``CommonsAskRefused`` naming the machine's reason (Law 7); a wait that
runs out raises its subclass ``CommonsAskStillRunning``, naming the envelope (ticket f7b07bdfb0c3).
It never falls back to a hand write, because a hand write is the N-writer tree this retires.

Published by codemother (its charter says ``published_by_device``), so a builder in another device
may import it (RULE 1). It imports nothing of codemother's own: it speaks to her over the bus.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

HOLDER = "codemother"
VERB = "machines/commons/queueme"
SENDER = "commons_client"
# The wait is the bus's ceiling, the bound c709647fa594 gave clearance (ticket f7b07bdfb0c3).
# Measured 2026-12-17, n=3 in ~20 min: at 120 s a commons write said "gave no answer" while her
# machine sat behind the hourly tier's whole-repo inspect (envelope f556b3784b78, 593 s CPU at
# 21:10) and answered no commons ask from 20:46 to 21:14; a write asked at 21:18 landed in 9.6 s.
# The machine is a FIFO, so the wait a caller sees includes the asks queued ahead of it: one
# write's cost does not bound it, and the bus's ceiling does.
TIMEOUT_S = 890.0
_ENVELOPE = re.compile(r"envelope ([0-9a-f]{12,32})\b")  # the id the bus client names on a timeout
_REPO = Path(__file__).resolve().parents[5]
HOUSE: Path | None = None    # a proof names its scratch house here; None reads house()
# The resolver lives in the tool cairn/tools/commons_house, which dials nothing and is no device, so
# the build inspector can read the house without reaching the bus or any device (ticket
# c605d4e8fe69); it is re-exported here, unchanged.
from cairn.tools.commons_house.commons_house import (  # noqa: E402,F401
    HOUSE_ENV, _file_url_path, house)


def _house_root(named) -> Path:
    if named is not None:
        return Path(named).resolve()
    return Path(HOUSE if HOUSE is not None else house()).resolve()


def _resolve(path, root: Path) -> Path:
    """A path as the client reads it. An absolute path is itself. A relative one names a record
    under the house commons, never one under the caller's cwd (ticket b0496cc209c3, Law 7: run
    from a checkout, the cwd reading wrote the record outside the commons and returned None);
    one that resolves outside the house raises before anything is asked or written."""
    p = Path(path)
    if p.is_absolute():
        return p.resolve()
    q = (root / p).resolve()
    if not _under(q, root) or q == root:
        raise ValueError(f"{path}: a relative path names a record under the house commons {root}, "
                         f"and this one resolves to {q}, outside it; give an absolute path")
    return q


class CommonsAskRefused(RuntimeError):
    """The commons machine did not land the write: refused, bounced or silent. Nothing was written
    by the caller."""


class CommonsAskStillRunning(CommonsAskRefused):
    """The wait ran out while the machine still holds the ask (ticket f7b07bdfb0c3): it lands or
    refuses on its own. A CommonsAskRefused, so every caller catches it unchanged; its words say
    still running and name the envelope, never refused, because the machine refused nothing."""


def _under(p: Path, root: Path) -> bool:
    return p == root or root in p.parents


def write(path: str | os.PathLike, verb: str, content: str, why: str, *, bus=None,
          house: str | os.PathLike | None = None, sender: str = SENDER,
          timeout: float = TIMEOUT_S) -> str | None:
    """Write one record: ``write_all`` of one write. Under the house commons: ask the machine and
    return its commit's sha. Anywhere else: write through the artifact door and return None."""
    return write_all([(path, verb, content)], why, bus=bus, house=house, sender=sender,
                     timeout=timeout)


def write_all(writes, why: str, *, bus=None, house: str | os.PathLike | None = None,
              sender: str = SENDER, timeout: float = TIMEOUT_S) -> str | None:
    """Land every write of one act, ``[(path, verb, content), ...]``, or none of them.

    ``content`` None is a REMOVAL (ticket f395dba8d24b): under the house it rides the ask as
    content null and leaves in the machine's one commit; anywhere else it goes through
    ``artifact.remove`` once the ask is accepted. The machine removes only non-records.

    The writes under the house commons ride ONE ask, in the given order, and land as the machine's
    one commit, whose sha is returned (outline 9.4.15.1). The machine judges every write before it
    writes any, so a refusal of one is a refusal of all. The writes under any other root go through
    the artifact door only after that ask is accepted, so a refused, bounced or silent ask leaves
    nothing written anywhere. With no house write there is no ask and the return is None."""
    root = _house_root(house)
    asked: list[dict] = []
    local: list[tuple[Path, str, str]] = []
    for path, verb, content in writes:
        if content is not None and not isinstance(content, str):
            raise TypeError(f"{path}: content must be text (or None, a removal), not "
                            f"{type(content).__name__}; a caller with bytes decodes them")
        p = _resolve(path, root)
        if _under(p, root) and p != root:
            asked.append({"path": p.relative_to(root).as_posix(), "verb": verb, "content": content})
        else:
            local.append((p, verb, content))
    sha = _ask(asked, why, bus=bus, sender=sender, timeout=timeout) if asked else None
    if local:
        from cairn.tools.artifact import artifact
        for p, verb, content in local:
            if content is None:
                artifact.remove(p, why=why)
            else:
                artifact.write(p, content, verb=verb, why=why)
    return sha


def commit_all(commits, why: str, *, bus=None, house: str | os.PathLike | None = None,
               sender: str = SENDER, timeout: float = TIMEOUT_S) -> str | None:
    """Commit records their own writer already wrote, ``[(path, verb, writer), ...]``, writing
    nothing (outline 9.4.15.2).

    For a record set only one writer may write (a certificate: ``TransitionGate.certify``,
    jurisdiction.json), the writer writes through the artifact door and then asks the machine
    to commit it. The machine commits a path only when its sha is the journal's last for it,
    journaled with that verb by that writer, and refuses the whole ask otherwise. Paths under
    the house commons ride one commit-only ask and the commit's sha is returned; anywhere else
    there is nothing to commit, no ask is sent and the return is None."""
    root = _house_root(house)
    asked: list[dict] = []
    for path, verb, writer in commits:
        p = _resolve(path, root)
        if _under(p, root) and p != root:
            asked.append({"path": p.relative_to(root).as_posix(), "verb": verb, "writer": writer})
    return _ask(asked, why, bus=bus, sender=sender, timeout=timeout, key="commits") if asked else None


def _ask(asked: list[dict], why: str, *, bus, sender: str, timeout: float,
         key: str = "writes") -> str:
    """One queueme ask carrying ``asked`` under ``key``; the sha of the machine's commit, or
    CommonsAskRefused."""
    rel = ", ".join(w["path"] for w in asked)
    body = {key: asked, "why": why}
    if bus is None:
        from cairn.tools.bus_client import reach
        bus = reach(HOLDER)
    try:
        reply = bus.request(sender=sender, to=HOLDER, verb=VERB, body=body, timeout=timeout,
                            why=f"{sender} asks the commons machine to land {rel}: {why}")
    except TimeoutError as exc:
        env = getattr(exc, "envelope_id", None)
        if not env:
            m = _ENVELOPE.search(str(exc))
            env = m.group(1) if m else "unnamed"
        raise CommonsAskStillRunning(
            f"{HOLDER} {VERB} is still running the ask for {rel} (envelope {env}) after "
            f"{timeout:.0f}s: it lands or refuses on its own ({exc})") from exc
    got = dict((reply or {}).get("body") or {})
    if got.get("is_bounce"):
        raise CommonsAskRefused(f"{HOLDER} {VERB} bounced for {rel}: "
                                f"{got.get('reason') or got.get('error') or 'no handler took it'}")
    if got.get("accepted") is not True or not got.get("sha"):
        reason = got.get("reason") or got.get("error") or f"no sha in the reply {got}"
        raise CommonsAskRefused(f"{HOLDER} {VERB} refused {rel}: {reason}")
    return got["sha"]
