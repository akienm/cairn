"""codemother's commons client: a house-commons write is an ask of her commons machine.

Outline 9.4.15 (Akien 2026-11-28): "we just give codemother a handler path to a machine that takes
care of cairn commons. all this who's got the card goes away" (ticket 70676c742da0, first child of
696eac5779a5). Her commons machine (``machines/commons``, ticket 1637f5de4e87) is the one writer of
the house commons (Law 6). This is the one call a builder's code makes in its place:

    from cairn.devices.codemother.tools.commons_client import client
    sha = client.write(path, verb, content, why)

UNDER THE HOUSE COMMONS (the repo's sibling CairnCommons, or ``house=`` a proof names) the write is
one ask of ``devices/codemother/0/machines/commons/queueme`` over ``bus_client.reach('codemother')``
with ``{writes: [{path relative to the commons root, verb, content}], why}``. The caller writes
nothing to the tree; the machine writes it through the artifact door, commits, pushes, and the sha
its reply carries is returned.

ANYWHERE ELSE, a scratch commons a proof pointed the artifact door at with ``set_diagnostic_roots``
included, the write goes through ``artifact.write`` as it did before, asks nothing, and returns None:
a scratch proof stays git-free.

A refusal, a bounce or a timeout raises ``CommonsAskRefused`` naming the machine's reason (Law 7).
It never falls back to a hand write, because a hand write is the N-writer tree this retires.

Published by codemother (its charter says ``published_by_device``), so a builder in another device
may import it (RULE 1). It imports nothing of codemother's own: it speaks to her over the bus.
"""

from __future__ import annotations

import os
from pathlib import Path

HOLDER = "codemother"
VERB = "machines/commons/queueme"
SENDER = "commons_client"
TIMEOUT_S = 120.0
_REPO = Path(__file__).resolve().parents[5]
HOUSE = _REPO.parent / "CairnCommons"


class CommonsAskRefused(RuntimeError):
    """The commons machine did not land the write: refused, bounced or silent. Nothing was written
    by the caller."""


def _under(p: Path, root: Path) -> bool:
    return p == root or root in p.parents


def write(path: str | os.PathLike, verb: str, content: str, why: str, *, bus=None,
          house: str | os.PathLike | None = None, sender: str = SENDER,
          timeout: float = TIMEOUT_S) -> str | None:
    """Write one record. Under the house commons: ask the machine and return its commit's sha.
    Anywhere else: write through the artifact door and return None."""
    p = Path(path)
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    root = Path(house if house is not None else HOUSE).resolve()
    if not _under(p, root) or p == root:
        from cairn.tools.artifact import artifact
        artifact.write(p, content, verb=verb, why=why)
        return None
    rel = p.relative_to(root).as_posix()
    body = {"writes": [{"path": rel, "verb": verb, "content": content}], "why": why}
    if bus is None:
        from cairn.tools.bus_client import reach
        bus = reach(HOLDER)
    try:
        reply = bus.request(sender=sender, to=HOLDER, verb=VERB, body=body, timeout=timeout,
                            why=f"{sender} asks the commons machine to land {rel}: {why}")
    except TimeoutError as exc:
        raise CommonsAskRefused(f"{HOLDER} {VERB} gave no answer for {rel}: {exc}") from exc
    got = dict((reply or {}).get("body") or {})
    if got.get("is_bounce"):
        raise CommonsAskRefused(f"{HOLDER} {VERB} bounced for {rel}: "
                                f"{got.get('reason') or got.get('error') or 'no handler took it'}")
    if got.get("accepted") is not True or not got.get("sha"):
        reason = got.get("reason") or got.get("error") or f"no sha in the reply {got}"
        raise CommonsAskRefused(f"{HOLDER} {VERB} refused {rel}: {reason}")
    return got["sha"]
