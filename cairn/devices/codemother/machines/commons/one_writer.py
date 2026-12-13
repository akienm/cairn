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

The check itself lives in the tool cairn/tools/commons_house (ticket c605d4e8fe69), so the build
inspector can run it without reaching this device; it is re-exported here, unchanged. What stays
is the machine's own: its charter, and ``cutover()`` reading that charter.

Imports no device (RULE 1).
"""

from __future__ import annotations

from pathlib import Path

from cairn.tools.commons_house import commons_house as _house
from cairn.tools.commons_house.commons_house import (  # noqa: F401
    TRAILER, CutoverUnreadable, _git, _signed, one_writer_holds)

CHARTER = Path(__file__).resolve().parent / "intention+why.json"


def cutover(charter: Path = CHARTER) -> str:
    """The cutover sha the machine's charter carries."""
    return _house.cutover(charter)
