"""Where the house commons is, and whether one writer wrote it since the cutover (ticket c605d4e8fe69).

Two dial-free reads, composed by codemother's commons machine, its commons_client and the build
inspector. They are a tool because the inspector reaches no device, its own included
(test_encapsulation_holds, ticket 135a905eac3c), and both readers had to stay readable from it:

    house() -> Path                                the box's house commons
    one_writer_holds(commons_root, cutover_sha)    the commits after the cutover that lack
        -> [sha, ...]                              ``Commons-Writer: codemother``, oldest first
    cutover(charter) -> str                        the ``one_writer_cutover.sha`` a charter carries
    head(commons_root) -> str                      the commons HEAD sha ('' when unreadable)

``house()`` was born in commons_client/client.py (ticket 0f0ef29552ee) and ``one_writer_holds`` in
codemother/machines/commons/one_writer.py (ticket 696eac5779a5). Both moved here unchanged; those
two modules re-export them, so every importer resolves as before.

No state, no bus, no host: os, json, re, subprocess (git, read-only), importlib.metadata, pathlib.
A cutover the repo does not hold raises CutoverUnreadable: the history cannot be read, and that is
said, never read as green (Law 7).
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
import subprocess
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
HOUSE_ENV = "CAIRN_COMMONS_CLIENT_HOUSE"
TRAILER = "Commons-Writer: codemother"


class CutoverUnreadable(RuntimeError):
    """The commons does not hold the cutover sha, or git could not read its history."""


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


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)


def _signed(body: str) -> bool:
    """True when the message's trailer block (its last paragraph) carries the machine's trailer."""
    paragraphs = [p for p in body.strip().split("\n\n") if p.strip()]
    if len(paragraphs) < 2:
        return False
    return any(line.strip() == TRAILER for line in paragraphs[-1].splitlines())


def one_writer_holds(commons_root, cutover_sha: str) -> list[str]:
    """The shas of commits after ``cutover_sha`` up to HEAD that lack the machine's trailer."""
    root = Path(commons_root)
    if not cutover_sha or _git(root, "cat-file", "-e", f"{cutover_sha}^{{commit}}").returncode != 0:
        raise CutoverUnreadable(f"the commons at {root} holds no commit {cutover_sha!r}")
    out = _git(root, "log", "--reverse", "--format=%H%x00%B%x01", f"{cutover_sha}..HEAD")
    if out.returncode != 0:
        raise CutoverUnreadable(f"git log {cutover_sha}..HEAD at {root}: {out.stderr.strip()}")
    offenders = []
    for record in out.stdout.split("\x01"):
        record = record.strip("\n")
        if not record:
            continue
        sha, _, body = record.partition("\x00")
        if not _signed(body):
            offenders.append(sha.strip())
    return offenders


def cutover(charter) -> str:
    """The cutover sha a charter carries at ``one_writer_cutover.sha`` (the commons machine's, today)."""
    return json.loads(Path(charter).read_text(encoding="utf-8"))["one_writer_cutover"]["sha"]


def head(commons_root) -> str:
    """The commons HEAD sha, or '' when git cannot read it."""
    return _git(Path(commons_root), "rev-parse", "HEAD").stdout.strip()
