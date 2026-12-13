"""The one-writer check of the house commons (ticket 696eac5779a5, outline 9.4.15).

Codemother's commons machine is the one writer of the house commons: every commit it makes there
carries the trailer ``Commons-Writer: codemother`` (gate.py TRAILER). Since the cutover, a commit
without that trailer is a hand writing a tree that has one owner (Law 6), and this check names it.

The cutover is the commons sha at which the last caller was migrated to ask the machine (the idea
door, 3281fe647e5d; ``cairn artifact write``, 4b68a7a3ab02). It is a field of the machine's charter,
``one_writer_cutover``, so it changes only through the charter's door. Commits at or before it are
history and never red.

    one_writer_holds(commons_root, cutover_sha) -> [sha, ...]   the offending commits, oldest first

An empty list is green. A cutover the repo does not hold raises: the check cannot read the history
it is asked about, and that is said, never read as green (Law 7).

Imports no device (RULE 1).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

TRAILER = "Commons-Writer: codemother"
CHARTER = Path(__file__).resolve().parent / "intention+why.json"


class CutoverUnreadable(RuntimeError):
    """The commons does not hold the cutover sha, or git could not read its history."""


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


def cutover(charter: Path = CHARTER) -> str:
    """The cutover sha the machine's charter carries."""
    return json.loads(Path(charter).read_text(encoding="utf-8"))["one_writer_cutover"]["sha"]
