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

A refusal, a bounce or a timeout raises ``CommonsAskRefused`` naming the machine's reason (Law 7).
It never falls back to a hand write, because a hand write is the N-writer tree this retires.

Published by codemother (its charter says ``published_by_device``), so a builder in another device
may import it (RULE 1). It imports nothing of codemother's own: it speaks to her over the bus.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
from pathlib import Path

HOLDER = "codemother"
VERB = "machines/commons/queueme"
SENDER = "commons_client"
TIMEOUT_S = 120.0
_REPO = Path(__file__).resolve().parents[5]
HOUSE: Path | None = None    # a proof names its scratch house here; None reads house()
HOUSE_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"


def house() -> Path:
    """The box's house commons, whatever checkout this code runs from (ticket 0f0ef29552ee).

    ``CAIRN_COMMONS_CLIENT_HOUSE`` when set; else the sibling CairnCommons of the checkout the
    installed ``cairn`` package points at (its editable install's ``direct_url.json``, the anchor
    the bus reads its house root from, ticket 3deafc9e36de); else this code's own sibling.
    Measured 2026-12-06: with the code's sibling as the house, a retire run from a worktree's
    module wrote the real house by hand, unjournaled, because the house read as "anywhere else"."""
    env = os.environ.get(HOUSE_ENV)
    if env:
        return Path(env).expanduser().resolve()
    try:
        doc = json.loads(importlib.metadata.distribution("cairn").read_text("direct_url.json") or "{}")
    except (importlib.metadata.PackageNotFoundError, OSError, ValueError):
        doc = {}
    url = str(doc.get("url") or "")
    if (doc.get("dir_info") or {}).get("editable") and url.startswith("file://"):
        return Path(_file_url_path(url)).resolve().parent / "CairnCommons"
    return _REPO.parent / "CairnCommons"


def _file_url_path(url: str) -> str:
    """The local path a ``file://`` URL names, read with urllib.parse alone (urllib's request module is the
    inference door's import, which sole_path_holds keeps to one place). A Windows drive URL,
    ``file:///C:/Users/...``, parses to ``/C:/Users/...``; the slash before the drive is dropped."""
    from urllib.parse import unquote, urlparse
    p = unquote(urlparse(url).path)
    return p[1:] if re.match(r"/[A-Za-z]:", p) else p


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
        raise CommonsAskRefused(f"{HOLDER} {VERB} gave no answer for {rel}: {exc}") from exc
    got = dict((reply or {}).get("body") or {})
    if got.get("is_bounce"):
        raise CommonsAskRefused(f"{HOLDER} {VERB} bounced for {rel}: "
                                f"{got.get('reason') or got.get('error') or 'no handler took it'}")
    if got.get("accepted") is not True or not got.get("sha"):
        reason = got.get("reason") or got.get("error") or f"no sha in the reply {got}"
        raise CommonsAskRefused(f"{HOLDER} {VERB} refused {rel}: {reason}")
    return got["sha"]
